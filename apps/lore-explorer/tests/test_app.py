"""Automated tests for Ask Michael's Lore: SQL safety, auth, privacy guardrails, PPTX, and repo hygiene."""

from __future__ import annotations

import io
from pathlib import Path
import re
import sys

from fastapi.testclient import TestClient
from PIL import Image
from pptx import Presentation
import pytest

APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_DIR.parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from agent import AgentTurnResult, build_plotly_figure
from bq_client import (
    UnsafeSQLError,
    apply_living_privacy_filter,
    filter_living_rows,
    validate_read_only_sql,
)
from main import AppState, create_app
from pptx_builder import build_pptx_bytes


# ---------------------------------------------------------------------------
# 1. SQL Safety Tests
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) FROM `proj.genealogy.v_direct_ancestors_merged`",
        "WITH c AS (SELECT * FROM v_people_enriched) SELECT * FROM c LIMIT 10;",
        "SELECT full_name FROM people WHERE surname = 'Delete' AND birth_year < 1900",
        "-- leading comment\nSELECT birth_country, COUNT(*) FROM v_people_enriched GROUP BY 1",
    ],
)
def test_validate_sql_allows_safe_read_only(sql: str) -> None:
    cleaned = validate_read_only_sql(sql)
    assert cleaned
    assert not cleaned.endswith(";")


@pytest.mark.parametrize(
    "bad_sql",
    [
        "",
        "   -- comment only",
        "DROP TABLE `proj.genealogy.people`",
        "DELETE FROM people WHERE 1=1",
        "UPDATE people SET surname = 'X'",
        "INSERT INTO people (tree_id, handle) VALUES ('t1', 'h1')",
        "CREATE TABLE evil AS SELECT * FROM people",
        "MERGE people t USING people s ON t.handle = s.handle WHEN MATCHED THEN DELETE",
        "ALTER TABLE people ADD COLUMN x STRING",
        "TRUNCATE TABLE people",
        "EXECUTE IMMEDIATE 'DROP TABLE people'",
        "CALL some_proc()",
        "SELECT 1; DROP TABLE people",
        "SELECT 1; SELECT 2",
        "/* harmless */ DELETE FROM people",
    ],
)
def test_validate_sql_blocks_mutations_and_chaining(bad_sql: str) -> None:
    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql(bad_sql)


# ---------------------------------------------------------------------------
# 2. Living-Person Privacy Filter Tests
# ---------------------------------------------------------------------------

def test_apply_living_privacy_filter_wraps_guarded_tables() -> None:
    sql = "SELECT p.full_name, p.birth_year FROM `my-proj.genealogy.v_people_enriched` p WHERE p.birth_year > 1900"
    rewritten = apply_living_privacy_filter(sql, "my-proj", "genealogy")
    assert "NOT COALESCE(is_living, TRUE)" in rewritten
    assert "NOT COALESCE(is_private, FALSE)" in rewritten
    assert ") p WHERE" in rewritten


def test_apply_living_privacy_filter_preserves_unaliased_table() -> None:
    sql = "SELECT full_name FROM `my-proj.genealogy.v_direct_ancestors_merged` WHERE min_generation <= 5"
    rewritten = apply_living_privacy_filter(sql, "my-proj", "genealogy")
    assert "AS v_direct_ancestors_merged WHERE" in rewritten
    assert "NOT COALESCE(is_living, TRUE)" in rewritten


def test_filter_living_rows_drops_living_and_private() -> None:
    rows = [
        {"full_name": "Ancestor A", "is_living": False, "is_private": False},
        {"full_name": "Living B", "is_living": True, "is_private": False},
        {"full_name": "Private C", "is_living": False, "is_private": True},
        {"full_name": "Aggregate D", "cnt": 42},
    ]
    safe = filter_living_rows(rows)
    names = [r["full_name"] for r in safe]
    assert names == ["Ancestor A", "Aggregate D"]


# ---------------------------------------------------------------------------
# 3. Auth, Rate Limit, Cookie & Media Privacy Endpoint Tests
# ---------------------------------------------------------------------------

def _make_sample_jpeg_bytes() -> bytes:
    img = Image.new("RGB", (320, 200), color=(184, 93, 59))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class _FakeAgent:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def run_turn(
        self,
        *,
        message: str,
        history: list[dict],
        include_living: bool = False,
        model_mode: str = "fast",
        allow_web_search: bool = False,
    ) -> AgentTurnResult:
        self.calls.append({
            "message": message,
            "include_living": include_living,
            "model_mode": model_mode,
            "allow_web_search": allow_web_search,
        })
        return AgentTurnResult(
            answer_markdown="Grounded test reply.",
            sql_queries=[{"description": "Count check", "sql": "SELECT 1", "row_count": 1, "truncated": False}],
            model_used="gemini-4-neon" if model_mode == "deep" else "gemini-4-hydrogen",
        )


