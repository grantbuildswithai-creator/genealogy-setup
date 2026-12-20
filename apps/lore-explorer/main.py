"""Ask Michael's Lore — FastAPI Cloud Run web application."""

from __future__ import annotations

from collections import defaultdict, deque
import hmac
import os
from pathlib import Path
import re
import secrets
import time
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from google.cloud import storage
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel, Field

from agent import LoreExplorerAgent
from bq_client import ReadOnlyBigQueryClient

load_dotenv()

STATIC_DIR = Path(__file__).parent / "static"
SESSION_COOKIE_NAME = "lore_session"
SESSION_MAX_AGE = 7 * 24 * 3600  # 7 days
LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_MAX_FAILURES = 5
CHAT_WINDOW_SECONDS = 3600
CHAT_MAX_MESSAGES = 30
DECK_TTL_SECONDS = 3600
DECK_MAX_STORED = 40
MEDIA_CACHE_TTL_SECONDS = 600

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class SlidingWindowRateLimiter:
    """In-memory per-key sliding window rate limiter."""

    def __init__(self, max_events: int, window_seconds: int) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        dq = self._events[key]
        cutoff = now - self.window_seconds
        while dq and dq[0] < cutoff:
            dq.popleft()
        return dq

    def is_limited(self, key: str) -> bool:
        now = time.monotonic()
        dq = self._prune(key, now)
        return len(dq) >= self.max_events

    def record(self, key: str) -> None:
        now = time.monotonic()
        dq = self._prune(key, now)
        dq.append(now)

    def reset(self, key: str) -> None:
        self._events.pop(key, None)


class LoginRequest(BaseModel):
    passcode: str = Field(..., min_length=1, max_length=256)


class ChatTurn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: list[ChatTurn] = Field(default_factory=list)
    include_living: bool = False
    model_mode: Literal["fast", "deep"] = "fast"
    allow_web_search: bool = False


