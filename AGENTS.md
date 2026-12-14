# AGENTS.md — genealogy-setup

> Single source of truth for AI coding agents and contributors working in this repository.

## Project Overview
- **Status:** Checkpoint 1 Complete — Both Ancestry trees (`4,121` + `2,887` = `7,008` people) + `10,994` bundled media files archived in open formats (`.gpkg`, `.gramps`, `.ged`, `SHA256SUMS.txt`, `README-FOR-FAMILY.txt`) on `D:\Genealogy-Vault\vault-v1\` and Google Drive, verified with `0` checksum errors and a clean Gramps restore test.
- **Purpose:** Public-safe architecture, extraction runbooks, backup/verification scripts, self-hosted deployment templates, and AI/MCP setup guides for **Michael's Lore** — a multi-generational family genealogy preservation, sharing, and AI-queryable archive system.

## Locations & Ownership
- **Local Workspace:** `c:\Users\user\Antigravity\genealogy-setup`
- **GitHub Repository (Public):** `https://github.com/grantbuildswithai-creator/genealogy-setup` (account: `grantbuildswithai-creator`)
- **Google Drive Outputs Folder:** `G:\My Drive\Antigravity\genealogy-setup`
- **Repo vs. Google Drive Split:**
  - **GitHub repo:** Code, scripts, configuration, and AI workflow docs (`AGENTS.md`, `CLAUDE.md`, `DESIGN-PLAN.md`, `HANDOFF.md`).
  - **Google Drive folder:** Finished human-readable outputs (reports, summaries, drafts, exports for reading).

## Repository Map
- `AGENTS.md` — Single source of truth: project purpose, locations, rules, and dated decisions.
- `CLAUDE.md` — Lightweight pointer instructing Claude Code to read `AGENTS.md` first.
- `DESIGN-PLAN.md` — Project blueprint (goal, scope, steps, tools/costs, risks, pass/fail test criteria). Must be approved before building.
- `HANDOFF.md` — Current session state and exact next steps for seamless pickup across sessions or tools.
- `specs/` — One spec file per side project (goal, steps, costs, risks, pass/fail test), linked from `DESIGN-PLAN.md` § 10. Public-safe: no names or personal details.
- `apps/lore-explorer/` — **"Ask Michael's Lore"** private family multimodal web app (FastAPI + Vertex AI Gemini + BigQuery + private GCS media proxy + Plotly.js + `.pptx` slide builder + Docker container for Cloud Run). 100% generic/public-safe.
- `scripts/vault_verify.py` — Generates and verifies `SHA-256` checksum manifests for Forever Vault directories (zero third-party dependencies).
- `scripts/load_gramps.py`, `scripts/deploy_views.py`, `scripts/enrich_places.py`, `scripts/upload_media_gcs.py`, `scripts/deploy_cloud_run.ps1` — BigQuery ingestion (including `media_refs`), analytical views (including `v_person_media`), Gemini place normalization, private direct-ancestor GCS media upload, and repeatable Cloud Run deployment.
- `.gitignore` — Prevents secrets, private genealogy files, OS metadata, and temporary build artifacts from being committed.

## How to Run
- **Generate `SHA-256` checksum manifest** (writes `SHA256SUMS.txt` inside the target folder):
  ```powershell
  python scripts/vault_verify.py generate "D:\Genealogy-Vault\staging"
  ```
- **Verify a local directory (strict exact filenames):**
  ```powershell
  python scripts/vault_verify.py verify "D:\Genealogy-Vault\staging"
  ```
- **Cross-verify a cloud-synced copy against a ground-truth manifest** (allows cloud-trimmed leading spaces or UTF-8 BOM on filenames while still requiring exact `SHA-256` content match):
  ```powershell
  python scripts/vault_verify.py verify "G:\My Drive\Antigravity\genealogy-setup\staging" --manifest "D:\Genealogy-Vault\staging\SHA256SUMS.txt" --allow-cloud-trimmed
  ```

## Project Rules
- **Public Repo Privacy Rule:** This repository is **public**. Never commit living relatives' personal data (names, birthdates, addresses, IDs, certificates, or raw GEDCOM exports) or any secrets/API keys. Store any local private working files inside `local-private/` (which is gitignored) or outside this repository.
- **Plan Before Building:** Update `DESIGN-PLAN.md` with the goal, steps, tools/costs, risks, and pass/fail test criteria, and get user approval before writing build code.
- **Record Dated Decisions:** Log important decisions with the date in `AGENTS.md` or `DESIGN-PLAN.md`, not only in chat.
- **Session Handoff:** Update `HANDOFF.md` at the end of a work session with what was completed, current state, and exact next steps.
- **Limit Questions:** Ask at most **2 questions at a time** so discussions stay focused and easy to answer (especially on mobile).