def _build_test_client(cookie_secure: bool = False) -> tuple[TestClient, AppState, _FakeAgent]:
    state = AppState()
    state.project_id = "test-proj"
    state.dataset_id = "genealogy"
    state.gcs_bucket = "test-bucket"
    state.family_passcode = "correct-horse-battery"
    state.cookie_secure = cookie_secure

    fake_jpeg = _make_sample_jpeg_bytes()
    # Pre-seed media privacy cache: m_deceased is deceased-linked, m_living is living-only
    state._media_privacy_cache = {
        ("tree-1", "m_deceased"): (True, True),
        ("tree-1", "m_living"): (False, True),
    }
    state._media_cache_loaded_at = 10**12  # prevent live BQ refresh during test
    state.fetch_gcs_media = lambda tid, mh: fake_jpeg if (tid, mh) in state._media_privacy_cache else None  # type: ignore[method-assign]

    fake_agent = _FakeAgent()
    state._agent = fake_agent  # type: ignore[assignment]

    app = create_app(state)
    return TestClient(app), state, fake_agent


def test_healthz_is_public_and_api_requires_auth() -> None:
    client, _, _ = _build_test_client()
    assert client.get("/healthz").status_code == 200
    assert client.get("/api/session").json() == {"authenticated": False}
    assert client.post("/api/chat", json={"message": "hello"}).status_code == 401
    assert client.get("/api/media/tree-1/m_deceased").status_code == 401
    assert client.get("/api/decks/abc123.pptx").status_code == 401


def test_wrong_passcode_fails_and_rate_limits_after_5_attempts() -> None:
    client, _, _ = _build_test_client()
    for _ in range(5):
        r = client.post("/api/login", json={"passcode": "wrong-pass"})
        assert r.status_code == 401
    # 6th attempt must be rate limited (429)
    r6 = client.post("/api/login", json={"passcode": "wrong-pass"})
    assert r6.status_code == 429
    assert "Retry-After" in r6.headers


def test_valid_login_sets_httponly_cookie_and_enforces_media_privacy() -> None:
    client, state, fake_agent = _build_test_client(cookie_secure=False)
    r = client.post("/api/login", json={"passcode": "correct-horse-battery"})
    assert r.status_code == 200
    set_cookie = r.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie or "SameSite=Lax" in set_cookie

    assert client.get("/api/session").json() == {"authenticated": True}

    # Chat defaults to include_living=False and model_mode='fast'
    chat_r = client.post("/api/chat", json={"message": "How many ancestors?"})
    assert chat_r.status_code == 200
    assert fake_agent.calls[-1]["include_living"] is False
    assert fake_agent.calls[-1]["model_mode"] == "fast"

    # Deep Research mode passes 'deep' and arbitrary model strings are rejected (422)
    deep_r = client.post("/api/chat", json={"message": "Deep analysis", "model_mode": "deep"})
    assert deep_r.status_code == 200
    assert fake_agent.calls[-1]["model_mode"] == "deep"
    assert deep_r.json()["model_mode"] == "deep"

    bad_mode_r = client.post("/api/chat", json={"message": "Hack", "model_mode": "arbitrary-model"})
    assert bad_mode_r.status_code == 422

    # Media endpoint serves deceased photo, blocks living-only photo unless include_living=true
    r_dec = client.get("/api/media/tree-1/m_deceased")
    assert r_dec.status_code == 200
    assert r_dec.headers["content-type"] == "image/jpeg"
    assert "private" in r_dec.headers["cache-control"]

    r_liv_blocked = client.get("/api/media/tree-1/m_living")
    assert r_liv_blocked.status_code == 403

    r_liv_allowed = client.get("/api/media/tree-1/m_living?include_living=true")
    assert r_liv_allowed.status_code == 200

    # Store a deck bound to this session and verify download works
    sid = state.serializer.loads(client.cookies.get("lore_session"))["sid"]
    pptx_data = build_pptx_bytes("Test Deck", "Sub", [{"layout": "bullets", "heading": "H1", "bullets": ["B1"]}])
    state.store_deck("deck123", sid, pptx_data, "Test Deck")
    dl = client.get("/api/decks/deck123.pptx")
    assert dl.status_code == 200
    assert dl.content[:2] == b"PK"


