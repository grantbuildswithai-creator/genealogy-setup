# HANDOFF.md — genealogy-setup

**Last Updated:** 2026-12-07  
**Active Conversation:** Workspace `c:\Users\user\Antigravity\genealogy-setup` | Conversation ID: `efec42e7-6f9c-42bb-b2d8-6cf01c6451e0`

## What's Done
- Initialized local Git repo (`main`), public GitHub repo (`grantbuildswithai-creator/genealogy-setup`), and Google Drive folder (`G:\My Drive\Antigravity\genealogy-setup`); pushed `DESIGN-PLAN.md` v2.0, `AGENTS.md`, and `HANDOFF.md` (`f9bd5c4`).
- Extracted **both** Ancestry trees locally using **free RootsMagic 11 Essentials (\$0)** into `D:\Genealogy-Vault\staging\tree-1\` and `D:\Genealogy-Vault\staging\tree-2\`, and copied them to `G:\My Drive\Antigravity\genealogy-setup\staging\`:
  - **`tree-1`:** 4,121 people (100% match vs. `.ged` baseline), 1,461 families, 824 sources, 40,731 citations, 17,880 events, 29,474 media links, **6,116 media files** (5,220.19 MB) + `.rmtree` (32.90 MB), **0** zero-byte files.
  - **`tree-2`:** 2,887 people (100% match vs. `.ged` baseline), 1,004 families, 708 sources, 28,279 citations, 12,386 events, 21,614 media links, **4,882 media files** (3,944.60 MB) + `.rmtree` (24.40 MB), **0** zero-byte files.
  - **Combined:** 7,008 people (before overlap check), 10,998 media files + 2 `.rmtree` databases = **11,000 files (9,222.09 MB / 9.01 GiB)**. Only 4 short `.html`/`.htm` Ancestry text stories missed auto-download (99.96% media match; 1 additional `.html` file had a leading `\ufeff` BOM in its filename).
- Built and self-tested `scripts/vault_verify.py` (standard-library-only `SHA-256` manifest generator/verifier with `--allow-cloud-trimmed` support for cloud-trimmed leading spaces/BOM).
- Generated `D:\Genealogy-Vault\staging\SHA256SUMS.txt` (1,255,144 bytes) and verified:
  - **`D:` strict verification:** `11,000 / 11,000` OK (`0` mismatched, `0` missing, `0` extra).
  - **`G:` cross-drive verification (`--allow-cloud-trimmed`):** `10,978` exact + `22` cloud-trimmed (21 leading-space + 1 leading `\ufeff` BOM filenames) = **`11,000 / 11,000` bit-for-bit identical** (`0` mismatched, `0` missing, `0` extra).
  - Copied `SHA256SUMS.txt` to `G:\My Drive\Antigravity\genealogy-setup\staging\SHA256SUMS.txt` (verified matching 1,255,144 bytes).
- Checked Google Drive for Desktop sync DB (`DriveFS`): 11,433 tracked items, down to **25** `local-only` items still uploading.
- Updated `AGENTS.md` (`Repository Map` and `How to Run`) and `HANDOFF.md` locally.

## Current State
- `scripts/vault_verify.py`, `AGENTS.md`, and `HANDOFF.md` have uncommitted local changes awaiting user approval to commit/push (last pushed commit: `f9bd5c4`).
- Raw `D:` and `G:` staging archives are checksum-verified (`11,000 / 11,000`), with `D:` kept untouched so `.rmtree` internal media links remain valid.
- Open-format tree normalization (`.gpkg` + `.ged` via free **Gramps Desktop**) and Checkpoint 1 restore testing have not started yet.

## Exact Next Steps
1. Get user approval to commit and push `scripts/vault_verify.py`, `AGENTS.md`, and `HANDOFF.md` to `grantbuildswithai-creator/genealogy-setup`.
2. *(Optional)* Manually grab the 4 minor missing `.html`/`.htm` Ancestry stories noted in chat if desired, and confirm Google Drive desktop icon reaches "Everything is up to date" (0 local-only items).
3. Install free **Gramps Desktop** (`Gramps.Gramps`), export both trees separately to open formats (`.gpkg` + `.ged` + raw media), regenerate `SHA256SUMS.txt` on the finalized Checkpoint 1 Vault, and run a clean restore test.
