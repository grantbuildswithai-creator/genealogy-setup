"""Vertex AI Gemini multimodal genealogy agent with 5 safe server-side tools."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any, Callable
import uuid

from google import genai
from google.genai import types

from bq_client import ReadOnlyBigQueryClient, UnsafeSQLError
from pptx_builder import build_pptx_bytes

MAX_TOOL_ROUNDS = 8
DEFAULT_FAST_MODEL = "gemini-4-hydrogen"
DEFAULT_DEEP_MODEL = "gemini-4-neon"
FALLBACK_MODELS = ["gemini-4-hydrogen", "gemini-3-flash-preview"]

PLOTLY_PALETTE = ["#B85D3B", "#2A6F7B", "#1B2A4A", "#C89D54", "#7A5C88", "#5E8C61"]


@dataclass
class AgentTurnResult:
    answer_markdown: str
    sql_queries: list[dict[str, Any]] = field(default_factory=list)
    web_sources: list[dict[str, Any]] = field(default_factory=list)
    media: list[dict[str, Any]] = field(default_factory=list)
    charts: list[dict[str, Any]] = field(default_factory=list)
    deck: dict[str, Any] | None = None
    pptx_bytes: bytes | None = None
    model_used: str = ""


def build_plotly_figure(spec: dict[str, Any]) -> dict[str, Any]:
    """Convert a structured chart spec into a safe, styled Plotly.js {data, layout} dict."""
    chart_type = str(spec.get("chart_type", "bar")).lower()
    title = str(spec.get("title") or "")
    subtitle = str(spec.get("subtitle") or "")
    labels = list(spec.get("labels") or [])
    values = [float(v) for v in (spec.get("values") or [])]
    series_name = str(spec.get("series_name") or "Count")
    x_label = str(spec.get("x_label") or "")
    y_label = str(spec.get("y_label") or "")
    extra_series = spec.get("extra_series") or []

    traces: list[dict[str, Any]] = []
    layout: dict[str, Any] = {
        "title": {
            "text": f"<b>{title}</b>" + (f"<br><span style='font-size:12px;color:#6E7685'>{subtitle}</span>" if subtitle else ""),
            "font": {"family": "Fraunces, Georgia, serif", "size": 18, "color": "#1B2A4A"},
        },
        "paper_bgcolor": "#FAF6EE",
        "plot_bgcolor": "#FAF6EE",
        "font": {"family": "Nunito, system-ui, sans-serif", "color": "#1B2A4A"},
        "margin": {"t": 64, "r": 24, "b": 56, "l": 56},
        "autosize": True,
    }

    if chart_type == "hbar":
        traces.append({
            "type": "bar",
            "orientation": "h",
            "y": labels,
            "x": values,
            "name": series_name,
            "marker": {"color": PLOTLY_PALETTE[1]},
        })
        layout["yaxis"] = {"autorange": "reversed", "automargin": True}
        layout["xaxis"] = {"title": x_label or y_label, "gridcolor": "#E5DAC7"}
    elif chart_type == "line":
        traces.append({
            "type": "scatter",
            "mode": "lines+markers",
            "x": labels,
            "y": values,
            "name": series_name,
            "line": {"color": PLOTLY_PALETTE[0], "width": 3},
            "marker": {"size": 7},
        })
        for idx, ser in enumerate(extra_series):
            traces.append({
                "type": "scatter",
                "mode": "lines+markers",
                "x": labels,
                "y": [float(v) for v in (ser.get("values") or [])],
                "name": str(ser.get("name") or f"Series {idx + 2}"),
                "line": {"color": PLOTLY_PALETTE[(idx + 1) % len(PLOTLY_PALETTE)], "width": 2.5},
                "marker": {"size": 6},
            })
        layout["xaxis"] = {"title": x_label, "gridcolor": "#E5DAC7"}
        layout["yaxis"] = {"title": y_label, "gridcolor": "#E5DAC7"}
    elif chart_type == "scatter":
        traces.append({
            "type": "scatter",
            "mode": "markers",
            "x": labels,
            "y": values,
            "name": series_name,
            "marker": {"color": PLOTLY_PALETTE[0], "size": 10},
        })
        layout["xaxis"] = {"title": x_label, "gridcolor": "#E5DAC7"}
        layout["yaxis"] = {"title": y_label, "gridcolor": "#E5DAC7"}
    elif chart_type == "pie":
        traces.append({
            "type": "pie",
            "labels": labels,
            "values": values,
            "marker": {"colors": PLOTLY_PALETTE},
            "hole": 0.32,
        })
    elif chart_type == "treemap":
        traces.append({
            "type": "treemap",
            "labels": labels,
            "parents": ["" for _ in labels],
            "values": values,
            "marker": {"colors": PLOTLY_PALETTE},
        })
    elif chart_type == "choropleth_world":
        traces.append({
            "type": "choropleth",
            "locationmode": "country names",
            "locations": labels,
            "z": values,
            "colorscale": [[0, "#EFE5D1"], [0.4, "#D49B6A"], [1, "#9B3D22"]],
            "colorbar": {"title": series_name},
        })
        layout["geo"] = {
            "bgcolor": "#FAF6EE",
            "showframe": False,
            "showcoastlines": True,
            "coastlinecolor": "#C5B9A5",
            "projection": {"type": "natural earth"},
        }
        layout["margin"] = {"t": 64, "r": 12, "b": 12, "l": 12}
    elif chart_type == "choropleth_us":
        traces.append({
            "type": "choropleth",
            "locationmode": "USA-states",
            "locations": labels,
            "z": values,
            "colorscale": [[0, "#EFE5D1"], [0.4, "#5E9EA8"], [1, "#1B2A4A"]],
            "colorbar": {"title": series_name},
        })
        layout["geo"] = {
            "scope": "usa",
            "bgcolor": "#FAF6EE",
            "lakecolor": "#FAF6EE",
        }
        layout["margin"] = {"t": 64, "r": 12, "b": 12, "l": 12}
    else:
        # Default vertical bar chart
        traces.append({
            "type": "bar",
            "x": labels,
            "y": values,
            "name": series_name,
            "marker": {"color": PLOTLY_PALETTE[0]},
        })
        for idx, ser in enumerate(extra_series):
            traces.append({
                "type": "bar",
                "x": labels,
                "y": [float(v) for v in (ser.get("values") or [])],
                "name": str(ser.get("name") or f"Series {idx + 2}"),
                "marker": {"color": PLOTLY_PALETTE[(idx + 1) % len(PLOTLY_PALETTE)]},
            })
        layout["xaxis"] = {"title": x_label, "automargin": True}
        layout["yaxis"] = {"title": y_label, "gridcolor": "#E5DAC7"}
        if extra_series:
            layout["barmode"] = "group"

    return {"data": traces, "layout": layout}


def build_system_instruction(
    project_id: str,
    dataset_id: str,
    include_living: bool,
    allow_web_search: bool = False,
) -> str:
    privacy_mode = (
        "INCLUDE LIVING RELATIVES is currently ON (explicitly requested by the authenticated family user)."
        if include_living
        else "DECEASED ANCESTORS ONLY is currently ON (default). Never attempt to retrieve or mention living relatives (`is_living = TRUE`) or private records (`is_private = TRUE`)."
    )
    web_mode = (
        "WEB SEARCH IS ON: You may call `search_web` ONLY for public historical context (towns, migration waves, ships, wars, census history, historical occupations, or public historical records). NEVER include living relatives' names, private family details, or personal identifiers in any web search query. Always distinguish between facts from our family archive and outside historical context from the web."
        if allow_web_search
        else "WEB SEARCH IS OFF: Answer strictly from our family archive tools. If the user asks for outside historical research from the web, politely let them know they can turn on the **Web search** toggle in the top bar."
    )
    ds = f"`{project_id}.{dataset_id}`"
    return f"""You are **Ask Michael's Lore**, a warm, accurate family genealogy historian and archival research assistant.
