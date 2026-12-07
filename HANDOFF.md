# HANDOFF.md — genealogy-setup

**Last Updated:** 2026-12-07

## What's Done
- Initialized local Git repository (`main`), public GitHub repo (`grantbuildswithai-creator/genealogy-setup`), and Google Drive outputs folder (`G:\My Drive\Antigravity\genealogy-setup`).
- Researched and verified current tooling and pricing (Ancestry GEDCOM limitations vs. RootsMagic TreeShare, Gramps Web vs. webtrees, Gramps Web AI/MCP capabilities, Apple iCloud Photos extraction tools, and Google Cloud Storage pricing/egress rules).
- Drafted a complete, public-safe v1 blueprint in `DESIGN-PLAN.md` (3-layer architecture, 4 phases, cost estimates, risk mitigations, and pre-written pass/fail criteria).
- Branded the family hub and public planning docs as **Michael's Lore** across `DESIGN-PLAN.md`, `AGENTS.md`, and `HANDOFF.md`, keeping Gramps Web strictly as the hidden under-the-hood open-source engine.
- Refined `DESIGN-PLAN.md` to v1.1 with baseline scale and hardware specs (2 Ancestry trees with 200+ people each and 1,000+ media items, thousands of labeled iCloud photos with working 2FA, planned UGREEN ≥ 12 TB NAS, existing DigitalOcean 4 GB RAM / 30 GB VM), prioritized `osxphotos` + `exiftool` to preserve photo labels, decoupled Phase 1 backups from the upcoming NAS purchase, and outlined Option A vs. Option B hosting.
- Updated `AGENTS.md` with the "max 2 questions at a time" rule and dated decisions.
- Committed and pushed sanitized planning docs (`AGENTS.md`, `DESIGN-PLAN.md`, `HANDOFF.md`) to `grantbuildswithai-creator/genealogy-setup` (`main`).

## Current State
- Sanitized planning docs (`AGENTS.md`, `DESIGN-PLAN.md` v1.1, `HANDOFF.md`) are committed and pushed to `main` on `grantbuildswithai-creator/genealogy-setup`.
- No Phase 1 tools, cloud buckets, or software licenses have been provisioned or purchased yet.

## Exact Next Steps
1. Confirm Mac access for `osxphotos` (to preserve Apple Photos labels/albums) and Windows/macOS preference for RootsMagic.
2. Obtain explicit user go-ahead to begin Phase 1 (inspecting local `.ged` baseline stats, setting up the Google Cloud Storage bucket, and purchasing RootsMagic full license).
3. Decide Phase 2 hosting choice (**Option A:** Michael's Lore on DigitalOcean 4 GB/30 GB VM + Vault/photos on UGREEN 12 TB+ NAS vs. **Option B:** all-in-one on UGREEN NAS) before Phase 2 deployment.
