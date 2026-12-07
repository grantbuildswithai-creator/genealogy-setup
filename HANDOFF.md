# HANDOFF.md — genealogy-setup

**Last Updated:** 2026-12-07  
**Active Conversation:** Workspace `c:\Users\user\Antigravity\genealogy-setup` | Conversation ID: `efec42e7-6f9c-42bb-b2d8-6cf01c6451e0`

## What's Done
- **Checkpoint 1 Complete (\$0 software cost):** Both Ancestry.com family trees and attached media are extracted, normalized into open formats, checksum-verified across Local `D:\` and Google Drive `G:\`, and restore-tested cleanly in Gramps Desktop (`v6.0.8`).
- **Open-Format Vault (`D:\Genealogy-Vault\vault-v1\` and `G:\My Drive\Antigravity\genealogy-setup\vault-v1\`):**
  - `tree-1/`: `.gpkg` (`5,145.61 MB`, `data.gramps` + `6,113` bundled media files), `.gramps` (`5.21 MB`), RootsMagic `.ged` (`20.28 MB`).
  - `tree-2/`: `.gpkg` (`3,875.33 MB`, `data.gramps` + `4,881` bundled media files), `.gramps` (`3.77 MB`), RootsMagic `.ged` (`14.36 MB`).
  - Root: `README-FOR-FAMILY.txt` (`2,524` bytes) and `SHA256SUMS.txt` (`608` bytes).
  - **Total verified Vault:** `7` hashed files (`9,064.56 MB` / `8.85 GiB`), `10,994` bundled media files inside `.gpkg`, `0` checksum errors on both `D:\` and `G:\`.
- **Clean-Slate Restore Test Passed (directly from Google Drive `G:` `.gpkg` files):**
  - Restored `tree-1`: **4,121** people, **1,461** families, **824** sources, **40,731** citations, **6,116** media records, **6,113** extracted media files (`5,219.24 MB`, `0` zero-byte files).
  - Restored `tree-2`: **2,887** people, **1,004** families, **708** sources, **28,279** citations, **4,883** media records, **4,881** extracted media files (`3,944.31 MB`, `0` zero-byte files).
  - Temporary restore databases and extracted test media folders cleaned up after verification.
- **Raw RootsMagic Staging Preserved (`D:\Genealogy-Vault\staging\` and `G:\...\staging\`):** `11,000 / 11,000` files verified (`9.01 GiB`, `SHA256SUMS.txt`); `D:` kept untouched for RootsMagic `.rmtree` links.
- Updated `DESIGN-PLAN.md` (Checkpoint 1 PASS criteria checked off), `AGENTS.md`, and `HANDOFF.md` locally.

## Current State
- `DESIGN-PLAN.md`, `AGENTS.md`, and `HANDOFF.md` have uncommitted local edits summarizing Checkpoint 1 completion (last pushed commit: `93c6c1e`).
- Google Drive for Desktop (`DriveFS`) had `5` `local-only` items left uploading right after the `vault-v1` mirror copy; keep PC online briefly so Google Drive tray icon shows "Everything is up to date".
- Paid Ancestry.com subscription stays active until Version 2 is built and verified.
- Checkpoint 1.5 (early-April Mom's Mac `osxphotos` export) and Version 2 (Google Cloud + Gemini + UGREEN NAS) remain intentionally paused for slow, deliberate review when ready.

## Exact Next Steps
1. Get user approval to commit and push Checkpoint 1 completion updates (`DESIGN-PLAN.md`, `AGENTS.md`, `HANDOFF.md`) to `grantbuildswithai-creator/genealogy-setup`.
2. *(Optional)* Manually grab the 4 minor missing `.html`/`.htm` Ancestry text stories noted earlier in chat, and confirm Google Drive desktop tray shows "Everything is up to date".
3. When ready to continue later: prepare the **April Mac Extraction Runbook** (`osxphotos` + `exiftool` onto a 1–2 TB portable SSD) before visiting Mom, or revisit and refine Version 2 steps before building.
