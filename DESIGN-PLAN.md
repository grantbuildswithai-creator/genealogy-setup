# DESIGN-PLAN.md — Michael's Lore (genealogy-setup)

> **Status:** v2.0 — Checkpoint 1 COMPLETE (Ancestry Archived in Open Formats on `D:\` + Google Drive & Restore-Tested; V1.5 April Mac & V2 Ready When User Decides)
>
> **Side projects have their own spec files**. See [§ 10 Related Specs](#10-related-specs).

---

## 1. Goal & Strategy (2-Version Roadmap)

Preserve a multi-generational family genealogy archive — branded for the family as **Michael's Lore** — currently stored across Ancestry.com (2 separate family trees — verified anonymous baseline across both local `.ged` exports: Tree 1 has 2,887 people, 981 families, 705 sources, 3,182 media objects, and 1,024 empty `FILE` tags; Tree 2 has 4,121 people, 1,401 families, 816 sources, 3,550 media objects, and 1,239 empty `FILE` tags; combined total 7,008 people before overlap check, 2,382 families, 1,521 sources, 6,732 media objects, 2,263/2,263 empty `FILE` tags, and 450 external `_URL` links; plenty of subscription breathing room), Mom's Apple iCloud Photos (thousands of labeled photos with healthy 2FA access), and an **Evernote** account (family notes and likely **audio recordings / oral histories**, access pending), so the family owns 100% of the raw open files with zero vendor lock-in.

To slow down building and de-risk each step, the work is split into three deliberate checkpoints:

1. **Version 1 / Checkpoint 1 (Preservation First, Low Friction):** Extract both Ancestry trees separately along with 100% of attached media into open formats, store on **Local PC + Google Drive**, verify parity and checksums, and pause cleanly.
2. **Checkpoint 1.5 (Early April — Mom's Mac Visit):** Run `osxphotos` + `exiftool` on Mom's Mac straight onto a **1–2 TB portable USB SSD** so 100% of original photos plus captions, keywords, people/face labels, and albums are preserved without crowding her internal Mac storage.
3. **Version 2 (Durable, Programmable Google Cloud Hub + Local NAS Mirror):** A flexible, cloud-hosted **Google Cloud + Gemini AI** platform managed by the primary builder (with 1–2 trusted editors and mostly family readers), mirrored locally to the upcoming **UGREEN ≥ 12 TB NAS** + offline drive. Supports **both** a ready-made private family hub **and** custom interactive experiences (timelines, ancestor spotlights, accessible web views) built on top of the open database and API/MCP.

---

## 2. Architecture Overview (3 Decoupled Layers)

Separating raw archival files from live web apps ensures that even if a server, app, or cloud provider disappears years from now, the family's data remains intact and readable on any computer.

### Layer 1 — Forever Vault (Open-Format Archive)
Plain, software-independent files organized in a standardized folder hierarchy:
- **Tree & Citation Exports:** Standard GEDCOM (`.ged`), Gramps XML + media package (`.gpkg`), and native SQLite database backup (kept separate per tree in V1).
- **Media & Photos:** Unmodified original image/document files (`osxphotos`-preserved EXIF/XMP metadata + sidecar JSON where applicable).
- **Integrity & Longevity:** `SHA-256` checksum manifest for detecting silent file corruption ("bit rot") and a plain-text `README-FOR-FAMILY.txt` explaining in plain English how to open the files without specialized servers.

**Storage Progression:**
- **Version 1 (Checkpoint 1):** Local PC + **Google Drive** (zero extra cloud setup, simple to inspect and share).
- **Checkpoint 1.5 (Early April):** **1–2 TB Portable USB SSD** (raw `osxphotos` capture at Mom's) + Local PC / Google Drive.
- **Version 2 (Full 3-2-1-1-0 Redundancy):**
  1. **Google Cloud Storage (GCS)** with **Object Versioning** enabled (protects against accidental deletion, overwrites, or ransomware).
  2. **Local UGREEN NAS (≥ 12 TB, Planned):** Full local mirror of the Forever Vault.
  3. **Independent Second-Household Copy:** Complete downloadable archive held independently by a second family co-owner.
  4. **Offline Cold Copy:** Encrypted external USB SSD stored at a separate physical location.

### Layer 2 — Living Family Hub ("Michael's Lore", Version 2)
- **Engine & White-Labeling:** Powered under the hood by **Gramps Web** (open-source Docker stack, Python/Flask REST API, paired with free **Gramps Desktop**), branded for the family as **Michael's Lore** via Admin UI (`Settings > Administration > Customization` -> `App title`, custom theme colors, custom home page welcome note + featured family image, and optional custom domain such as `michaelslore.com`).
- **Hosting (Google Cloud Preferred):** Dedicated **Google Cloud Compute Engine VM** (e.g., `e2-medium`: 2 vCPU, 4 GB RAM + expandable Persistent Disk) — keeps web hosting, GCS backups, IAM co-ownership, billing, and Gemini AI in one trusted Google Cloud project with zero 30 GB disk crunch. *(Fallback option: existing DigitalOcean 4 GB RAM / 30 GB VM if zero incremental VM cost is preferred.)*
- **Two Separate Trees — Multi-Tree Technical Constraint (Verified):** Both trees are extracted and archived separately in V1. Gramps Web supports multi-tree mode (`GRAMPSWEB_TREE=*`, `GRAMPSWEB_MEDIA_PREFIX_TREE=true`), **but each user login is tied to a single tree**. In V2 we will choose cleanly between: (a) separate logins/links per tree, (b) merging the two trees if they connect, or (c) putting a custom unified front-end over both APIs.
- **Roles & Privacy:** 1–2 trusted editors (`Owner` / `Editor`), mostly family readers (`Member` / `Guest`), with living-person privacy filters configurable per role.
- **Family Photos Viewing:** **Google Photos** curated albums for effortless relative browsing, while unmodified `osxphotos`-labeled originals remain untouched in the Forever Vault (optional self-hosted **Immich** on the UGREEN NAS later if desired).

### Layer 3 — Programmable AI & Custom Interactive Experiences (Version 2)
- **Native Google Gemini AI Assistant:** Gramps Web's built-in AI Assistant uses **Pydantic AI** tool calling (full-text search, Gramps Object Query Language `GOQL`, relationship queries, document vision OCR, and dry-run edit proposals requiring human approval) and supports Google Gemini natively (`GRAMPSWEB_LLM_MODEL=google:gemini-2.5-flash` + `GOOGLE_API_KEY`; exact model ID verified at V2 deploy time). Cloud AI is approved by the user (using paid/zero-retention API terms).
- **External AI & MCP (`gramps-web-mcp`):** Connects Antigravity, Claude, Gemini, and custom scripts to Michael's Lore's REST API while respecting role permissions.
- **Custom Interactive Environments:** Because the core data lives in open formats (SQLite / JSON / GEDCOM / REST API), the builder can freely create custom interactive timelines, storybooks, ancestor spotlights, and accessible web views without ever re-exporting or hitting vendor lock-in.
- **Genealogy Intelligence Analytics & Storytelling Track (In-Repo Public-Safe Scripts):** Generic, public-safe Python ingestion/enrichment scripts and BigQuery SQL views live directly in this repository (`scripts/` + `sql/`), backed by a dedicated Google Cloud project named `genealogy`. All raw `.gramps` files, `.env` configuration (project ID, bucket name, root person handle), and private query outputs stay strictly gitignored (`local-private/`, `data/`, `.env*`). Provides an immediate, ~\$0/month (BigQuery free tier) early build of Layer 3.

---

## 3. Scope

- **In Scope:**
  - Extraction runbooks and checklists (Ancestry.com via free RootsMagic Essentials initial Ancestry download (paid TreeShare only as fallback); Apple iCloud Photos via `osxphotos` + `exiftool`; Evernote export `.enex` + extracted original audio files).
  - Standardized Forever Vault folder layout, `SHA-256` checksum verification scripts, and GCS/NAS sync scripts.
  - Docker Compose deployment templates, HTTPS setup guidance, Gemini AI/MCP configuration, and automated GCS backup scripts for **Michael's Lore** (powered under the hood by Gramps Web, plus optional Immich).
  - Restore-test procedures and plain-English family legacy guides.
  - Public-safe, anonymized documentation and templates in this repository.
- **Out of Scope (for this public GitHub repository):**
  - Storing or committing real family trees, GEDCOM files (`.ged` / `.gedcom`), living relatives' personal information (PII), photos, account credentials, API keys, or private hostnames/IPs.
  - Personal family inventory sheets, private guides, and working exports belong exclusively in `G:\My Drive\Antigravity\genealogy-setup` or gitignored `local-private/`.

---

## 4. Phased Implementation Roadmap

### Version 1 / Checkpoint 1 — Ancestry Extraction -> Local PC + Google Drive *(First Build Milestone)*
1. **1.1 Baseline Audit:** Verified anonymous baseline across both local `.ged` exports (inspected locally only, never committed): Tree 1 has 2,887 people, 981 families, 705 sources, 3,182 media objects, and 1,024/1,024 empty `FILE` tags (255 `_URL` links); Tree 2 has 4,121 people, 1,401 families, 816 sources, 3,550 media objects, and 1,239/1,239 empty `FILE` tags (195 `_URL` links); combined 7,008 people (before overlap check), 2,382 families, 1,521 sources, 6,732 media objects, 2,263/2,263 empty `FILE` tags, and 450 external `_URL` links. Local staging folders created at `D:\Genealogy-Vault\staging\tree-1\` and `D:\Genealogy-Vault\staging\tree-2\`; full private tree/media inventory stays in Google Drive / `local-private/`.
2. **1.2 Ancestry Extraction (Both Trees Separately):** While the Ancestry.com subscription is active, use **RootsMagic Essentials (Free, \$0)** to perform an initial one-time download of **Tree 1** and **Tree 2** into two separate local `.rmtree` files saved in `D:\Genealogy-Vault\staging\tree-1\` and `D:\Genealogy-Vault\staging\tree-2\` (RootsMagic automatically creates `<TreeName>_media` subfolders next to each `.rmtree` file; one file open at a time; no separate RootsMagic accounts needed — just your existing Ancestry login) along with 100% of attached media/scans. *(Fallback: upgrade to paid RootsMagic Full ~\$39.95 only if Essentials hits an unexpected limit or ongoing 2-way TreeShare sync is wanted.)* Manually audit items the download may miss (Shoebox items, stories, messages, DNA notes).
3. **1.3 Open-Format Normalization & Checksums:** Import each tree separately into free **Gramps Desktop**, export clean archival bundles (`.gpkg` + `.ged` + raw media folder), generate a `SHA-256` checksum manifest, and write `README-FOR-FAMILY.txt`.
4. **1.4 Checkpoint 1 Storage & Verification:** Store verified Vault copies on **Local PC** and **Google Drive**; run a clean restore check in Gramps Desktop to confirm 100% person and media parity, then pause cleanly.

### Checkpoint 1.5 (Early April) — Mom's Mac Apple Photos Extraction
1. **1.5.1 Pre-Visit Prep (Before April):** Write and verify a step-by-step **April Mac Extraction Runbook** and prepare a **1–2 TB portable USB SSD**.
2. **1.5.2 Sync & Export with Labels Intact:** On Mom's Mac, handle Apple's **"Optimize Mac Storage"** setting carefully so full-resolution originals download cleanly without filling her internal Mac drive, then run **`osxphotos` + `exiftool`** to export unmodified originals plus captions, keywords, people/face labels, and album structures directly onto the portable SSD. *(Note: `icloudpd` and `privacy.apple.com` strip keywords, people tags, and albums, so they are fallback raw-file options only.)*
3. **1.5.3 Audit & Checksum:** Verify sample exported photos retain labels and album metadata, generate a `SHA-256` manifest, and replicate to Local PC / Google Drive (and later GCS + UGREEN NAS).

### Checkpoint 1.5B (Access Pending) — Evernote Notes & Audio Recordings Extraction
1. **1.5B.1 Secure Access:** Obtain Evernote account login / 2FA access (coordinating with Mom).
2. **1.5B.2 Full Open-Format Export:** Export all Evernote notebooks as open XML (`.enex`) plus extract raw, unmodified audio recordings (e.g., `.m4a`/`.mp3`/`.wav`) and note metadata into `D:\Genealogy-Vault\` and Google Drive with `SHA256SUMS.txt` verification.
3. **1.5B.3 Future Version 2 Enrichment:** In Version 2, attach audio files to corresponding ancestor profiles in **Michael's Lore** and optionally transcribe oral histories via Google Gemini so family members can both listen to original voices and search transcripts.

### Version 2 / Phase 2 — Google Cloud Family Hub ("Michael's Lore") & Durable Vault
1. **2.1 Google Cloud Foundation:** Configure a Google Cloud project with a **Google Cloud Storage** bucket (Object Versioning enabled), billing alerts, and co-owner IAM access.
2. **2.2 Deploy & Brand Michael's Lore:** Provision a **Google Cloud Compute Engine VM** (`e2-medium`, 4 GB RAM + Persistent Disk, HTTPS/TLS, optional custom domain), deploy the underlying Gramps Web Docker Compose stack, finalize the multi-tree login UX (separate logins vs. merged vs. custom unified front-end), apply **Michael's Lore** white-label branding, and configure Editor + Reader accounts.
3. **2.3 Automated Backups & Local NAS Mirror:** Schedule daily encrypted backups from Michael's Lore to GCS, and mirror the complete Forever Vault to the **UGREEN ≥ 12 TB NAS** (once purchased), a second family co-owner copy, and an offline encrypted USB SSD.
4. **2.4 Family Photo Viewing Layer:** Publish curated albums to **Google Photos** for easy relative access (optional self-hosted **Immich** on the UGREEN NAS later if desired).

### Version 2 / Phase 3 — Google Gemini AI & Custom Interactive Experiences
1. **3.1 Connect Gemini + MCP:** Configure `GRAMPSWEB_LLM_MODEL` with the Google Gemini API and connect `gramps-web-mcp` for external AI workflows.
2. **3.2 Build First Interactive Experience:** Verify factual Q&A with source citations, handwritten scan transcription, and dry-run edit proposals requiring human approval, then prototype a custom interactive family view or timeline powered by the API/Vault.

### Version 2 / Phase 4 — Generational Governance & Offboarding
1. **4.1 Plain-English Family Legacy Guide:** Document where all backups live, how cloud billing/ownership works, and how to restore data (stored in Google Drive, the Forever Vault, and printed for key family members).
2. **4.2 Shared Ownership & Legacy Contacts:** Confirm co-owner IAM permissions on Google Cloud, shared emergency password-manager access, Google Inactive Account Manager, and Apple Legacy Contact.
3. **4.3 Full Disaster-Recovery Drill:** Restore the entire archive from Forever Vault backups onto a clean test instance and verify counts and media links.
4. **4.4 Subscription Decision:** Decide whether to downgrade or cancel the paid Ancestry.com subscription *only after* Checkpoint 1 and V2 verification gates pass.

---

## 5. Tools, Accounts & Estimated Costs

**Budget Cap:** \$100/month

### Version 1 (Checkpoint 1) & Checkpoint 1.5 — One-Time / \$0 Monthly
| Component | Tool / Service | Estimated Cost | Notes |
| :--- | :--- | :--- | :--- |
| Ancestry tree + media extraction | **RootsMagic Essentials** *(try free first)* | **\$0** *(fallback: ~\$39.95 full)* | Free tier supports initial one-time Ancestry tree + media download (one file open at a time). Full license only needed for ongoing 2-way TreeShare sync. (*Alt: Family Tree Maker ~\$80–\$100.*) |
| Tree normalization & verification | **Gramps Desktop** | \$0 | Free, open-source desktop software. |
| Checkpoint 1 storage | **Local PC + Google Drive** | \$0 incremental | Uses existing storage/Drive capacity. |
| Checkpoint 1.5 photo extraction | **`osxphotos` + `exiftool`** | \$0 | Open-source CLI tools run on Mom's Mac in April. |
| Portable photo capture drive | **1–2 TB Portable USB SSD** | ~\$80–\$150 one-time | Only if not already owned; avoids filling Mom's Mac disk. |

### Version 2 — Ongoing Google Cloud & Local Mirror (~ \$30–\$55/month)
| Component | Tool / Service | Estimated Cost | Notes |
| :--- | :--- | :--- | :--- |
| Cloud VM for Michael's Lore | **Google Cloud Compute Engine `e2-medium`** (2 vCPU, 4 GB RAM, `us-central1`) | ~\$24.46/mo on-demand (~\$15.41/mo 1-yr CUD) + ~\$2–\$10/mo Persistent Disk | Expandable disk avoids the 30 GB crunch. *(Fallback: existing DigitalOcean 4 GB / 30 GB VM = \$0 incremental -> ~\$5–\$25/mo total.)* |
| Cloud archive storage | **Google Cloud Storage (GCS)** (~500 GB) | ~\$1–\$10/mo | Standard ~\$0.020/GB/mo; Coldline ~\$0.004/GB/mo (90-day min); Archive ~\$0.0012–\$0.0024/GB/mo (365-day min). Internet egress ~\$0.12/GB after first 1 GB/mo. |
| AI query & document OCR | **Google Gemini API** (pay-as-you-go) | ~\$2–\$15/mo | Scales with chat queries and document vision OCR volume. |
| Custom domain (optional) | Domain (e.g., `michaelslore.com`) | ~\$12/yr | Keeps the family URL branded without "gramps". |
| Local Vault mirror (hardware) | **UGREEN NAS (≥ 12 TB)** + optional offline SSD | Hardware purchase | Planned future purchase; not required for Checkpoint 1. |

---

## 6. Risks & Mitigations

1. **Incomplete Ancestry Export (Missing Photos/Scans):**
   - *Risk:* Standard GEDCOM files contain text only and omit attached census scans, certificates, and photos.
   - *Mitigation:* Extract both trees via RootsMagic Essentials initial Ancestry download (paid full license only if needed) while the subscription is active; manually audit Shoebox, stories, messages, and DNA notes; verify person/media counts before cancelling Ancestry.
2. **Apple iCloud Account Lockout, Mac Disk Full, or Loss of Photo Labels:**
   - *Risk:* Using `icloudpd`, `privacy.apple.com`, or Apple's direct transfer to Google Photos strips Apple Photos keywords, people/face tags, and albums; meanwhile, Macs with "Optimize Mac Storage" enabled can fill their internal drive while downloading thousands of originals.
   - *Mitigation:* Wait for April access to Mom's Mac (or optionally take a raw-only emergency safety copy first), follow a pre-tested **April Mac Extraction Runbook**, export via `osxphotos` + `exiftool` straight onto a 1–2 TB portable USB SSD, and verify labels survive on sample files.
3. **Single-Person "Bus Factor" or Lapsed Billing:**
   - *Risk:* One maintainer loses access or a credit card expires, suspending cloud VMs or buckets.
   - *Mitigation:* Plain-file Forever Vault readable without servers; co-owner IAM access on Google Cloud + billing alerts; independent copy in a second household; plain-English printed Family Legacy Guide.
4. **Silent File Corruption ("Bit Rot"), Accidental Deletion, or Ransomware:**
   - *Risk:* Corrupted files or accidental sync deletions overwrite good backups.
   - *Mitigation:* Generate and re-verify `SHA-256` checksum manifests; enable **Object Versioning** on GCS buckets; keep an offline cold drive disconnected from the network.
5. **Unexpected Google Cloud Retrieval or Egress Fees:**
   - *Risk:* Replacing Coldline/Archive objects before 90/365-day minimums triggers early-deletion charges, and sharing large bulk downloads directly from GCS incurs ~\$0.12/GB egress.
   - *Mitigation:* Use Standard storage for active files and Coldline/Archive only for stable master snapshots; set GCP billing alerts; share bulk copies via Google Drive, NAS, or physical media.
6. **Accidental Public Exposure of Living Family PII:**
   - *Risk:* This GitHub repo is **public**; pushing real family exports or credentials exposes private data permanently in Git history.
   - *Mitigation:* Strict `.gitignore` rules (`local-private/`, `*.ged`, `*.gedcom`, `.env*`, credentials), pre-commit `git status` and diff checks, HTTPS + mandatory login on Michael's Lore, and living-person privacy filters for non-editor family readers.
7. **Multi-Tree Login Friction in Gramps Web:**
   - *Risk:* In multi-tree mode (`GRAMPSWEB_TREE=*`), each Gramps Web user login is tied to a single tree, which could surprise relatives expecting to browse both trees with one login.
   - *Mitigation:* Keep both trees extracted and archived separately in V1, then explicitly choose the best V2 UX (separate logins/links, merging connected trees, or a unified custom front-end) before family rollout.
8. **Evernote Account Access & Proprietary Lock-In:**
   - *Risk:* Evernote free-tier device limits, subscription changes, or account-access delays could lock away family audio recordings and notes.
   - *Mitigation:* Prioritize full `.enex` notebook exports and raw audio file extraction into `D:\Genealogy-Vault\` and Google Drive as soon as login access is obtained.

---

## 7. Definition of Done & Pass/Fail Test Criteria (Written Before Testing)

### Checkpoint 1 (V1) PASS Criteria
- [x] **Both Ancestry Trees Extracted Separately:** Tree 1 and Tree 2 exported via RootsMagic Essentials (\$0) with person and media counts verified (4,121 + 2,887 = 7,008 people; 10,994 bundled media files inside `.gpkg`, 0 unexplained missing photos/scans; 4 minor `.html`/`.htm` stories intentionally skipped).
- [x] **Open Formats & Checksums Verified:** Clean `.gpkg`, `.gramps`, and `.ged` exports generated via Gramps Desktop (`v6.0.8`) with `SHA256SUMS.txt` passing `0` errors (`7 / 7` files, `9,064.56 MB` / `8.85 GiB`) and a plain-English `README-FOR-FAMILY.txt`.
- [x] **Stored & Verified:** Identical Checkpoint 1 archive stored on **Local `D:`** (`D:\Genealogy-Vault\vault-v1\`) and **Google Drive** (`G:\My Drive\Antigravity\genealogy-setup\vault-v1\`) with strict `0`-error parity, and restored cleanly from Google Drive in a fresh Gramps Desktop test (`4,121` + `2,887` people and `6,113` + `4,881` media files intact, `0` zero-byte files).

### Checkpoint 1.5 (April Mac Export) PASS Criteria
- [ ] **100% iCloud Originals & Labels:** Complete library of unmodified iCloud photos/videos extracted onto portable SSD and verified against iCloud item count, with captions, keywords, people/face tags, and albums confirmed intact on sample files.

### Checkpoint 1.5B (Evernote Audio & Notes) PASS Criteria
- [ ] **Evernote Archive Extracted:** All Evernote notebooks exported to `.enex` and raw original audio recordings extracted, verified playable, `SHA-256` checksummed (`0` errors), and stored on `D:\` + Google Drive.

### Version 2 Phase 2 PASS Criteria
- [ ] **Michael's Lore** is reachable over HTTPS on Google Cloud with login required, custom branding active (browser tab, top bar, welcome home page), and Editor + Reader roles configured.
- [ ] Automated daily backup job writes verifiable snapshots to GCS (with Object Versioning enabled), and the full Forever Vault is mirrored to the UGREEN NAS + co-owner copy.

### Version 2 Phase 3 PASS Criteria
- [ ] Google Gemini AI Assistant and/or `gramps-web-mcp` answers 3 factual genealogy queries accurately with citations, transcribes 1 sample historical scan, and proposes 1 dry-run edit requiring explicit human approval.
- [ ] First custom interactive experience prototype works against the live/open archive without manual data re-export.

### Version 2 Phase 4 PASS Criteria
- [ ] Plain-English Family Legacy Guide is reviewed by a co-owner/family member and co-owner confirms independent Google Cloud IAM access.
- [ ] Clean-slate disaster recovery drill restores the full trees and media from the Forever Vault without relying on Ancestry or the original live VM.

### Explicit FAIL Conditions
- Any unrecovered loss of Ancestry tree data, attached source images, or Apple iCloud originals/labels.
- Any single point of failure in V2 (only one cloud provider, one device, or one person holding access/billing control).
- Cancelling the Ancestry subscription before Checkpoint 1 and V2 parity/restore tests pass.
- Any living relative's personal data, raw GEDCOM, private photo, or secret/credential committed to this public GitHub repository.

---

## 8. Known vs. Untested / Deferred Decisions

- **Verified in Docs/Research:** `rootsmagic.com` docs confirm free RootsMagic Essentials supports initial one-time Ancestry tree + media download (verified live: pulled 7,008 people + 10,998 media files across both trees for \$0); Gramps Desktop `v6.0.8` open-format normalization (`.gpkg` + `.gramps`), `SHA256SUMS.txt` parity (`7 / 7` files, `0` errors), and clean restore from Google Drive verified live; `osxphotos` + `exiftool` preservation of Apple Photos captions/keywords/people/albums; Gramps Web Admin UI branding, multi-tree single-login constraint, and Pydantic AI Google Gemini support (`google:` provider prefix); Google Cloud Compute Engine `e2-medium` list rates (~ \$24.46/mo on-demand, ~ \$15.41/mo 1-yr CUD).
- **Untested Until Execution:** Whether any minor "Gramps" footer/login text remains on the live white-labeled V2 UI; exact Gemini model string/behavior on the live container; Mom's Mac available free disk space and "Optimize Mac Storage" state (verified in April).
- **Deferred to Version 2:** Multi-tree UX choice (separate logins vs. merge vs. unified custom front-end), optional custom domain (`michaelslore.com`), and optional self-hosted Immich on the UGREEN NAS.

---

## 9. Dated Decisions

- **2026-12-07:** Scaffolded `grantbuildswithai-creator/genealogy-setup` (public GitHub repo) and `G:\My Drive\Antigravity\genealogy-setup` before drafting the technical blueprint.
- **2026-12-07:** Drafted 4-phase, 3-layer architecture separating the open-format **Forever Vault** from the **Living Family Hub** and **AI Layer**, and selected **RootsMagic TreeShare** over Ancestry's native GEDCOM export because Ancestry GEDCOM omits attached media/records. Budget cap set at \$100/month.
- **2026-12-07:** Named the family hub and public project brand **Michael's Lore** (approved for use in this public repository). Confirmed keeping **Gramps Web** strictly as the hidden under-the-hood open-source engine, white-labeled as **Michael's Lore** in Phase 2.
- **2026-12-07:** Incorporated baseline scale and hardware specs (2 Ancestry trees with 200+ people each and 1,000+ media items; thousands of labeled iCloud photos with working 2FA; planned UGREEN ≥ 12 TB NAS; existing DigitalOcean 4 GB RAM / 30 GB VM) and prioritized `osxphotos` + `exiftool` on a synced Mac to preserve photo labels.
- **2026-12-07:** Verified first local `.ged` export has 4,121 people, 1,401 families, 816 sources, and 3,550 media objects with all 1,024 `FILE` tags blank. Verified on `rootsmagic.com` that free **RootsMagic Essentials (\$0)** supports initial one-time Ancestry tree + media download (paid ~\$39.95 only needed for ongoing 2-way TreeShare sync); updated Checkpoint 1 to try free RootsMagic Essentials first (two separate local `.rmtree` files, one open at a time — no second RootsMagic account needed).
- **2026-12-07:** Completed `/grill-me` architecture review and updated blueprint to **v2.0**:
  - Split roadmap into **Version 1 / Checkpoint 1** (extract both Ancestry trees separately -> Local PC + Google Drive, then pause), **Checkpoint 1.5** (early-April Mom's Mac `osxphotos` export onto a 1–2 TB portable SSD), and **Version 2** (Google Cloud Compute Engine + GCS + Google Gemini AI + UGREEN ≥ 12 TB NAS local mirror).
  - Confirmed V2 user roles (1–2 trusted editors, mostly family readers), approval for Google Cloud hosting and cloud AI (Gemini), and building both a ready-made family hub and custom interactive experiences on top of the open API/Vault.
- **2026-12-07:** Verified anonymous `.ged` baseline across both Ancestry trees (Tree 1: 2,887 people, 981 families, 705 sources, 3,182 media objects, 1,024/1,024 empty `FILE` tags; Tree 2: 4,121 people, 1,401 families, 816 sources, 3,550 media objects, 1,239/1,239 empty `FILE` tags; combined 7,008 people, 6,732 media objects, 2,263/2,263 empty `FILE` tags). Selected `D:\Genealogy-Vault\staging\` for local `.rmtree`/media staging and approved committing/pushing `DESIGN-PLAN.md` v2.0 and starting Checkpoint 1 with free RootsMagic 11 (Essentials mode) while keeping V1.5 and V2 steps open for future re-examination.
- **2026-12-07 (Checkpoint 1 Complete):** Free RootsMagic 11 Essentials (\$0) extracted both Ancestry trees + 10,998 media files (`9.01 GiB` raw). Built `scripts/vault_verify.py` and proved bit-for-bit `D:`/`G:` staging parity (`11,000 / 11,000`, catching 22 cloud-trimmed filenames). Normalized both trees via Gramps Desktop (`v6.0.8`) into `D:\Genealogy-Vault\vault-v1\` (`tree-1.gpkg` 5,145.61 MB with 6,113 bundled media; `tree-2.gpkg` 3,875.33 MB with 4,881 bundled media; plus `.gramps`, `.ged`, `README-FOR-FAMILY.txt`, `SHA256SUMS.txt`), mirrored to `G:\My Drive\Antigravity\genealogy-setup\vault-v1\` with strict `0`-error parity (`7 / 7` files, `9,064.56 MB`), and passed a clean-slate Gramps restore test directly from Google Drive (`4,121` + `2,887` = `7,008` people; `6,113` + `4,881` = `10,994` media files, `0` zero-byte files).
- **2026-12-07:** Paused building at Checkpoint 1 and added **Checkpoint 1.5B (Evernote Notes & Audio Recordings)** to preserve family audio recordings/notes from an Evernote account once Mom arranges login access (`.enex` + raw audio files -> `D:\` + Google Drive + `SHA256SUMS.txt`, with optional Gemini transcription in Version 2).
- **2026-12-13:** Approved building the **Genealogy Intelligence** track (`.gramps` -> BigQuery + Vertex AI Gemini) directly inside `genealogy-setup` (keeping all code/SQL generic and public-safe, and all family exports/config strictly gitignored) backed by the newly created Google Cloud project named `genealogy`. Uses deterministic XML parsing with multi-tree `tree_id` support, a separate `place_normalizations` table (so tree reloads never wipe Gemini enrichments), an `event_refs` bridge table, and pedigree-collapse-safe `WITH RECURSIVE` direct-ancestor views.
- **2026-12-13:** Decided to keep side-project specs in their own files under `specs/`, linked from § 10 instead of written into this plan. First spec: [`specs/family-presentation.md`](specs/family-presentation.md), a one-off family history presentation (draft, awaiting approval).
- **2026-12-14:** Built, verified locally in Docker, and deployed **"Ask Michael's Lore"** (`apps/lore-explorer/`, spec in [`specs/lore-explorer.md`](specs/lore-explorer.md)) live to Google Cloud Run (`us-central1`, Always Free tier, `max-instances=2`, least-privilege `lore-explorer-sa`, \$15/mo GCP billing alert): shared family passcode & session key in Secret Manager, deceased-only default toggle, Fast (`gemini-4-hydrogen`) / Deep Research (`gemini-4-neon`) allow-listed model switcher, 431 EXIF-corrected direct-ancestor web JPEGs (`74.5 MB`) in private GCS + `media_refs`/`v_person_media`/`media_cloud_assets` in BigQuery, Vertex AI Gemini chat & Vision, Plotly.js charts/maps, and in-app slideshow + downloadable `.pptx` export.

---

## 10. Related Specs

Each side project gets its own spec file in `specs/` with its own goal, steps, costs, risks and pass/fail test. This plan only links to them. Like everything in this public repo, specs hold no names or personal details; private working content goes in `local-private/` or the Google Drive folder.

| Spec | What it is | Status |
| :--- | :--- | :--- |
| [`specs/family-presentation.md`](specs/family-presentation.md) | One-off family history presentation for the next generation, published as a private web slideshow | v0.3 built and published privately; waiting on builder review (2026-12-13) |
| [`specs/lore-explorer.md`](specs/lore-explorer.md) | **"Ask Michael's Lore"** — private multimodal family genealogy web app on Cloud Run (Vertex AI Gemini + BigQuery + private GCS media + Plotly + `.pptx`) | v1.0 live on Cloud Run (`us-central1`), all automated + live HTTPS smoke checks passed (2026-12-14) |