def test_secure_cookie_flag_when_enabled() -> None:
    client, _, _ = _build_test_client(cookie_secure=True)
    r = client.post("/api/login", json={"passcode": "correct-horse-battery"})
    assert r.status_code == 200
    set_cookie = r.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "Secure" in set_cookie


# ---------------------------------------------------------------------------
# 4. PPTX Generation & Chart Spec Tests
# ---------------------------------------------------------------------------

def test_pptx_builder_embeds_photo_chart_and_speaker_notes() -> None:
    sample_jpeg = _make_sample_jpeg_bytes()
    chart_spec = {
        "title": "Births by Country",
        "chart_type": "bar",
        "labels": ["United States", "United Kingdom", "Germany"],
        "values": [296, 144, 45],
        "x_label": "Country",
        "y_label": "Ancestors",
    }
    fig = build_plotly_figure(chart_spec)
    assert fig["data"] and fig["layout"]["title"]

    slides = [
        {"layout": "title", "heading": "Family Voyages", "subheading": "1620 to 1900", "speaker_notes": "Intro note"},
        {
            "layout": "stats",
            "heading": "By the Numbers",
            "stats": [{"value": "639", "label": "Direct Ancestors"}, {"value": "14", "label": "Generations"}],
            "bullets": ["Verified across two family trees."],
            "speaker_notes": "Stats note",
        },
        {
            "layout": "photo",
            "heading": "Archival Portrait",
            "bullets": ["Preserved in open formats."],
            "media_ref": {"tree_id": "tree-1", "media_handle": "h1", "caption": "Sample Portrait"},
            "speaker_notes": "Photo note",
        },
        {
            "layout": "chart",
            "heading": "Where They Were Born",
            "chart_id": "c1",
            "bullets": ["Top three birth countries."],
            "speaker_notes": "Chart note",
        },
    ]

    raw = build_pptx_bytes(
        "Family Voyages",
        "1620 to 1900",
        slides,
        media_fetcher=lambda tid, mh: sample_jpeg if (tid, mh) == ("tree-1", "h1") else None,
        charts_by_id={"c1": chart_spec},
    )

    loaded = Presentation(io.BytesIO(raw))
    assert len(loaded.slides) == 4
    # Slide 3 (photo) and Slide 4 (chart) must each contain at least one embedded picture shape (shape_type == 13)
    photo_pics = [s for s in loaded.slides[2].shapes if s.shape_type == 13]
    chart_pics = [s for s in loaded.slides[3].shapes if s.shape_type == 13]
    assert len(photo_pics) == 1
    assert len(chart_pics) == 1
    assert loaded.slides[2].notes_slide.notes_text_frame.text == "Photo note"


def test_web_search_tool_is_opt_in_and_defaults_off() -> None:
    from agent import _build_tool_declarations
    from main import ChatRequest

    req = ChatRequest(message="Tell me about the 1630 migration")
    assert req.allow_web_search is False

    tools_off = _build_tool_declarations(allow_web_search=False)
    names_off = [d.name for d in tools_off[0].function_declarations]
    assert "search_web" not in names_off

    tools_on = _build_tool_declarations(allow_web_search=True)
    names_on = [d.name for d in tools_on[0].function_declarations]
    assert "search_web" in names_on


# ---------------------------------------------------------------------------
# 5. Public-Repo Privacy & Secrets Scan
# ---------------------------------------------------------------------------

def test_public_app_and_spec_files_contain_no_secrets_or_project_ids() -> None:
    files_to_scan = [
        REPO_ROOT / "specs" / "lore-explorer.md",
        REPO_ROOT / "scripts" / "upload_media_gcs.py",
        REPO_ROOT / "scripts" / "deploy_cloud_run.ps1",
        *sorted((REPO_ROOT / "apps" / "lore-explorer").rglob("*.py")),
        *sorted((REPO_ROOT / "apps" / "lore-explorer" / "static").glob("*")),
        REPO_ROOT / "apps" / "lore-explorer" / "Dockerfile",
    ]
    forbidden_patterns = [
        re.compile(r"genealogy-\d{6}"),  # real GCP project ID pattern
        re.compile(r"AIza[0-9A-Za-z_-]{30,}"),  # Google API key
        re.compile(r"BEGIN PRIVATE KEY"),
    ]
    for path in files_to_scan:
        if not path.is_file() or path.name == "test_app.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pat in forbidden_patterns:
            assert not pat.search(text), f"Sensitive pattern {pat.pattern!r} found in {path}"