class AppState:
    """Holds runtime dependencies; overridable in unit tests."""

    def __init__(self) -> None:
        self.project_id = os.environ.get("GCP_PROJECT_ID", "")
        self.dataset_id = os.environ.get("BQ_DATASET", "genealogy")
        self.gcs_bucket = os.environ.get("GCS_BUCKET", "")
        self.vertex_location = os.environ.get("VERTEX_LOCATION", "global")
        self.gemini_model = os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen")
        self.gemini_deep_model = os.environ.get("GEMINI_DEEP_MODEL", "gemini-4-neon")
        self.family_passcode = os.environ.get("FAMILY_PASSCODE", "")
        self.session_secret = os.environ.get("SESSION_SECRET", "") or secrets.token_hex(32)
        # Enforce Secure cookies on Cloud Run (K_SERVICE set) or when COOKIE_SECURE=true
        cookie_secure_env = os.environ.get("COOKIE_SECURE", "").strip().lower()
        if cookie_secure_env in ("true", "1", "yes"):
            self.cookie_secure = True
        elif cookie_secure_env in ("false", "0", "no"):
            self.cookie_secure = False
        else:
            self.cookie_secure = bool(os.environ.get("K_SERVICE"))

        self.serializer = URLSafeTimedSerializer(self.session_secret, salt="lore-explorer-session-v1")
        self.login_limiter = SlidingWindowRateLimiter(LOGIN_MAX_FAILURES, LOGIN_WINDOW_SECONDS)
        self.chat_limiter = SlidingWindowRateLimiter(CHAT_MAX_MESSAGES, CHAT_WINDOW_SECONDS)

        # deck_id -> (session_id, expires_at, pptx_bytes, title)
        self.decks: dict[str, tuple[str, float, bytes, str]] = {}

        # (tree_id, media_handle) -> (has_deceased_link: bool, has_any_link: bool)
        self._media_privacy_cache: dict[tuple[str, str], tuple[bool, bool]] = {}
        self._media_cache_loaded_at: float = 0.0

        self._bq: ReadOnlyBigQueryClient | None = None
        self._gcs: storage.Client | None = None
        self._agent: LoreExplorerAgent | None = None

    @property
    def bq(self) -> ReadOnlyBigQueryClient:
        if self._bq is None:
            self._bq = ReadOnlyBigQueryClient(project_id=self.project_id, dataset_id=self.dataset_id)
        return self._bq

    @property
    def gcs(self) -> storage.Client:
        if self._gcs is None:
            self._gcs = storage.Client(project=self.project_id)
        return self._gcs

    def _refresh_media_privacy_cache(self) -> None:
        now = time.monotonic()
        if self._media_privacy_cache and (now - self._media_cache_loaded_at) < MEDIA_CACHE_TTL_SECONDS:
            return
        sql = f"""
        WITH direct_links AS (
            SELECT mr.tree_id, mr.media_handle, p.is_living, p.is_private
            FROM `{self.project_id}.{self.dataset_id}.media_refs` mr
            JOIN `{self.project_id}.{self.dataset_id}.people` p
              ON mr.tree_id = p.tree_id AND mr.owner_handle = p.handle
            WHERE mr.owner_type = 'person'
            UNION ALL
            SELECT mr.tree_id, mr.media_handle, p.is_living, p.is_private
            FROM `{self.project_id}.{self.dataset_id}.media_refs` mr
            JOIN `{self.project_id}.{self.dataset_id}.event_refs` er
              ON mr.tree_id = er.tree_id AND mr.owner_handle = er.event_handle
            JOIN `{self.project_id}.{self.dataset_id}.people` p
              ON er.tree_id = p.tree_id AND er.owner_handle = p.handle
            WHERE mr.owner_type = 'event' AND er.owner_type = 'person'
        )
        SELECT
            dl.tree_id,
            dl.media_handle,
            LOGICAL_OR(NOT COALESCE(dl.is_living, TRUE) AND NOT COALESCE(dl.is_private, FALSE)) AS has_deceased_link
        FROM direct_links dl
        INNER JOIN `{self.project_id}.{self.dataset_id}.media_cloud_assets` mca
          ON dl.tree_id = mca.tree_id AND dl.media_handle = mca.media_handle
        GROUP BY dl.tree_id, dl.media_handle
        """
        res = self.bq.run_query(sql, include_living=True, max_rows=50000)
        cache: dict[tuple[str, str], tuple[bool, bool]] = {}
        for row in res.rows:
            cache[(row["tree_id"], row["media_handle"])] = (bool(row.get("has_deceased_link")), True)
        self._media_privacy_cache = cache
        self._media_cache_loaded_at = now

    def is_media_allowed(self, tree_id: str, media_handle: str, include_living: bool) -> bool:
        if not SAFE_ID_RE.match(tree_id) or not SAFE_ID_RE.match(media_handle):
            return False
        self._refresh_media_privacy_cache()
        entry = self._media_privacy_cache.get((tree_id, media_handle))
        if entry is None:
            return False
        has_deceased_link, has_any_link = entry
        return has_any_link if include_living else has_deceased_link

    def fetch_gcs_media(self, tree_id: str, media_handle: str) -> bytes | None:
        if not SAFE_ID_RE.match(tree_id) or not SAFE_ID_RE.match(media_handle):
            return None
        blob_name = f"media/web/{tree_id}/{media_handle}.jpg"
        bucket = self.gcs.bucket(self.gcs_bucket)
        blob = bucket.blob(blob_name)
        if not blob.exists():
            return None
        return blob.download_as_bytes()

    @property
    def agent(self) -> LoreExplorerAgent:
        if self._agent is None:
            self._agent = LoreExplorerAgent(
                project_id=self.project_id,
                dataset_id=self.dataset_id,
                vertex_location=self.vertex_location,
                preferred_model=self.gemini_model,
                deep_model=self.gemini_deep_model,
                bq_client=self.bq,
                media_fetcher=self.fetch_gcs_media,
                media_privacy_checker=self.is_media_allowed,
            )
        return self._agent

    def store_deck(self, deck_id: str, session_id: str, pptx_bytes: bytes, title: str) -> None:
        now = time.monotonic()
        # Evict expired decks
        expired = [k for k, v in self.decks.items() if v[1] < now]
        for k in expired:
            self.decks.pop(k, None)
        while len(self.decks) >= DECK_MAX_STORED:
            oldest_key = next(iter(self.decks))
            self.decks.pop(oldest_key, None)
        self.decks[deck_id] = (session_id, now + DECK_TTL_SECONDS, pptx_bytes, title)

    def get_deck(self, deck_id: str, session_id: str) -> tuple[bytes, str] | None:
        entry = self.decks.get(deck_id)
        if not entry:
            return None
        owner_sid, expires_at, data, title = entry
        if time.monotonic() > expires_at or not hmac.compare_digest(owner_sid, session_id):
            return None
        return data, title


