# Spec — "Ask Michael's Lore" Multimodal Cloud Run App

> **Status:** v1.0 (2026-12-14). **Live on Google Cloud Run (`us-central1`)** — all automated local tests (28/28), local Docker E2E checks (9/9), and live HTTPS smoke checks (10/10 + `403` GCS privacy + \$15/mo billing alert) passed. Live URL and passcode stay strictly private (never committed to this public repo).
> **Linked from:** [`DESIGN-PLAN.md`](../DESIGN-PLAN.md) (§ 10 Related Specs)

---

## 1. Goal

Build and host **"Ask Michael's Lore"**, a private, family-facing multimodal web application on **Google Cloud Run** (`us-central1`, US Always Free compute tier) that lets non-technical family members explore the live BigQuery genealogy dataset and private Google Cloud Storage (GCS) historical media using plain English.

Every response from the **Vertex AI Gemini** assistant is grounded strictly in BigQuery queries and private GCS archival images—never hallucinated—and can combine:
- Grounded narrative answers with collapsible SQL and source-citation transparency.
- Real ancestor portraits and scanned documents streamed privately through the authenticated backend.
- **Gemini Vision** image inspection (reading old handwriting, transcribing census/newspaper scans, describing vintage portraits).
- Interactive **Plotly.js** charts and geographic maps generated from live query results (with PNG download).
- On-demand **presentations**: an instant in-app interactive slideshow preview plus a 1-click downloadable **`.pptx`** file with embedded real ancestor photos and charts, ready to open in Google Slides.

---

## 2. Audience & User Experience

- **Audience:** Immediate and extended family members (non-technical readers on desktop and mobile browsers).
- **Access Control:** Shared family passcode verified in constant time against Google Secret Manager, issuing a signed `HttpOnly` + `Secure` + `SameSite=Lax` session cookie (`itsdangerous`), protected by per-IP brute-force rate limiting (5 failed attempts / 15 minutes) and per-session chat rate limiting (30 messages / hour).
- **Living-Person Privacy Default:** Server-side default enforces `is_living = FALSE AND is_private = FALSE` on all BigQuery queries and media streaming. Authenticated family members can deliberately flip an **"Include living relatives"** toggle inside their session when needed.
- **AI Research Mode Switcher:** Top-bar toggle with strict server-side allow-list: **Fast (default)** (`gemini-4-hydrogen`) for snappy everyday family Q&A and photo browsing, or **Deep Research** (`gemini-4-neon`) for complex lineage questions, handwriting OCR, and slide decks.
- **Visual Theme:** Warm editorial design matching the *Michael's Lore* brand (parchment background, ink-navy typography, Fraunces + Nunito Google Fonts with system fallbacks), zero frontend build step, mobile-responsive layout, and starter exploration chips.

---

## 3. Architecture & Data Flow

1. **Data & Media Pipeline (`scripts/`):**
   - `scripts/load_gramps.py` parses `<objref>` links into a **`media_refs`** BigQuery table (`tree_id`, `media_handle`, `owner_type`, `owner_handle`, `seq`) alongside existing tables without touching `place_normalizations`.
   - `scripts/deploy_views.py` deploys **`v_person_media`**, joining `media_refs`, `media`, `people`, `events`, and `v_direct_ancestors_distinct` (capturing both direct person `<objref>` links and event `<objref>` links owned by a person).
   - `scripts/upload_media_gcs.py` (idempotent, `--dry-run` default, `--scope direct-ancestors` default / `--scope all` optional) EXIF-transposes and resizes local archival images to max `1600px` web JPEGs, uploads them privately to `gs://<GCS_BUCKET>/media/web/<tree_id>/<media_handle>.jpg`, and records a **`media_cloud_assets`** manifest table in BigQuery.
