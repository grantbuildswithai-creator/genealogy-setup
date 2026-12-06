# DESIGN-PLAN.md — genealogy-setup

> **Status:** Draft — Pending Project Goal (do not build until filled in and approved)

## 1. Goal
- **TBD:** Define what `genealogy-setup` will accomplish and who it is for.

## 2. Scope
- **In Scope:** TBD
- **Out of Scope:** Storing or publishing private living-family personally identifiable information (PII) or account credentials in this public repository.

## 3. Planned Steps
- **TBD:** Outline ordered implementation steps once the goal is defined.

## 4. Tools, Accounts & Costs
- **Free / Existing Setup:**
  - Local Git (`c:\Users\user\Antigravity\genealogy-setup`)
  - Public GitHub repository (`grantbuildswithai-creator/genealogy-setup`)
  - Google Drive folder (`G:\My Drive\Antigravity\genealogy-setup`)
- **Additional Tools / Costs:** TBD

## 5. Risks & Mitigations
- **Risk 1 — Accidental public exposure of private family data or credentials:**
  - *Mitigation:* `.gitignore` blocks `.env*`, key/credential files, `local-private/`, `private/`, and `*.ged`/`*.gedcom` files; review `git status` and diffs before every commit and push.

## 6. Definition of Done & Test Criteria
- **TBD:** Write explicit verification steps and pass/fail criteria *before* building or testing.

## 7. Dated Decisions
- **2026-12-07:** Scaffolded repository and Google Drive folder first; project goal and technical blueprint remain pending user input.
