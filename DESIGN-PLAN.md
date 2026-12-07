# DESIGN-PLAN.md — Michael's Lore (genealogy-setup)

> **Status:** Draft v1.1 — Refined with Scale & Hardware Specs; Awaiting Phase 1 Go-Ahead (Do not build or buy until approved)

---

## 1. Goal

Preserve a multi-generational family genealogy archive — branded for the family as **Michael's Lore** — currently stored across Ancestry.com (family trees, citations, and attached historical records/media) and Apple iCloud Photos (family photograph archive) so it is owned and controlled directly by the family, protected against single-vendor lock-in or account loss, easily accessible to relatives, and queryable by AI tools.

**Priority Order:**
1. **Data Preservation (Urgent):** Complete extraction from Ancestry.com and Apple iCloud Photos into open-format, multi-copy backups across independent storage providers and households.
2. **Family Access & Collaboration:** Browser-based access for non-technical family members and genealogy contributors with role-based permissions, plus a clean downloadable copy for a second family co-owner.
3. **AI-Ready Research & Custom Projects:** Structured database + REST API / Model Context Protocol (MCP) integration so AI tools can answer questions, transcribe scanned documents, surface research gaps, and power custom family history projects.
4. **Generational Governance:** Plain-English documentation, multi-admin access, and verified restore drills so the archive remains usable for decades.

---

## 2. Architecture Overview (3 Decoupled Layers)

Separating raw archival files from live web apps ensures that even if a server, app, or hosting company disappears years from now, the family's data remains intact and readable on any computer.

### Layer 1 — Forever Vault (Open-Format Archive, 3-2-1-1-0 Backup Rule)
Plain, software-independent files organized in a standardized folder hierarchy:
- **Tree & Citation Exports:** Standard GEDCOM (`.ged`), Gramps XML + media package (`.gpkg`), and native SQLite database backup.
- **Media & Photos:** Unmodified original image/document files (preserving EXIF/IPTC metadata and sidecar JSON where applicable).
- **Integrity & Longevity:** `SHA-256` checksum manifest for detecting silent file corruption ("bit rot") and a plain-text `README-FOR-FAMILY.txt` explaining how to open the files without specialized servers.

**Storage Targets (Zero Single Points of Failure):**
1. **Personal NAS (Planned — UGREEN ≥ 12 TB):** Future local primary copy on family network-attached storage. *Phase 1 staging:* Because the NAS is not purchased yet, Phase 1 backs up immediately to local PC storage, Google Cloud Storage, and the co-owner copy (plus an optional external USB drive), then syncs onto the UGREEN NAS once it arrives.
2. **Google Cloud Storage (GCS):** Cloud backup bucket with **Object Versioning** enabled (protects against accidental deletion or overwrites).
3. **Independent Second-Household Copy:** Complete downloadable archive held and managed independently by a second family co-owner.
4. **Offline Cold Copy (Recommended):** Encrypted external USB drive stored at a separate physical location.

### Layer 2 — Living Family Hub (Viewing & Collaboration)
- **Family Hub — Michael's Lore (powered under the hood by Gramps Web):**
  - **White-Label Branding:** Configured via Admin UI (`Settings > Administration > Customization`) so the family sees **Michael's Lore** (custom App title replacing the default browser tab and top bar text, custom theme colors, custom home page welcome note + featured family image, and optional custom domain such as `michaelslore.com`). Gramps Web stays strictly behind the scenes as the open-source engine.
  - Open-source, Docker-based web platform paired with the free **Gramps Desktop** application.
  - API-first Python/Flask backend (`Gramps Web API`) + modern web frontend (`Gramps.js`).
  - Role-based access control (**RBAC**: Guest, Member, Contributor, Editor, Owner) with automatic protection for living individuals.
  - Automated daily encrypted backups pushed to Google Cloud Storage.
  - *Alternative noted:* **webtrees** (PHP/MySQL) offers stronger per-edit moderation queues and granular per-fact permissions, but lacks a built-in modern REST API and native AI/MCP ecosystem.
- **Family Photos Viewing:**
  - Unmodified originals stay safely in the Layer 1 Forever Vault.
  - Viewable/shareable family gallery via **Google Photos** (easiest for non-technical relatives) and/or self-hosted **Immich** (Docker, AI face/object search, no vendor lock-in).