2. **Web Application (`apps/lore-explorer/`):**
   - **FastAPI** backend (`main.py`, `bq_client.py`, `agent.py`, `pptx_builder.py`) running in a slim non-root `python:3.12-slim` container on port `8080`.
   - **5 Safe Server-Side Gemini Tools:**
     1. `run_bigquery_sql` — Single read-only `SELECT`/`WITH` statements only; blocks DDL/DML/multi-statement queries; enforces `maximum_bytes_billed=250_000_000` (covers BigQuery's 10 MiB/table minimum across multi-view joins), `LIMIT <= 200`, and living-person privacy guardrails.
     2. `find_person_media` — Queries `v_person_media` joined with `media_cloud_assets` to surface verified GCS-backed portraits and documents.
     3. `inspect_media_image` — Fetches image bytes privately from GCS and invokes Vertex AI Gemini Vision.
     4. `render_chart` — Validates and emits safe Plotly.js chart/map specifications (bar, horizontal bar, line, scatter, timeline, pie, treemap, choropleth).
     5. `create_presentation` — Produces both an in-app slideshow deck and a downloadable `16:9` `.pptx` file (`python-pptx` + `matplotlib` + Pillow) with real embedded photos and charts.
3. **Least-Privilege Cloud Run IAM (`scripts/deploy_cloud_run.ps1`):**
   - Dedicated service account `lore-explorer-sa` with only: `roles/bigquery.dataViewer`, `roles/bigquery.jobUser`, `roles/storage.objectViewer` (scoped to the archive bucket), `roles/aiplatform.user`, and `roles/secretmanager.secretAccessor` (scoped to `lore-family-passcode` and `lore-session-secret`).
   - GCS bucket stays 100% private (`public_access_prevention = enforced`); no public object URLs or signed URLs are exposed.

---

## 4. Public-Repo Privacy Rules

Because `genealogy-setup` is a **public** GitHub repository:
- **Zero** family names, dates, personal stories, passcodes, `.env` values, GCP project IDs, bucket names, or image files may be committed in `specs/lore-explorer.md`, `apps/lore-explorer/`, or `scripts/`.
- All configuration is injected via environment variables (`.env` locally, Cloud Run env vars + Google Secret Manager in production).

---

## 5. Estimated Costs & Guardrails

**Budget Cap:** Well within the project's \$100/month cap.
- **Cloud Run (`us-central1`):** **\$0/month** under Always Free tier, hard-capped with `--min-instances=0 --max-instances=2 --memory=1Gi --cpu=1`.
- **Cloud Storage (direct-ancestor web JPEGs, ~100–400 MB):** **< \$0.02/month** plus pennies for family-scale egress.
- **BigQuery:** **\$0/month** (well within 1 TB/month free tier; `maximum_bytes_billed=250_000_000` per query).
- **Secret Manager (2 secrets):** **\$0/month** (Always Free covers 6 active secret versions).
- **Vertex AI Gemini (chat + vision):** **~\$1–\$5/month** pay-as-you-go at family usage.
- **Cost Guardrail:** Set a GCP billing budget alert (e.g., \$15/month) before sharing the live URL with family.

---

## 6. Risks & Mitigations

1. **Hallucinated genealogy facts:** System prompt forbids inventing names, dates, or sources; every factual claim must come from `run_bigquery_sql`, with SQL and citations visible in a collapsible disclosure panel.
2. **Unauthorized access or brute-force login:** Passcode verified in constant time via Secret Manager; per-IP rate limiting (5 failures / 15 min) and signed `HttpOnly`/`Secure` cookies.
3. **Accidental exposure of living relatives:** Server-side enforcement excludes `is_living = TRUE` and `is_private = TRUE` by default across SQL and media endpoints unless the user explicitly enables the session toggle.
4. **Public exposure of private photos:** GCS enforces `public_access_prevention`; Cloud Run streams images privately only after verifying the session cookie and privacy flags.
5. **Runaway cloud bills:** Cloud Run capped at `--max-instances=2`, BigQuery capped at `250 MB/query`, per-session chat capped at 30 messages/hour, and GCP billing alert configured.
6. **Public repo data leaks:** Automated pre-commit privacy scan verifies zero secrets, `.env` values, project IDs, or personal details appear in tracked/staged files.

---

## 7. Definition of Done & Pass/Fail Test Criteria (Written Before Testing)

### Automated Local Tests (`pytest apps/lore-explorer/tests/`)
- [x] **SQL Safety:** Allows valid read-only `SELECT`/`WITH` queries; strictly blocks `DROP`, `DELETE`, `UPDATE`, `INSERT`, `CREATE`, `MERGE`, `ALTER`, `TRUNCATE`, `EXEC`, and semicolon-chained statements. *(PASS 2026-12-14)*
- [x] **Auth & Privacy Guardrails:** *(PASS 2026-12-14)*
  - Unauthenticated requests to `/api/chat`, `/api/media/...`, and `/api/decks/...` return `401`.
  - Wrong passcode fails cleanly and returns `429` after 5 rapid attempts.
  - Valid passcode sets `HttpOnly` cookie and grants access.
  - Living-person filter blocks `is_living = TRUE` records when `include_living=False`.
- [x] **PPTX Generation:** `pptx_builder.py` produces a valid `.pptx` archive with expected slide count, embedded image, and embedded chart PNG that reloads cleanly via `python-pptx`. *(PASS 2026-12-14)*
- [x] **Public-Repo Privacy Scan:** Zero secrets, `.env` values, project IDs, or personal details in tracked/staged app and spec files. *(PASS 2026-12-14)*

### Local End-to-End Docker Verification (Before Live Cloud Deploy)
- [x] Container builds cleanly (`docker build -t lore-explorer apps/lore-explorer`) and runs on `http://localhost:8080`. *(PASS 2026-12-14)*
- [x] Passcode login works; wrong passcode is rejected. *(PASS 2026-12-14)*
- [x] Plain-English Q&A returns real BigQuery counts + citations. *(PASS 2026-12-14)*
- [x] Photo query renders EXIF-corrected direct-ancestor portraits. *(PASS 2026-12-14)*
- [x] Clicking *"Ask Gemini to read/describe this image"* returns a live Gemini Vision transcription/description. *(PASS 2026-12-14)*
- [x] Chart request renders an interactive Plotly chart/map in chat. *(PASS 2026-12-14)*
- [x] Slide request renders an in-app slideshow preview AND downloads a valid `.pptx`. *(PASS 2026-12-14)*

### Live Cloud Run Verification (After Explicit Builder Approval)
- [x] Deployed to Cloud Run (`us-central1`) with `max-instances=2` and least-privilege `lore-explorer-sa`; `/` and `/api/session` return `200`, unauthenticated `/api/chat` and `/api/media` return `401`, and login sets `HttpOnly + Secure` cookie. *(PASS 2026-12-14; note: Google Frontend reserves `/healthz` at the edge, so `/` and `/api/session` serve as public health probes on `*.run.app`.)*
- [x] Direct unauthenticated GCS object URL returns `403`. *(PASS 2026-12-14)*
- [x] Live HTTPS smoke tests pass (Q&A + private photo proxy + Gemini Vision + Plotly chart + `.pptx` download + Deep Research `gemini-4-neon` switcher). *(PASS 2026-12-14; builder confirmed live app loads on laptop & phone; extended family beta testing in progress.)*
- [x] GCP billing budget alert (\$15/month, 50%/80%/100%) is active. *(PASS 2026-12-14)*

### Explicit FAIL Conditions
- Any SQL mutation passes validation or executes against BigQuery.
- Any unauthenticated request retrieves chat responses, photos, or `.pptx` decks.
- Any living relative's record is returned while `include_living=False`.
- Any secret, family name, raw export, or private image is committed to the public GitHub repository.
