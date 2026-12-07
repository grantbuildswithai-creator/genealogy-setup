# HANDOFF.md — genealogy-setup

**Last Updated:** 2026-12-07  
**Active Conversation:** Workspace `c:\Users\user\Antigravity\genealogy-setup` | Conversation ID: `efec42e7-6f9c-42bb-b2d8-6cf01c6451e0`

## What's Done
- Initialized local Git repo (`main`), public GitHub repo (`grantbuildswithai-creator/genealogy-setup`), and Google Drive folder (`G:\My Drive\Antigravity\genealogy-setup`); pushed `DESIGN-PLAN.md` v1.1, `AGENTS.md`, and `HANDOFF.md` (`582a976`).
- Branded the family hub and public planning docs as **Michael's Lore** (Gramps Web kept strictly under the hood) and added the "max 2 questions at a time" rule to `AGENTS.md`.
- Completed `/grill-me` review and updated `DESIGN-PLAN.md` to **v2.0** (Checkpoint 1: Ancestry -> Local `D:\` + Google Drive; Checkpoint 1.5: early-April Mom's Mac `osxphotos` onto portable SSD; Version 2: Google Cloud + Gemini AI + UGREEN ≥ 12 TB NAS local mirror; V1.5 & V2 steps remain open for re-examination before starting them).
- Verified anonymous baseline across both local gitignored `.ged` exports:
  - **Tree 1:** 2,887 people, 981 families, 705 sources, 3,182 media objects, 1,024/1,024 empty `FILE` tags, 255 `_URL` links (7.09 MB).
  - **Tree 2:** 4,121 people, 1,401 families, 816 sources, 3,550 media objects, 1,239/1,239 empty `FILE` tags, 195 `_URL` links (9.88 MB).
  - **Combined:** 7,008 people (before overlap check), 2,382 families, 1,521 sources, 6,732 media objects, 2,263/2,263 empty `FILE` tags, 450 external `_URL` links.
- Switched Checkpoint 1 to try **free RootsMagic Essentials (\$0)** first (creating two separate `.rmtree` files, one open at a time — paid ~\$39.95 full version only as fallback).
- Created local staging folders `D:\Genealogy-Vault\staging\tree-1\` and `D:\Genealogy-Vault\staging\tree-2\` (`D:` has ~2.6 TB free).
- Committed and pushed `DESIGN-PLAN.md` v2.0, `AGENTS.md`, and `HANDOFF.md` to `grantbuildswithai-creator/genealogy-setup` (`main`).

## Current State
- `DESIGN-PLAN.md` v2.0, `AGENTS.md`, and `HANDOFF.md` are committed and pushed to `origin/main`.
- `D:\Genealogy-Vault\staging\tree-1\` and `D:\Genealogy-Vault\staging\tree-2\` are ready.
- `winget install --id RootsMagic.RootsMagic.11` downloaded and verified the installer hash, then exited with code 1 because the installer requires Windows administrator (UAC) elevation; RootsMagic 11 is not yet installed.
- Both `.ged` files remain safely ignored by `.gitignore` in the workspace root (never committed).

## Exact Next Steps
1. User installs **RootsMagic 11** from `https://www.rootsmagic.com/` (or approves the Windows UAC elevation prompt) and launches it in **free RootsMagic Essentials (\$0)** mode.
2. Inside RootsMagic Essentials, user clicks **Create a New RootsMagic File -> Download from an Online Tree -> Ancestry**, signs into Ancestry, downloads **Tree 1** into `D:\Genealogy-Vault\staging\tree-1\`, and waits for completion.
3. Verify downloaded media file counts in `D:\Genealogy-Vault\staging\tree-1\` against our baseline before downloading **Tree 2** into `D:\Genealogy-Vault\staging\tree-2\`.
