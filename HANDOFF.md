# HANDOFF.md — genealogy-setup

**Last Updated:** 2026-12-13  
**Active Conversation:** Workspace `c:\Users\grant\code\genealogy-setup` | Conversation ID: `cf1c3250-df6e-4e81-a5b7-c4c7bc72c35f`

## What's Done
- **Checkpoint 1 Complete (\$0 software cost) & Pushed (`8119c4a`):** Both Ancestry.com family trees and attached media are extracted, normalized into open formats, checksum-verified across Local `D:\` and Google Drive `G:\`, and restore-tested cleanly in Gramps Desktop (`v6.0.8`).
- **Open-Format Vault (`D:\Genealogy-Vault\vault-v1\` and `G:\My Drive\Antigravity\genealogy-setup\vault-v1\`):**
  - `tree-1/`: `.gpkg` (`5,145.61 MB`, `data.gramps` + `6,113` bundled media files), `.gramps` (`5.21 MB`), RootsMagic `.ged` (`20.28 MB`).
  - `tree-2/`: `.gpkg` (`3,875.33 MB`, `data.gramps` + `4,881` bundled media files), `.gramps` (`3.77 MB`), RootsMagic `.ged` (`14.36 MB`).
  - Root: `README-FOR-FAMILY.txt` (`2,524` bytes) and `SHA256SUMS.txt` (`608` bytes).
  - **Total verified Vault:** `7` hashed files (`9,064.56 MB` / `8.85 GiB`), `10,994` bundled media files inside `.gpkg`, `0` checksum errors on both `D:\` and `G:\`.
- **Clean-Slate Restore Test Passed (directly from Google Drive `G:` `.gpkg` files):**
  - Restored `tree-1`: **4,121** people, **1,461** families, **824** sources, **40,731** citations, **6,116** media records, **6,113** extracted media files (`5,219.24 MB`, `0` zero-byte files).
  - Restored `tree-2`: **2,887** people, **1,004** families, **708** sources, **28,279** citations, **4,883** media records, **4,881** extracted media files (`3,944.31 MB`, `0` zero-byte files).
- **Raw RootsMagic Staging Preserved (`D:\Genealogy-Vault\staging\` and `G:\...\staging\`):** `11,000 / 11,000` files verified (`9.01 GiB`, `SHA256SUMS.txt`); `D:` kept untouched for RootsMagic `.rmtree` links.
- Added **Checkpoint 1.5B — Evernote Notes & Audio Recordings Extraction (Access Pending)** to `DESIGN-PLAN.md`, `AGENTS.md`, and `HANDOFF.md` (`b362292`).
- **2026-12-13 (Genealogy Intelligence Loaded & Live):** Provisioned private GCS bucket (`gs://genealogy-517609-data`, uniform access + versioning) and BigQuery dataset (`genealogy-517609.genealogy`, `asia-southeast1`), uploaded both `.gramps` exports, parsed and loaded all 12 multi-tree base tables for both `tree-1` (`4,121` people, `23,638` events, `3,738` places, `40,731` citations) and `tree-2` (`2,887` people, `16,295` events, `2,878` places, `28,279` citations) with 100% row parity, normalized all `5,998` unique place strings via Vertex AI `gemini-4-hydrogen` into `place_normalizations`, and deployed 5 analytical SQL views (`v_places_enriched`, `v_people_enriched`, `v_common_names`, `v_birthplaces_summary`, `v_migration_timeline`). All code is public-safe; `.env`, `data/`, and `.venv/` remain strictly gitignored.
- **2026-12-13 (Direct line combined across both trees):** `scripts/deploy_views.py` now takes one root per tree (`ROOT_PERSONS` in `.env`) and deploys `v_direct_ancestors_merged`, which matches the same person across trees by pedigree position. Result: 639 direct-line positions over 14 generations; generations 1–5 complete. (Replaces the old "wire up `v_direct_ancestors`" next step.)
- **2026-12-13 (Family presentation built, Claude):** 16-slide web slideshow for the next generation, built per [`specs/family-presentation.md`](specs/family-presentation.md) and published as a **private** Claude Slides artifact (only the owner can open it until he shares it). Fact spot-check 10/10, privacy scan clean, smallest text 28 px. The deck link, fact sheet, photo copies and source files are in `local-private/presentation/` (gitignored); see its `README.md`.
- **2026-12-13 (Standalone deck made public, builder's decision):** one self-contained HTML copy of Claude's deck, `family-presentation/michaels-lore.html`, is committed with the spec and merged into `main` (PR #1, merge commit `97a7582`). Rebuild with `local-private/presentation/scripts/build_standalone.py` after any deck change.
- **2026-12-13 (Antigravity interactive family presentation built & committed, builder's decision):** Built a 14-slide, offline self-contained documentary presentation (`presentation/index.html`, `321 KB`) for the builder's two teenagers (17 & 15) featuring 16 EXIF-corrected vintage ancestor portraits from staging media, an interactive 5-wave SVG world migration map, live 638-ancestor BigQuery Data Lab, sourced historical spotlights (1524 Hooker, 1620 Mayflower, 1775 Lexington, Napoleon's 1812 Russian Campaign, 1849/1853 Gold Rush via Nicaragua, 1675–1830s Ireland, 1944 WWII Leyte Gulf), presenter notes, and a 6-question trivia quiz. Committed to `main` (alongside `requirements.txt`, hardened `.gitignore`, and all `scripts/*.py` BigQuery/Gemini pipeline scripts) per the builder's explicit instruction so it can be run directly on the desktop; copies also saved to `local-private/kids-presentation/index.html` and `H:\My Drive\Antigravity\genealogy-setup\kids-presentation\index.html`.

## Current State
- Intentionally **paused at Checkpoint 1**; repo cloned and active on laptop (`c:\Users\grant\code\genealogy-setup`).
- **Evernote (access pending):** Coordinating with Mom to gain login access to preserve notes and likely family **audio recordings / oral histories**.
- Paid Ancestry.com subscription stays active until Version 2 is built and verified.
- **Drive letters on this laptop (found 2026-12-13):** there is no `D:` drive here, and Google Drive is mounted as `H:` (not `G:`). The vault and staging copies are at `H:\My Drive\Antigravity\genealogy-setup\vault-v1\` and `...\staging\`. Media paths inside the `.gramps` files still say `D:/Genealogy-Vault/staging/...`; map them to `H:/My Drive/Antigravity/genealogy-setup/staging/...` (each tree's media is in a `*_media` subfolder of `staging/tree-1/` and `staging/tree-2/`).
- **Two standalone presentations ready on `main` (pull on desktop to run either offline in Chrome):**
  - Antigravity documentary deck: `presentation/index.html` (also synced via Google Drive `...\kids-presentation\index.html`).
  - Claude slideshow deck: `family-presentation/michaels-lore.html`.
- Checkpoint 1.5 (early-April Mom's Mac `osxphotos` export) and Version 2 (Google Cloud + Gemini + UGREEN NAS) remain intentionally paused for deliberate review when ready.

## Exact Next Steps
1. **Desktop Playback & Review:** On the desktop PC, run `git pull` to fetch both standalone decks (`presentation/index.html` and `family-presentation/michaels-lore.html`) plus the BigQuery/Gemini pipeline scripts (`scripts/*.py`, `requirements.txt`).
2. **Interrogate & Expand BigQuery (`genealogy-517609.genealogy`):** Ask questions across all `638` merged direct ancestors (`v_direct_ancestors_merged`), optionally add `media_refs` for photo-to-person SQL queries, or add maternal-in-law (Jakarta, Indonesia) family records to `tree-1.gramps` and reload.
3. **Evernote Extraction (Checkpoint 1.5B, once login access is ready):** Export all Evernote notebooks to `.enex` and extract unmodified audio files (`.m4a`/`.mp3`/`.wav`, etc.) into `D:\Genealogy-Vault\` and Google Drive with `SHA256SUMS.txt` verification (plus optional Gemini transcription in Version 2).
4. **Before early April:** Prepare the **April Mac Extraction Runbook** (`osxphotos` + `exiftool` onto a 1–2 TB portable SSD), and revisit Version 2 steps before building.
