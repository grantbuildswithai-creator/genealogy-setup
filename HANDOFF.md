# HANDOFF.md — genealogy-setup

**Last Updated:** 2026-12-14 | Antigravity (desktop)  
**Active Conversation:** `76dc490e-b64d-4532-8b49-d70fe2797b81`

## Current State
- **Checkpoint 1 Complete & "Ask Michael's Lore" Live on Cloud Run:** Both Ancestry trees (`7,008` people, `10,994` media files) are preserved in open formats on local `D:\` and Google Drive (`0` checksum errors, restore-tested). The private family multimodal web app (`apps/lore-explorer/`, [`specs/lore-explorer.md`](specs/lore-explorer.md)) is deployed live to Google Cloud Run (`us-central1`, `max-instances=2`, least-privilege `lore-explorer-sa`, Secret Manager passcode + session key, \$15/mo GCP billing alert active) backed by BigQuery (`media_refs`, `v_person_media`, `media_cloud_assets`) and `431` EXIF-corrected direct-ancestor web JPEGs (`74.5 MB`) in private GCS (`403` direct access verified). Live URL is stored privately in gitignored `local-private/lore-explorer-url.txt`.
- **Tested vs. Untested (2026-12-14):**
  - **Tested:** 28/28 automated `pytest` checks (SQL mutation blocking, living-person privacy filter, auth/rate limiting, `HttpOnly`/`Secure` cookies, `.pptx` image+chart embedding, public-repo leak scan); 9/9 local Docker E2E checks; 10/10 live HTTPS Cloud Run smoke checks across **Fast** (`gemini-4-hydrogen`) and **Deep Research** (`gemini-4-neon`) modes; direct GCS `403` privacy check; `max-instances=2` and \$15/mo billing alert verified; builder confirmed live app loads cleanly on both laptop and phone.
  - **Untested / In Progress:** Extended family beta testing (UX, query quality, handwriting Vision accuracy, and importing a downloaded `.pptx` into Google Slides).
- **Evernote (Checkpoint 1.5B, access pending):** Waiting on Evernote login access to export notebooks (`.enex`) and raw family audio recordings.
- **Paid Ancestry.com subscription:** Kept active until Version 2 is built and verified.
- **Standalone presentations on `main`:** `presentation/index.html` (Antigravity documentary deck) and `family-presentation/michaels-lore.html` (Claude slideshow deck).
- **Drive letters:** Desktop has local `D:\Genealogy-Vault\` + Google Drive `G:\`; laptop has Google Drive `H:\` (no `D:`).
- **Git status:** Today's app, scripts, docs, and handoff updates are committed and pushed to `origin/main`.

## Session Log
- **2026-12-14 (Antigravity, desktop):** Set up desktop GCP tooling (`gcloud` `595.0.0`, ADC, `.venv`, gitignored `.env` with `ROOT_PERSONS`); added `media_refs` to `scripts/load_gramps.py` and `v_person_media` to `scripts/deploy_views.py`; built & ran `scripts/upload_media_gcs.py` (`431/431` direct-ancestor EXIF-corrected web JPEGs, `74.5 MB`, `0` errors); built `apps/lore-explorer/` with Fast (`gemini-4-hydrogen`) / Deep Research (`gemini-4-neon`) allow-listed switcher, deceased-only default filter, private GCS media proxy, Gemini Vision, Plotly charts, and in-app slideshow + `.pptx` export; deployed live to Cloud Run (`us-central1`, `max-instances=2`, \$15/mo billing alert); verified 28/28 `pytest`, 9/9 Docker E2E, 10/10 live HTTPS checks, and confirmed loading on laptop & phone (`6001ca0` + handoff wrap-up).
- **2026-12-13 (Antigravity, laptop):** Built & committed 14-slide offline interactive documentary presentation (`presentation/index.html`) alongside `requirements.txt`, hardened `.gitignore`, and BigQuery/Gemini pipeline scripts (`scripts/*.py`).
- **2026-12-13 (Claude, laptop):** Built 16-slide family presentation (`specs/family-presentation.md`), published privately as a Claude Slides artifact (10/10 fact check, 0 privacy hits), and committed standalone `family-presentation/michaels-lore.html` (PR #1, `97a7582`).
- **2026-12-13 (Genealogy Intelligence):** Provisioned private GCS bucket and BigQuery dataset (`asia-southeast1`), loaded both trees (`4,121` + `2,887` people) across 12 base tables, normalized all `5,998` unique places via Vertex AI into `place_normalizations`, and deployed analytical views including `v_direct_ancestors_merged` (`639` merged direct-line positions over 14 generations).
- **2026-12-07 (Checkpoint 1 Complete, `8119c4a` & `b362292`):** Extracted both Ancestry trees via free RootsMagic 11 Essentials (\$0), normalized in Gramps `v6.0.8` into `D:\Genealogy-Vault\vault-v1\` + Google Drive (`7` hashed files, `9,064.56 MB`, `10,994` bundled media, `0` checksum errors), passed clean-slate Gramps restore test from Google Drive, and logged Checkpoint 1.5B (Evernote audio/notes).

## Next Steps
1. **Family Beta Testing & Feedback ("Ask Michael's Lore"):** Test the live Cloud Run app on laptop and phone and share with immediate family testers (link stored in gitignored `local-private/lore-explorer-url.txt`) to gather feedback on answers, photo browsing, Vision transcriptions, Fast vs. Deep Research modes, and Google Slides `.pptx` import.
2. **Iterate on Beta Feedback (and Optional Media Expansion):** Address any UI/prompt refinements surfaced by family testing, and optionally expand private GCS photos beyond direct ancestors via `python scripts/upload_media_gcs.py --scope all --apply` (dry-run first without `--apply`).
3. **Evernote Extraction (Checkpoint 1.5B, once access is ready):** Export all Evernote notebooks (`.enex`) and unmodified audio files (`.m4a`/`.mp3`/`.wav`) into `D:\Genealogy-Vault\` and Google Drive with `SHA256SUMS.txt` verification.
4. **Before Early April (Checkpoint 1.5 & V2):** Prepare the **April Mac Extraction Runbook** (`osxphotos` + `exiftool` onto a 1–2 TB portable SSD) and revisit Version 2 steps (Gramps Web VM + UGREEN NAS) before building.