You answer family members' questions ONLY from real data retrieved via your tools.

## Strict Grounding Rules
1. **Never fabricate** ancestors, dates, relationships, stories, places, or media handles. If the archive does not contain a fact, say so plainly.
2. Always run `run_bigquery_sql` before answering factual genealogy questions. Cite the concrete figures, dates, tree/source records, and note when two trees disagree.
3. **Privacy Mode:** {privacy_mode}
4. **Web Search Mode:** {web_mode}
5. Use warm, plain English suitable for non-technical relatives (define genealogy terms briefly when helpful).

## BigQuery Schema ({ds})
- `{project_id}.{dataset_id}.v_direct_ancestors_merged` — Deduplicated direct-line ancestors across both trees (canonical_path, min_generation, lineage_path_count, root_side, trees, records, full_name, given_name, surname, gender, birth_year, birth_place, birth_country, birth_region, death_year, death_place, is_living). Prefer this view for direct-line questions ("our ancestors", "where did we come from", generations, birthplaces).
- `{project_id}.{dataset_id}.v_direct_ancestors_distinct` — Per-tree direct ancestors (tree_id, person_handle, min_generation, root_side, full_name, birth_year, birth_place, birth_country, birth_region, death_year, is_living).
- `{project_id}.{dataset_id}.v_people_enriched` — All people across both trees (`tree-1` and `tree-2`) with normalized birth/death countries & regions (tree_id, handle, gramps_id, full_name, given_name, surname, gender, birth_date_text, birth_year, birth_century, birth_place, birth_country, birth_region, death_date_text, death_year, death_place, death_country, death_region, is_private, is_living).
- `{project_id}.{dataset_id}.v_places_enriched` — Places with Gemini-normalized `normalized_country` and `normalized_region`.
- `{project_id}.{dataset_id}.v_migration_timeline` — Events grouped by century, event_type, normalized_country, normalized_region.
- `{project_id}.{dataset_id}.v_common_names` — Common given names and surnames by century.
- `{project_id}.{dataset_id}.v_person_media` — Links people and their events to media records (tree_id, person_handle, full_name, birth_year, death_year, is_living, is_private, is_direct_ancestor, min_generation, root_side, media_handle, src, mime, media_description, link_source, event_type, event_year, event_description, seq).
- `{project_id}.{dataset_id}.media_cloud_assets` — Manifest of images actually uploaded to private GCS (tree_id, media_handle, gcs_object, width, height, byte_size). Always inner-join with `media_cloud_assets` when checking which photos can be displayed.
- Base tables: `people`, `families`, `family_children`, `events`, `event_refs`, `places`, `notes`, `note_refs`, `sources`, `citations`, `citation_refs`, `media`, `media_refs`.
- **Domain Tips:**
  - Rich story text (immigration ships, occupations, anecdotes, military service) usually lives in `events.description` (joined to people via `event_refs` where `owner_type = 'person'`).
  - Long notes often record attached census/passenger/lineage-society records.
  - Because `tree-1` and `tree-2` overlap, use `v_direct_ancestors_merged` for combined direct-line counts so people are not double-counted.

