# AGENTS.md — genealogy-setup

> Single source of truth for AI coding agents and contributors working in this repository.

## Project Overview
- **Status:** Scaffolded (project goal and technical design are TBD before any build begins).
- **Purpose:** To be defined in `DESIGN-PLAN.md` and summarized here once approved.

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
- `.gitignore` — Prevents secrets, private genealogy files, OS metadata, and temporary build artifacts from being committed.

## How to Run
- TBD — Add setup, commands, and usage instructions here once tools/scripts are chosen in `DESIGN-PLAN.md`.

## Project Rules
- **Public Repo Privacy Rule:** This repository is **public**. Never commit living relatives' personal data (names, birthdates, addresses, IDs, certificates, or raw GEDCOM exports) or any secrets/API keys. Store any local private working files inside `local-private/` (which is gitignored) or outside this repository.
- **Plan Before Building:** Update `DESIGN-PLAN.md` with the goal, steps, tools/costs, risks, and pass/fail test criteria, and get user approval before writing build code.
- **Record Dated Decisions:** Log important decisions with the date in `AGENTS.md` or `DESIGN-PLAN.md`, not only in chat.
- **Session Handoff:** Update `HANDOFF.md` at the end of a work session with what was completed, current state, and exact next steps.

## Decisions Log
- **2026-12-07:** Created `genealogy-setup` as a **public** GitHub repository under `grantbuildswithai-creator` with a matching Google Drive folder at `G:\My Drive\Antigravity\genealogy-setup`. Chose to scaffold the starter structure first before defining the project goal and technical blueprint.