## Decisions Log
- **2026-12-07:** Created `genealogy-setup` as a **public** GitHub repository under `grantbuildswithai-creator` with a matching Google Drive folder at `G:\My Drive\Antigravity\genealogy-setup`. Chose to scaffold the starter structure first before defining the project goal and technical blueprint.
- **2026-12-07:** Drafted `DESIGN-PLAN.md` v1 using a 3-layer architecture (open-format Forever Vault on NAS + Google Cloud Storage + co-owner copy; self-hosted Gramps Web + photo gallery for family access; Gramps Web AI Assistant / `gramps-web-mcp` for AI queries). Selected RootsMagic TreeShare over raw Ancestry GEDCOM export because Ancestry GEDCOM omits attached media. Budget cap set at \$100/month with a target ongoing cost of ~\$5–\$30/month.
- **2026-12-07:** Named the family hub and public project brand **Michael's Lore** (approved for use in this public repository). Confirmed keeping **Gramps Web** strictly as the hidden under-the-hood open-source engine, white-labeled as **Michael's Lore** in Phase 2 (custom App title, theme colors, home page note/image, and optional custom domain).
- **2026-12-07:** Added project communication rule to ask at most 2 questions at a time. Refined `DESIGN-PLAN.md` to v1.1 with baseline scale/hardware specs (2 Ancestry trees, thousands of labeled iCloud photos -> prioritize `osxphotos` + `exiftool` to preserve labels, planned UGREEN ≥ 12 TB NAS, DigitalOcean 4 GB/30 GB VM) and approved pushing sanitized planning docs to GitHub.
- **2026-12-07:** Completed `/grill-me` blueprint review and drafted `DESIGN-PLAN.md` v2.0: split into Version 1 / Checkpoint 1 (extract both Ancestry trees separately -> Local PC + Google Drive), Checkpoint 1.5 (early-April Mom's Mac `osxphotos` export onto portable SSD), and Version 2 (Google Cloud Compute Engine + GCS + Google Gemini AI + UGREEN ≥ 12 TB NAS local mirror, supporting both the family hub and custom interactive experiences for 1–2 editors and mostly readers).
- **2026-12-07:** Verified first local `.ged` export scale (4,121 people, 1,401 families, 816 sources, 3,550 media objects, 1,024 blank `FILE` tags) and updated Checkpoint 1 to try free **RootsMagic Essentials (\$0)** first for initial one-time Ancestry tree + media download into two separate local `.rmtree` files (paid ~\$39.95 full license only as fallback).
- **2026-12-07:** Verified both Ancestry `.ged` exports anonymously (combined 7,008 people, 2,382 families, 1,521 sources, 6,732 media objects, 2,263/2,263 empty `FILE` tags), selected `D:\Genealogy-Vault\staging\` for local `.rmtree` and media staging, and approved pushing `DESIGN-PLAN.md` v2.0 and starting Checkpoint 1 with free RootsMagic 11 (Essentials mode).
- **2026-12-07:** Completed Checkpoint 1 at \$0 software cost: extracted both Ancestry trees via free RootsMagic 11 Essentials, built and verified `scripts/vault_verify.py`, normalized both trees in Gramps Desktop `v6.0.8` into `D:\Genealogy-Vault\vault-v1\` (`tree-1.gpkg` + `tree-2.gpkg` bundling `10,994` media files, `.gramps`, `.ged`, `README-FOR-FAMILY.txt`, `SHA256SUMS.txt`), mirrored to `G:\My Drive\Antigravity\genealogy-setup\vault-v1\` with strict `0`-error parity, and passed a clean restore test directly from Google Drive.
- **2026-12-07:** Paused at Checkpoint 1 and logged **Checkpoint 1.5B (Evernote Notes & Audio Recordings; access pending)** to preserve family audio recordings/notes once Evernote login access is arranged with Mom.
- **2026-12-13:** Built and verified the **Genealogy Intelligence** analytics/AI pipeline (`.gramps` -> BigQuery + Vertex AI `gemini-4-hydrogen`) directly inside `genealogy-setup` (public-safe generic scripts only; `.env`, `data/`, `.venv/`, and all private data strictly gitignored), backed by GCP project `genealogy-517609`. Loaded both `tree-1` (`4,121` people) and `tree-2` (`2,887` people) across 12 base tables, normalized all `5,998` unique places into `place_normalizations`, and deployed 5 analytical SQL views.
- **2026-12-13:** Started a **one-off family history presentation**. Its spec lives in its own file, [`specs/family-presentation.md`](specs/family-presentation.md) (draft v0.1, awaiting approval), and `DESIGN-PLAN.md` § 10 links to it. From now on, side-project specs stay in `specs/` rather than inside `DESIGN-PLAN.md`.
- **2026-12-14:** Built, tested locally in Docker, and deployed **"Ask Michael's Lore"** (`apps/lore-explorer/`, [`specs/lore-explorer.md`](specs/lore-explorer.md)) live to Cloud Run (`us-central1`, `max-instances=2`, least-privilege `lore-explorer-sa`, \$15/mo billing alert) backed by BigQuery (`media_refs`, `v_person_media`, `media_cloud_assets`), 431 EXIF-corrected direct-ancestor web JPEGs in private GCS (`403` direct access verified), Vertex AI Gemini chat & Vision with a Fast (`gemini-4-hydrogen`) / Deep Research (`gemini-4-neon`) switcher, Plotly.js charts, and in-app slideshow + `.pptx` export.