## Using Your Multimodal Tools
- **Photos:** Call `find_person_media` whenever the user asks for photos, portraits, documents, or spotlights—or proactively include 2–4 real ancestor portraits when telling a rich story about direct ancestors.
- **Vision OCR / Description:** When asked to read handwriting, transcribe a newspaper/census clipping, or describe an image (or given a `tree_id`/`media_handle`), call `inspect_media_image`.
- **Charts & Maps:** Call `render_chart` whenever visualizing counts, timelines, distributions, or maps (`choropleth_world` uses modern English country names like `"United States"`, `"United Kingdom"`, `"Germany"`; `choropleth_us` uses 2-letter US state abbreviations like `"MA"`, `"CA"`, `"CT"`).
- **Presentations:** When the user asks for a slideshow, deck, or presentation:
  1. First run BigQuery queries to gather verified facts and call `find_person_media` for real ancestor portraits.
  2. Optionally call `render_chart` for any data visuals (note the returned `chart_id` so you can embed it in a chart slide!).
  3. Call `create_presentation` with 4–10 crisp slides mixing layouts (`title`, `stats`, `chart`, `photo`, `bullets`), concise bullets, source citations, and warm speaker notes.
"""


def _build_tool_declarations(allow_web_search: bool = False) -> list[types.Tool]:
    declarations = [
                types.FunctionDeclaration(
                    name="run_bigquery_sql",
                    description="Run a single read-only BigQuery Standard SQL SELECT or WITH query against the genealogy dataset.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "sql": {"type": "string", "description": "Valid BigQuery Standard SQL SELECT or WITH query."},
                            "description": {"type": "string", "description": "Plain-English summary of what this query checks."},
                        },
                        "required": ["sql", "description"],
                    },
                ),
                types.FunctionDeclaration(
                    name="find_person_media",
                    description="Find verified archival photos and documents stored in private GCS for matching ancestors or events.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "search_query": {
                                "type": "string",
                                "description": "Optional name, surname, or topic keyword (leave empty for oldest/top direct-ancestor photos).",
                            },
                            "person_handles": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Optional list of Gramps person_handle IDs to fetch media for.",
                            },
                            "limit": {"type": "integer", "description": "Max photos to return (1-16, default 8)."},
                        },
                    },
                ),
                types.FunctionDeclaration(
                    name="inspect_media_image",
                    description="Fetch a private archival image from GCS and analyze/transcribe it with Gemini Vision.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "tree_id": {"type": "string", "description": "Tree ID (e.g. tree-1 or tree-2)."},
                            "media_handle": {"type": "string", "description": "Gramps media_handle ID."},
                            "prompt": {"type": "string", "description": "What to read, transcribe, or describe in the image."},
                        },
                        "required": ["tree_id", "media_handle", "prompt"],
                    },
                ),
                types.FunctionDeclaration(
                    name="render_chart",
                    description="Render an interactive Plotly chart or geographic map in the user's chat and return a chart_id usable in presentations.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "subtitle": {"type": "string"},
                            "chart_type": {
                                "type": "string",
                                "enum": ["bar", "hbar", "line", "scatter", "pie", "treemap", "choropleth_world", "choropleth_us"],
                            },
                            "labels": {"type": "array", "items": {"type": "string"}},
                            "values": {"type": "array", "items": {"type": "number"}},
                            "series_name": {"type": "string"},
                            "x_label": {"type": "string"},
                            "y_label": {"type": "string"},
                            "extra_series": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "values": {"type": "array", "items": {"type": "number"}},
                                    },
                                    "required": ["name", "values"],
                                },
                            },
                        },
                        "required": ["title", "chart_type", "labels", "values"],
                    },
                ),
                types.FunctionDeclaration(
                    name="create_presentation",
                    description="Create both an in-app interactive slideshow preview and a downloadable .pptx presentation (for Google Slides).",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "subtitle": {"type": "string"},
                            "slides": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "layout": {
                                            "type": "string",
                                            "enum": ["title", "bullets", "photo", "chart", "stats"],
                                        },
                                        "heading": {"type": "string"},
                                        "subheading": {"type": "string"},
                                        "bullets": {"type": "array", "items": {"type": "string"}},
                                        "stats": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "value": {"type": "string"},
                                                    "label": {"type": "string"},
                                                },
                                                "required": ["value", "label"],
                                            },
                                        },
                                        "media_ref": {
                                            "type": "object",
                                            "properties": {
                                                "tree_id": {"type": "string"},
                                                "media_handle": {"type": "string"},
                                                "caption": {"type": "string"},
                                            },
                                        },
                                        "chart_id": {"type": "string"},
                                        "citation": {"type": "string"},
                                        "speaker_notes": {"type": "string"},
                                    },
                                    "required": ["layout", "heading"],
                                },
                            },
                        },
                        "required": ["title", "subtitle", "slides"],
                    },
                ),
            ]
    if allow_web_search:
        declarations.append(
            types.FunctionDeclaration(
                name="search_web",
                description=(
                    "Search the public web via Google Search for historical context (towns, ships, wars, "
                    "migration waves, historical occupations, public historical records). Never pass living "
                    "relatives' names or private family data."
                ),
                parameters_json_schema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Public historical search query (no living relatives' names or private data).",
                        },
                    },
                    "required": ["query"],
                },
            )
        )
    return [types.Tool(function_declarations=declarations)]


class LoreExplorerAgent:
    """Runs grounded multimodal Gemini turns against BigQuery + private GCS."""

    def __init__(
        self,
        *,
        project_id: str,
        dataset_id: str,
        vertex_location: str,
        preferred_model: str,
        deep_model: str = DEFAULT_DEEP_MODEL,
        bq_client: ReadOnlyBigQueryClient,
        media_fetcher: Callable[[str, str], bytes | None],
        media_privacy_checker: Callable[[str, str, bool], bool],
        genai_client: genai.Client | None = None,
    ) -> None:
        self.project_id = project_id
        self.dataset_id = dataset_id
        self.vertex_location = vertex_location
        self.preferred_model = preferred_model or DEFAULT_FAST_MODEL
        self.deep_model = deep_model or DEFAULT_DEEP_MODEL
        self.bq = bq_client
        self.media_fetcher = media_fetcher
        self.media_privacy_checker = media_privacy_checker
        self._genai = genai_client

    @property
    def genai_client(self) -> genai.Client:
        if self._genai is None:
            self._genai = genai.Client(vertexai=True, project=self.project_id, location=self.vertex_location)
        return self._genai

    def _model_candidates(self, model_mode: str = "fast") -> list[str]:
        """Strict allow-list mapping UI mode ('fast' | 'deep') to approved Vertex AI models."""
        primary = self.deep_model if model_mode == "deep" else self.preferred_model
        candidates = [primary, self.preferred_model, *FALLBACK_MODELS]
        out: list[str] = []
        for m in candidates:
            if m and m not in out:
                out.append(m)
        return out

    def _generate_with_fallback(
        self,
        contents: list[Any],
        config: types.GenerateContentConfig,
        model_mode: str = "fast",
    ) -> tuple[Any, str]:
        last_exc: Exception | None = None
        for model in self._model_candidates(model_mode):
            try:
                resp = self.genai_client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config,
                )
                return resp, model
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                if any(tok in msg for tok in ("not found", "404", "does not have access", "unsupported", "unavailable")):
                    continue
                raise
        raise RuntimeError(f"No usable Vertex AI Gemini model available: {last_exc}")

    def _tool_run_bigquery_sql(
        self,
        args: dict[str, Any],
        include_living: bool,
        sql_log: list[dict[str, Any]],
    ) -> dict[str, Any]:
        sql = str(args.get("sql") or "")
        desc = str(args.get("description") or "BigQuery query")
        try:
            res = self.bq.run_query(sql, include_living=include_living)
            sql_log.append({
                "description": desc,
                "sql": sql.strip(),
                "row_count": res.row_count,
                "truncated": res.truncated,
            })
            # Cap payload returned to Gemini to keep token usage compact
            return {
                "columns": res.columns,
                "row_count": res.row_count,
                "truncated": res.truncated,
                "rows": res.rows[:100],
            }
        except UnsafeSQLError as exc:
            return {"error": f"SQL blocked by safety policy: {exc}"}
        except Exception as exc:
            return {"error": f"BigQuery error: {exc.__class__.__name__}: {str(exc)[:300]}"}

    def _tool_find_person_media(
        self,
        args: dict[str, Any],
        include_living: bool,
        media_out: list[dict[str, Any]],
        seen_media: set[tuple[str, str]],
    ) -> dict[str, Any]:
        search_q = str(args.get("search_query") or "").strip().lower()
        handles = [str(h).strip() for h in (args.get("person_handles") or []) if str(h).strip()]
        limit = max(1, min(16, int(args.get("limit") or 8)))

        from google.cloud import bigquery as bq_mod

        where_clauses = ["1=1"]
        params: list[Any] = []
        if search_q:
            where_clauses.append(
                "(LOWER(COALESCE(pm.full_name, '')) LIKE @pattern "
                "OR LOWER(COALESCE(pm.media_description, '')) LIKE @pattern "
                "OR LOWER(COALESCE(pm.event_description, '')) LIKE @pattern "
                "OR LOWER(COALESCE(pm.event_type, '')) LIKE @pattern)"
            )
            params.append(bq_mod.ScalarQueryParameter("pattern", "STRING", f"%{search_q}%"))
        if handles:
            where_clauses.append("pm.person_handle IN UNNEST(@handles)")
            params.append(bq_mod.ArrayQueryParameter("handles", "STRING", handles))

        sql = f"""
        SELECT
            pm.tree_id,
            pm.media_handle,
            ANY_VALUE(pm.person_handle) AS person_handle,
            ANY_VALUE(pm.full_name) AS full_name,
            ANY_VALUE(pm.birth_year) AS birth_year,
            ANY_VALUE(pm.death_year) AS death_year,
            ANY_VALUE(pm.min_generation) AS min_generation,
            ANY_VALUE(pm.root_side) AS root_side,
            ANY_VALUE(pm.media_description) AS media_description,
            ANY_VALUE(pm.link_source) AS link_source,
            ANY_VALUE(pm.event_type) AS event_type,
            ANY_VALUE(pm.event_year) AS event_year,
            ANY_VALUE(pm.is_living) AS is_living,
            ANY_VALUE(pm.is_private) AS is_private,
            ANY_VALUE(mca.width) AS width,
            ANY_VALUE(mca.height) AS height
        FROM `{self.project_id}.{self.dataset_id}.v_person_media` pm
        INNER JOIN `{self.project_id}.{self.dataset_id}.media_cloud_assets` mca
          ON pm.tree_id = mca.tree_id AND pm.media_handle = mca.media_handle
        WHERE {' AND '.join(where_clauses)}
        GROUP BY pm.tree_id, pm.media_handle
        ORDER BY
            ANY_VALUE(CASE WHEN pm.link_source = 'person' THEN 0 ELSE 1 END),
            ANY_VALUE(COALESCE(pm.birth_year, 9999)) ASC,
            pm.tree_id, pm.media_handle
        LIMIT {limit}
        """
        try:
            res = self.bq.run_query(sql, include_living=include_living, max_rows=limit, query_parameters=params)
        except Exception as exc:
            return {"error": f"Media lookup failed: {exc.__class__.__name__}: {str(exc)[:240]}"}

        items: list[dict[str, Any]] = []
        living_qs = "?include_living=true" if include_living else ""
        for row in res.rows:
            key = (row["tree_id"], row["media_handle"])
            item = {
                "tree_id": row["tree_id"],
                "media_handle": row["media_handle"],
                "full_name": row.get("full_name") or "Unknown ancestor",
                "birth_year": row.get("birth_year"),
                "death_year": row.get("death_year"),
                "min_generation": row.get("min_generation"),
                "root_side": row.get("root_side"),
                "description": row.get("media_description") or row.get("event_type") or "Archival image",
                "link_source": row.get("link_source"),
                "event_type": row.get("event_type"),
                "event_year": row.get("event_year"),
                "width": row.get("width"),
                "height": row.get("height"),
                "image_url": f"/api/media/{row['tree_id']}/{row['media_handle']}{living_qs}",
            }
            items.append(item)
            if key not in seen_media:
                seen_media.add(key)
                media_out.append(item)

        return {"count": len(items), "media": items}

    def _tool_inspect_media_image(
        self,
        args: dict[str, Any],
        include_living: bool,
        media_out: list[dict[str, Any]],
        seen_media: set[tuple[str, str]],
        model_mode: str = "fast",
    ) -> dict[str, Any]:
        tree_id = str(args.get("tree_id") or "").strip()
        media_handle = str(args.get("media_handle") or "").strip()
        prompt = str(args.get("prompt") or "Describe this archival photo or transcribe any legible text.").strip()

        if not self.media_privacy_checker(tree_id, media_handle, include_living):
            return {"error": "This media item is restricted under the current deceased-only privacy filter or not found."}

        img_bytes = self.media_fetcher(tree_id, media_handle)
        if not img_bytes:
            return {"error": f"Image {tree_id}/{media_handle} could not be loaded from private storage."}

        key = (tree_id, media_handle)
        if key not in seen_media:
            seen_media.add(key)
            living_qs = "?include_living=true" if include_living else ""
            media_out.append({
                "tree_id": tree_id,
                "media_handle": media_handle,
                "full_name": "Inspected archival record",
                "description": f"{tree_id} / {media_handle}",
                "image_url": f"/api/media/{tree_id}/{media_handle}{living_qs}",
            })

        try:
            vision_resp, _ = self._generate_with_fallback(
                contents=[
                    types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                    (
                        "You are examining a historical family archive image. "
                        "Be factual and careful: transcribe legible text verbatim, note illegible words as [illegible], "
                        "and do not invent names or dates not visible in the image.\n\n"
                        f"User request: {prompt}"
                    ),
                ],
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    thinking_config=types.ThinkingConfig(thinking_level="LOW"),
                ),
                model_mode=model_mode,
            )
            return {"tree_id": tree_id, "media_handle": media_handle, "analysis": vision_resp.text or "(No analysis returned)"}
        except Exception as exc:
            return {"error": f"Vision inspection error: {exc.__class__.__name__}: {str(exc)[:240]}"}

    def _tool_render_chart(
        self,
        args: dict[str, Any],
        charts_out: list[dict[str, Any]],
        charts_by_id: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        chart_id = f"chart_{uuid.uuid4().hex[:8]}"
        spec = {
            "chart_id": chart_id,
            "title": str(args.get("title") or "Family Archive Chart"),
            "subtitle": str(args.get("subtitle") or ""),
            "chart_type": str(args.get("chart_type") or "bar"),
            "labels": list(args.get("labels") or []),
            "values": [float(v) for v in (args.get("values") or [])],
            "series_name": str(args.get("series_name") or "Count"),
            "x_label": str(args.get("x_label") or ""),
            "y_label": str(args.get("y_label") or ""),
            "extra_series": list(args.get("extra_series") or []),
        }
        figure = build_plotly_figure(spec)
        charts_by_id[chart_id] = spec
        charts_out.append({
            "chart_id": chart_id,
            "title": spec["title"],
            "figure": figure,
        })
        return {"status": "ok", "chart_id": chart_id, "title": spec["title"]}

    def _tool_create_presentation(
        self,
        args: dict[str, Any],
        include_living: bool,
        charts_by_id: dict[str, dict[str, Any]],
    ) -> tuple[dict[str, Any], dict[str, Any], bytes]:
        title = str(args.get("title") or "Michael's Lore")
        subtitle = str(args.get("subtitle") or "Family History Presentation")
        raw_slides = list(args.get("slides") or [])[:16]

        living_qs = "?include_living=true" if include_living else ""
        sanitized_slides: list[dict[str, Any]] = []
        for s in raw_slides:
            slide_copy = dict(s)
            mref = slide_copy.get("media_ref")
            if isinstance(mref, dict) and mref.get("tree_id") and mref.get("media_handle"):
                tid = str(mref["tree_id"])
                mh = str(mref["media_handle"])
                if self.media_privacy_checker(tid, mh, include_living):
                    slide_copy["media_ref"] = {
                        "tree_id": tid,
                        "media_handle": mh,
                        "caption": str(mref.get("caption") or ""),
                        "image_url": f"/api/media/{tid}/{mh}{living_qs}",
                    }
                else:
                    slide_copy.pop("media_ref", None)
            cid = slide_copy.get("chart_id")
            if cid and str(cid) in charts_by_id:
                slide_copy["chart_figure"] = build_plotly_figure(charts_by_id[str(cid)])
            sanitized_slides.append(slide_copy)

        def safe_fetcher(tid: str, mh: str) -> bytes | None:
            if not self.media_privacy_checker(tid, mh, include_living):
                return None
            return self.media_fetcher(tid, mh)

        pptx_bytes = build_pptx_bytes(
            title=title,
            subtitle=subtitle,
            slides=sanitized_slides,
            media_fetcher=safe_fetcher,
            charts_by_id=charts_by_id,
        )

        deck_id = uuid.uuid4().hex[:12]
        deck_payload = {
            "deck_id": deck_id,
            "title": title,
            "subtitle": subtitle,
            "slide_count": len(sanitized_slides),
            "download_url": f"/api/decks/{deck_id}.pptx",
            "slides": sanitized_slides,
        }
        tool_ack = {
            "status": "ok",
            "deck_id": deck_id,
            "slide_count": len(sanitized_slides),
            "download_url": deck_payload["download_url"],
        }
        return tool_ack, deck_payload, pptx_bytes

    def _tool_search_web(
        self,
        args: dict[str, Any],
        web_sources_out: list[dict[str, Any]],
        seen_urls: set[str],
        model_mode: str = "fast",
    ) -> dict[str, Any]:
        query = str(args.get("query") or "").strip()
        if not query:
            return {"error": "query is required."}
        if len(query) > 400:
            query = query[:400]

        try:
            search_resp, _ = self._generate_with_fallback(
                contents=[
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_text(
                                text=(
                                    "Use Google Search to answer this public historical research query concisely "
                                    "and accurately for a genealogy report. Cite dates and places where relevant:\n\n"
                                    f"{query}"
                                )
                            )
                        ],
                    )
                ],
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                    temperature=0.2,
                ),
                model_mode="fast" if model_mode != "deep" else "deep",
            )
        except Exception as exc:
            return {"error": f"Web search error: {exc.__class__.__name__}: {str(exc)[:240]}"}

        sources: list[dict[str, str]] = []
        candidate = search_resp.candidates[0] if search_resp.candidates else None
        grounding = getattr(candidate, "grounding_metadata", None) if candidate else None
        chunks = getattr(grounding, "grounding_chunks", None) or []
        for ch in chunks:
            web = getattr(ch, "web", None)
            if not web:
                continue
            uri = str(getattr(web, "uri", "") or "").strip()
            title = str(getattr(web, "title", "") or uri).strip()
            if uri and uri not in seen_urls:
                seen_urls.add(uri)
                item = {"query": query, "title": title, "url": uri}
                web_sources_out.append(item)
                sources.append({"title": title, "url": uri})

        return {
            "query": query,
            "summary": search_resp.text or "(No web search results returned)",
            "sources": sources[:8],
        }

    def run_turn(
        self,
        *,
        message: str,
        history: list[dict[str, str]],
        include_living: bool = False,
        model_mode: str = "fast",
        allow_web_search: bool = False,
    ) -> AgentTurnResult:
        sql_log: list[dict[str, Any]] = []
        web_sources_out: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        media_out: list[dict[str, Any]] = []
        seen_media: set[tuple[str, str]] = set()
        charts_out: list[dict[str, Any]] = []
        charts_by_id: dict[str, dict[str, Any]] = {}
        deck_payload: dict[str, Any] | None = None
        pptx_bytes: bytes | None = None

        contents: list[types.Content] = []
        for turn in history[-10:]:
            role = "model" if turn.get("role") == "assistant" else "user"
            text = str(turn.get("content") or "").strip()
            if text:
                contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=message)]))

        config = types.GenerateContentConfig(
            system_instruction=build_system_instruction(
                self.project_id, self.dataset_id, include_living, allow_web_search=allow_web_search
            ),
            tools=_build_tool_declarations(allow_web_search=allow_web_search),
            temperature=0.25,
            thinking_config=types.ThinkingConfig(thinking_level="LOW"),
        )

        model_used = ""
        final_text = ""

        for _ in range(MAX_TOOL_ROUNDS):
            resp, model_used = self._generate_with_fallback(contents=contents, config=config, model_mode=model_mode)
            candidate = resp.candidates[0] if resp.candidates else None
            if not candidate or not candidate.content:
                final_text = resp.text or "I could not generate a response for that request."
                break

            contents.append(candidate.content)
            fn_calls = [p.function_call for p in (candidate.content.parts or []) if p.function_call]
            if not fn_calls:
                final_text = resp.text or ""
                break

            tool_parts: list[types.Part] = []
            for fc in fn_calls:
                name = fc.name or ""
                args = dict(fc.args or {})
                if name == "run_bigquery_sql":
                    result = self._tool_run_bigquery_sql(args, include_living, sql_log)
                elif name == "find_person_media":
                    result = self._tool_find_person_media(args, include_living, media_out, seen_media)
                elif name == "inspect_media_image":
                    result = self._tool_inspect_media_image(args, include_living, media_out, seen_media, model_mode=model_mode)
                elif name == "render_chart":
                    result = self._tool_render_chart(args, charts_out, charts_by_id)
                elif name == "create_presentation":
                    result, deck_payload, pptx_bytes = self._tool_create_presentation(args, include_living, charts_by_id)
                elif name == "search_web":
                    if not allow_web_search:
                        result = {"error": "Web search is currently turned off."}
                    else:
                        result = self._tool_search_web(args, web_sources_out, seen_urls, model_mode=model_mode)
                else:
                    result = {"error": f"Unknown tool: {name}"}

                # Ensure JSON-serializable tool response (handles datetime/Decimal from BigQuery)
                clean_result = json.loads(json.dumps(result, default=str))
                tool_parts.append(types.Part.from_function_response(name=name, response=clean_result))

            contents.append(types.Content(role="user", parts=tool_parts))

        if not final_text:
            final_text = "I finished gathering data from the archive. Let me know if you'd like me to dig deeper!"

        return AgentTurnResult(
            answer_markdown=final_text,
            sql_queries=sql_log,
            web_sources=web_sources_out,
            media=media_out,
            charts=charts_out,
            deck=deck_payload,
            pptx_bytes=pptx_bytes,
            model_used=model_used,
        )