def create_app(state: AppState | None = None) -> FastAPI:
    app = FastAPI(title="Ask Michael's Lore", docs_url=None, redoc_url=None, openapi_url=None)
    app_state = state or AppState()
    app.state.ctx = app_state

    def get_client_ip(request: Request) -> str:
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            return xff.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def get_session_id(request: Request) -> str | None:
        raw_cookie = request.cookies.get(SESSION_COOKIE_NAME)
        if not raw_cookie:
            return None
        try:
            payload = app_state.serializer.loads(raw_cookie, max_age=SESSION_MAX_AGE)
            if isinstance(payload, dict) and isinstance(payload.get("sid"), str):
                return payload["sid"]
        except (BadSignature, SignatureExpired):
            return None
        return None

    def require_session(request: Request) -> str:
        sid = get_session_id(request)
        if not sid:
            raise HTTPException(status_code=401, detail="Authentication required.")
        return sid

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/session")
    def session_status(request: Request) -> dict[str, bool]:
        return {"authenticated": get_session_id(request) is not None}

    @app.post("/api/login")
    def login(body: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
        if not app_state.family_passcode:
            raise HTTPException(status_code=503, detail="Family passcode is not configured on the server.")

        client_ip = get_client_ip(request)
        if app_state.login_limiter.is_limited(client_ip):
            raise HTTPException(
                status_code=429,
                detail="Too many failed login attempts. Please wait 15 minutes and try again.",
                headers={"Retry-After": str(LOGIN_WINDOW_SECONDS)},
            )

        if not hmac.compare_digest(body.passcode.encode("utf-8"), app_state.family_passcode.encode("utf-8")):
            app_state.login_limiter.record(client_ip)
            raise HTTPException(status_code=401, detail="Incorrect family passcode.")

        app_state.login_limiter.reset(client_ip)
        sid = secrets.token_hex(16)
        token = app_state.serializer.dumps({"sid": sid, "v": 1})
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=token,
            max_age=SESSION_MAX_AGE,
            httponly=True,
            secure=app_state.cookie_secure,
            samesite="lax",
            path="/",
        )
        return {"authenticated": True}

    @app.post("/api/logout")
    def logout(response: Response) -> dict[str, bool]:
        response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
        return {"authenticated": False}

    @app.post("/api/chat")
    def chat(body: ChatRequest, request: Request) -> JSONResponse:
        sid = require_session(request)
        if app_state.chat_limiter.is_limited(sid):
            raise HTTPException(
                status_code=429,
                detail="Hourly message limit reached (30 messages/hour). Please try again shortly.",
                headers={"Retry-After": "300"},
            )
        app_state.chat_limiter.record(sid)

        history = [{"role": t.role, "content": t.content} for t in body.history]
        result = app_state.agent.run_turn(
            message=body.message,
            history=history,
            include_living=body.include_living,
            model_mode=body.model_mode,
            allow_web_search=body.allow_web_search,
        )
        if result.deck and result.pptx_bytes:
            app_state.store_deck(
                deck_id=result.deck["deck_id"],
                session_id=sid,
                pptx_bytes=result.pptx_bytes,
                title=result.deck["title"],
            )

        return JSONResponse({
            "answer_markdown": result.answer_markdown,
            "sql_queries": result.sql_queries,
            "web_sources": result.web_sources,
            "media": result.media,
            "charts": result.charts,
            "deck": result.deck,
            "model_used": result.model_used,
            "model_mode": body.model_mode,
            "web_search_enabled": body.allow_web_search,
        })

    @app.get("/api/media/{tree_id}/{media_handle}")
    def get_media(tree_id: str, media_handle: str, request: Request, include_living: bool = False) -> Response:
        require_session(request)
        if not SAFE_ID_RE.match(tree_id) or not SAFE_ID_RE.match(media_handle):
            raise HTTPException(status_code=400, detail="Invalid media identifier.")
        if not app_state.is_media_allowed(tree_id, media_handle, include_living):
            raise HTTPException(status_code=403, detail="Media item is unavailable under the current privacy setting.")
        data = app_state.fetch_gcs_media(tree_id, media_handle)
        if not data:
            raise HTTPException(status_code=404, detail="Media item not found.")
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    @app.get("/api/decks/{deck_id}.pptx")
    def download_deck(deck_id: str, request: Request) -> Response:
        sid = require_session(request)
        if not SAFE_ID_RE.match(deck_id):
            raise HTTPException(status_code=400, detail="Invalid deck identifier.")
        found = app_state.get_deck(deck_id, sid)
        if not found:
            raise HTTPException(status_code=404, detail="Presentation expired or not found.")
        data, title = found
        safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", title).strip("-").lower()[:48] or "michaels-lore-deck"
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_slug}.pptx"',
                "Cache-Control": "private, no-store",
            },
        )

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