### Layer 3 — AI Research & Custom Projects
- **Built-in AI Assistant (inside Michael's Lore, via Gramps Web API):** Uses tool calling (full-text search, Gramps Object Query Language `GOQL`, relationship queries) rather than deprecated vector-embedding RAG (removed in Gramps Web API v3.25), plus vision support for reading scanned historical documents and dry-run edit proposals requiring human approval.
- **MCP Integration (`gramps-web-mcp`):** Connects external AI agents (Antigravity, Claude, custom scripts) to Michael's Lore's underlying REST API while respecting role permissions.
- **Custom Offline Workflows:** Read-only local exports (SQLite / JSON / GEDCOM) for batch analysis, timeline generation, or custom reporting.

---

## 3. Scope

- **In Scope:**
  - Extraction runbooks and checklists (Ancestry.com and Apple iCloud Photos).
  - Standardized Forever Vault folder layout, `SHA-256` checksum verification scripts, and GCS sync scripts.
  - Docker Compose deployment templates, HTTPS setup guidance, and automated GCS backup scripts for **Michael's Lore** (powered under the hood by Gramps Web, plus optional Immich).
  - AI / MCP configuration templates and restore-test procedures.
  - Public-safe, anonymized documentation and templates in this repository.
- **Out of Scope (for this public GitHub repository):**
  - Storing or committing real family trees, GEDCOM files, living relatives' personal information (PII), photos, account credentials, API keys, or private hostnames/IPs.
  - Personal family inventory sheets, private guides, and working exports belong exclusively in `G:\My Drive\Antigravity\genealogy-setup` or gitignored `local-private/`.

---

## 4. Phased Implementation Steps

### Phase 1 — Extraction & Forever Vault (Priority #1)
1. **1.1 Inventory:** Baseline scale confirmed: 2 Ancestry trees (200+ people each, 1,000+ attached media items), thousands of labeled Apple iCloud photos with working 2FA access, a planned UGREEN NAS (≥ 12 TB, not yet purchased), and an existing DigitalOcean VM (4 GB RAM / 30 GB storage). Full private inventory details remain exclusively in Google Drive / `local-private/`, never in Git.
2. **1.2 Ancestry Extraction:** While the Ancestry.com subscription is active, use **RootsMagic** (paid full license, **TreeShare**) to download 100% of **both** Ancestry trees along with all 1,000+ attached media items and historical document images. *(Critical: Ancestry's native GEDCOM export is text-only and drops all attached photos/scans.)* Manually audit items TreeShare may miss (secondary items, Shoebox items, stories, messages, DNA notes).
3. **1.3 Open-Format Normalization:** Import extracted data into free **Gramps Desktop** and generate clean archival exports (`.gpkg` + `.ged` + raw media folder).
4. **1.4 Apple iCloud Photos Extraction (Label-Preserving):** Because the iCloud library contains thousands of **labeled** photos (captions, titles, keywords, people/face tags, albums), **`osxphotos` + `exiftool` on a synced Mac** is the **strongly preferred primary tool** — it is the only verified method that preserves captions, keywords, people/face labels, and album folder organization (embedding them into permanent EXIF/XMP metadata + sidecars). `icloudpd` and `privacy.apple.com` strip keywords, people/face tags, and album organization, so they should only be used as fallbacks for raw media if no Mac is available. *(Avoid Apple's direct transfer to Google Photos as the master backup, since it omits Live Photos, shared/smart albums, and unedited RAW/original versions.)*
5. **1.5 Vault Packaging & Checksums:** Organize files into the standardized Vault directory structure, generate a `SHA-256` checksum manifest, and write `README-FOR-FAMILY.txt`.
6. **1.6 Multi-Target Sync:** Replicate the Forever Vault to:
   - (a) Local PC staging copy (replicated to the UGREEN ≥ 12 TB NAS once purchased)
   - (b) Google Cloud Storage bucket (with Object Versioning enabled)
   - (c) Independent copy handed off to the second family co-owner (delivered via NAS share, Google Drive, or physical drive to avoid GCS internet egress fees)
   - (d) Optional offline encrypted USB drive stored offsite
7. **1.7 Phase 1 Restore Test:** Download a sample set + tree backup from GCS to a clean folder, verify `SHA-256` checksums match, and verify the tree + media open intact in Gramps Desktop.

### Phase 2 — Family Access Hub ("Michael's Lore")
1. **2.1 Host Selection & HTTPS:** Choose between two hosting architectures based on the existing DigitalOcean VM (4 GB RAM / 30 GB storage) and upcoming UGREEN NAS (≥ 12 TB), then configure DNS + TLS/HTTPS certificates:
   - *VM fit:* 4 GB RAM comfortably runs Michael's Lore (underlying Docker stack uses ~1–2 GB RAM), and ~1,000+ Ancestry scans (~1–5 GB) can fit if root disk space allows, **but** 30 GB total storage is too small for thousands of original iCloud photos/videos.
   - **Option A (Recommended Split):** Host **Michael's Lore** (trees + Ancestry media) on the existing DigitalOcean VM (adding a small DigitalOcean Block Storage Volume if the 30 GB root disk gets tight) for reliable 24/7 HTTPS access, while storing the multi-TB Forever Vault + optional **Immich** photo gallery on the upcoming **UGREEN ≥ 12 TB NAS** (paired with Google Photos curated albums for effortless relative viewing).
   - **Option B (All-in-One on UGREEN NAS):** Host both Michael's Lore and Immich in Docker on the UGREEN NAS behind a reverse proxy / Cloudflare Tunnel. *(Trade-off: availability depends on home power/internet.)*
2. **2.2 Deploy & Brand Michael's Lore:** Launch the underlying Gramps Web Docker Compose stack, import verified `.gpkg` archive, apply **Michael's Lore** branding (`App title`, theme colors, welcome note, featured home image), configure RBAC user accounts (Guest / Member / Contributor / Editor / Owner), and verify living-person privacy filters.
3. **2.3 Automated Backups:** Schedule daily automated encrypted backups from Michael's Lore to Google Cloud Storage.
4. **2.4 Photo Gallery Layer:** Set up the chosen family viewing gallery (Google Photos curated albums and/or self-hosted Immich).

### Phase 3 — AI Interrogation & Custom Projects
1. **3.1 AI & MCP Connection:** Connect Michael's Lore's built-in AI Assistant (using an OpenAI-compatible API endpoint with zero-data-retention terms) and/or `gramps-web-mcp` for external AI clients.
2. **3.2 AI Privacy Guardrails:** Ensure model providers do not train on family data; restrict or redact living-relative PII when running external batch prompts.
3. **3.3 Verification Prompts:** Test structured relationship queries, historical document vision transcription, and dry-run edit proposals (confirming edits require human approval before saving).

### Phase 4 — Generational Governance & Offboarding
1. **4.1 Family Legacy Guide:** Create a plain-English guide explaining where all backups live, how to pay/maintain cloud accounts, and how to restore data (stored in Google Drive, the Forever Vault, and printed for key family members).
2. **4.2 Shared Ownership & Legacy Contacts:** Grant co-owner IAM permissions on the Google Cloud project, set up shared emergency password-manager access, and configure Google Inactive Account Manager / Apple Legacy Contact.
3. **4.3 Full Disaster-Recovery Drill:** Restore the entire archive from Forever Vault backups onto a clean test instance and verify counts and media links.
4. **4.4 Subscription Decision:** Decide whether to downgrade or cancel the paid Ancestry.com subscription *only after* all Phase 1–4 verification gates pass.

---

## 5. Tools, Accounts & Estimated Costs

**Budget Cap:** \$100/month | **Target Ongoing Cost:** ~\$5–\$30/month

| Component | Tool / Service | Estimated Cost | Notes |
| :--- | :--- | :--- | :--- |
| Ancestry tree + media extraction | **RootsMagic** (Full License, TreeShare) | ~\$39.95 one-time | Perpetual license; free *Essentials* tier excludes TreeShare media sync. (*Alt: Family Tree Maker.*) |
| Tree normalization & self-hosted hub | **Gramps Desktop** + **Gramps Web** *(under-the-hood engine for **Michael's Lore**)* | \$0 | Open-source (Docker Compose for the underlying engine). |
| iCloud Photos extraction | **`osxphotos`** / **`icloudpd`** / Apple Privacy | \$0 | Open-source CLI tools or official Apple download. |
| Self-hosted photo gallery (optional) | **Immich** | \$0 | Open-source Docker photo server. |
| Cloud archive storage (US list rates) | **Google Cloud Storage (GCS)** | ~\$1–\$10/mo (for ~500 GB) | Standard ~\$0.020/GB/mo; Nearline ~\$0.010/GB/mo (30-day min); Coldline ~\$0.004/GB/mo (90-day min); Archive ~\$0.0012–\$0.0024/GB/mo (365-day min). Internet egress ~\$0.12/GB after first 1 GB/mo + small retrieval/operation fees. |
| Web hosting for Michael's Lore | Existing **DigitalOcean VM** (or new VM) | \$0 incremental (or ~\$12–\$24/mo) | Depends on existing VM RAM/CPU/disk; optional domain ~\$12/yr. |
| AI query & transcription usage (Phase 3) | LLM API (pay-as-you-go) | ~\$2–\$15/mo | Depends on query and document OCR/vision volume. |
| Offline cold backup drives (optional) | External USB SSD/HDD | ~\$60–\$120 one-time | Recommended for offsite physical redundancy. |

---

## 6. Risks & Mitigations

1. **Incomplete Ancestry Export (Missing Photos/Scans):**
   - *Risk:* Standard GEDCOM files contain text only and leave behind attached census scans, certificates, and photos.
   - *Mitigation:* Extract via RootsMagic TreeShare while subscription is active; run a manual audit for secondary trees, Shoebox items, stories, and notes; verify person/media counts before cancelling Ancestry.
2. **Apple iCloud Account Lockout & Loss of Photo Labels During Export:**
   - *Risk:* Apple ID/2FA access could be lost over time, and using `icloudpd`, `privacy.apple.com`, or Apple's direct transfer to Google Photos strips Apple Photos keywords, people/face labels, and album organization.
   - *Mitigation:* Prioritize full extraction in Phase 1 using `osxphotos` + `exiftool` on a Mac synced to iCloud Photos to preserve captions, keywords, face labels, and albums into open EXIF/XMP + sidecars; verify sample exported photos retain labels before declaring Phase 1.4 complete.
3. **Single-Person "Bus Factor" or Lapsed Billing:**
   - *Risk:* One maintainer loses access or a credit card expires, causing cloud servers or buckets to be suspended.
   - *Mitigation:* Plain-file Forever Vault readable without servers; co-owner IAM access on Google Cloud + billing alerts; independent copy in a second household; plain-English printed Family Legacy Guide.
4. **Silent File Corruption ("Bit Rot"), Accidental Deletion, or Ransomware:**
   - *Risk:* Corrupted images or accidental sync deletions overwrite good backups.
   - *Mitigation:* Generate and re-verify `SHA-256` checksum manifests; enable **Object Versioning** on GCS buckets; keep an offline cold drive disconnected from the network.
5. **Unexpected Google Cloud Retrieval or Egress Fees:**
   - *Risk:* Deleting/replacing Nearline/Coldline/Archive objects before minimum retention periods (30/90/365 days) triggers early-deletion charges, and sharing large downloads directly from GCS incurs ~\$0.12/GB egress.
   - *Mitigation:* Choose storage classes deliberately (Standard for frequently synced files, Coldline/Archive only for stable master snapshots), set GCP billing alerts, and give relatives bulk copies via NAS/Drive/physical media rather than GCS internet downloads.
6. **Accidental Public Exposure of Living Family PII:**
   - *Risk:* This GitHub repo is **public**; pushing real family exports or credentials exposes private data permanently in Git history.
   - *Mitigation:* Strict `.gitignore` rules (`local-private/`, `*.ged`, `*.gedcom`, `.env*`, credentials), pre-commit `git status` and diff checks, HTTPS + mandatory login on Michael's Lore, and living-person privacy filters enabled.

---

## 7. Definition of Done & Pass/Fail Test Criteria (Written Before Testing)

### Phase 1 PASS Criteria
- [ ] **100% Ancestry Parity:** Exported person count and attached media count match the live Ancestry.com tree(s) within verified audit tolerances (0 unexplained missing media files).
- [ ] **100% iCloud Originals & Labels:** Complete library of unmodified iCloud photos/videos extracted and verified against iCloud item count, with photo labels (captions/keywords/people/albums) confirmed preserved in EXIF/XMP or sidecars on sample audit checks.
- [ ] **Checksums Verified:** `SHA-256` manifest generated and passes `0` errors on verification.
- [ ] **Multi-Copy Redundancy:** Identical verified Vault stored on (1) Local staging copy (and UGREEN NAS once purchased), (2) Google Cloud Storage bucket with Object Versioning enabled, and (3) a second family co-owner's independent storage.
- [ ] **Phase 1 Restore Test Passes:** Sample media and tree package downloaded from GCS pass `SHA-256` verification and open cleanly in Gramps Desktop.

### Phase 2 PASS Criteria
- [ ] **Michael's Lore** is reachable over HTTPS with login required, custom branding active (browser tab, top bar, welcome home page), and living-person privacy active.
- [ ] Non-technical family member (Viewer/Member role) and genealogy contributor (Contributor/Editor role) successfully log in and perform role-appropriate actions.
- [ ] Automated daily backup job writes a verifiable snapshot to GCS.

### Phase 3 PASS Criteria
- [ ] AI Assistant and/or MCP client answers 3 factual genealogy queries accurately with source citations, transcribes 1 sample historical scan, and proposes 1 dry-run edit that requires explicit human approval.

### Phase 4 PASS Criteria
- [ ] Plain-English Family Legacy Guide is reviewed by a co-owner/family member.
- [ ] Co-owner confirms independent login/IAM access to Google Cloud backups and documentation.
- [ ] Clean-slate disaster recovery drill restores the full tree and media from the Forever Vault without relying on Ancestry or the original live server.

### Explicit FAIL Conditions
- Any unrecovered loss of Ancestry tree data, attached source images, or Apple iCloud originals.
- Any single point of failure (only one cloud provider, one device, or one person holding access/billing control).
- Cancelling the Ancestry subscription before Phase 1 parity and restore tests pass.
- Any living relative's personal data, raw GEDCOM, private photo, or secret/credential committed to this public GitHub repository.

---

## 8. Open Questions (Remaining)

1. **Mac Access & Extraction OS:** Do you have access to a Mac (strongly recommended for `osxphotos` to preserve all Apple Photos labels, people tags, and albums), and will you run RootsMagic on Windows or macOS?
2. **Phase 2 Hosting Choice (decide before Phase 2):** Do you prefer **Option A** (Michael's Lore on the existing DigitalOcean 4 GB / 30 GB VM + Vault/photos on the upcoming UGREEN 12 TB+ NAS) or **Option B** (everything self-hosted on the UGREEN NAS)?

---

## 9. Dated Decisions

- **2026-12-07:** Scaffolded `grantbuildswithai-creator/genealogy-setup` (public GitHub repo) and `G:\My Drive\Antigravity\genealogy-setup` before drafting the technical blueprint.
- **2026-12-07:** Drafted 4-phase, 3-layer architecture separating the open-format **Forever Vault** (NAS + Google Cloud Storage + independent co-owner copy) from the **Living Family Hub** (Gramps Web + photo gallery) and **AI Layer** (Gramps Web AI Assistant / `gramps-web-mcp`). Selected **RootsMagic TreeShare** over Ancestry's native GEDCOM export because Ancestry GEDCOM omits attached media/records. Set ongoing budget cap at \$100/month with a target of \$5–\$30/month.
- **2026-12-07:** Named the family hub and public project brand **Michael's Lore** (approved for use in this public repository). Confirmed keeping **Gramps Web** strictly as the hidden under-the-hood open-source engine, white-labeled as **Michael's Lore** in Phase 2 (custom App title, theme colors, home page note/image, and optional custom domain).
- **2026-12-07:** Incorporated baseline scale and hardware specs (2 Ancestry trees with 200+ people each and 1,000+ media items; thousands of labeled iCloud photos with working 2FA; planned UGREEN ≥ 12 TB NAS; existing DigitalOcean 4 GB RAM / 30 GB storage VM). Prioritized `osxphotos` + `exiftool` (on a synced Mac) for iCloud extraction to preserve photo labels/albums/people tags, and decoupled Phase 1 backups from the upcoming NAS purchase. User approved committing and pushing sanitized planning docs to the public GitHub repo.
