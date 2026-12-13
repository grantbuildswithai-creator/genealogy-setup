# Spec — Family History Presentation (one-off)

> **Status:** v0.3 (2026-12-13). **Built and published privately** (16 slides, Claude Slides artifact). A standalone copy is in this repo (`family-presentation/michaels-lore.html`, public by the builder's choice, see § 3). Waiting on the builder: sensitive-content review, phone/laptop check, and final approval.
> **Linked from:** [`DESIGN-PLAN.md`](../DESIGN-PLAN.md) (§ 10 Related Specs)

---

## 1. Goal

Make a **one-off presentation for the next generation of the family**, published as a web page, that tells where they come from. It should draw on the verified tree data in BigQuery and the photos/documents in the Forever Vault. Every fact on screen should be traceable to a source.

## 2. Audience & Setting

- **Audience:** the children of the root person and of his brother (cousins).
- **Ancestry covered:** the ancestors the cousins share, through their fathers: both sides of the fathers' parents. Each child's mother's family is out of scope.
- **Tone:** written for kids (assumed roughly ages 8–14):
  - short sentences;
  - "your 5x-great-grandfather" style relationships;
  - stories over statistics.
- **How it's seen:** a web slideshow the kids can click through on their own, which the builder can also present live.
- **Size:** about 14–16 slides, with speaker notes.

## 3. Privacy Rules (this repo is PUBLIC; the deck is a web page)

- **This spec holds no names, dates, places or stories of any person.** It covers structure, process and aggregate counts only.
- **Private working files:**
  - Research output, the fact sheet and the deck's source files go in `local-private/presentation/` (gitignored).
  - The published deck lives as a private Claude artifact.
- **Children:** not named, not pictured, and no birthdates. The deck says "you".
- **Living adults (the fathers and their parents):** first names only. No birth dates, birthplaces, addresses or photos.
- **Deceased ancestors:** names, years, places, records and photos are fine.
- **Publishing:**
  - The deck is created **private to the builder**. The builder decides who gets the link, in claude.ai's Share menu.
  - Recommended: share only with the family, never as a public listing.
  - **Known exposure:** the grandmother's maiden name appears as a family surname, and it is a common security-question answer. This is one more reason to keep the link family-only.
- **Exception (builder's decision, 2026-12-13):** the finished deck is also committed to this public repo as one standalone file, `family-presentation/michaels-lore.html`, so the builder can open it on another computer. It contains deceased ancestors' names, dates, places and photos; living adults by first name only; no children. The builder accepted that the grandmother's maiden name is then public. This is the **only** deck file allowed in the repo: the fact sheet, research output, photo copies and source files stay in `local-private/presentation/`, and `AGENTS.md`'s privacy rule still applies to everything else.

## 4. What the Data Can Support (verified 2026-12-13, aggregate counts only)

Source: BigQuery dataset `genealogy`, view **`v_direct_ancestors_merged`** (both trees combined, see § 7 step 2) and the base tables.

**Direct line (counted from the root person; add 1 generation for the children):**

- 639 ancestors.
- 14 generations back from the root person, so 15 from the children.
- Earliest birth 1524; 274 distinct surnames.
- Grandfather's side 281, grandmother's side 361.
- **Completeness by generation (found / possible):**

  | Gen | Found | Possible |
  | ---: | ---: | ---: |
  | 1 | 2 | 2 |
  | 2 | 4 | 4 |
  | 3 | 8 | 8 |
  | 4 | 16 | 16 |
  | 5 | 32 | 32 |
  | 6 | 52 | 64 |
  | 7 | 74 | 128 |
  | 8 | 89 | 256 |
  | 9 | 78 | 512 |
  | 10 | 79 | 1,024 |
  | 11 | 84 | 2,048 |
  | 12 | 60 | 4,096 |
  | 13 | 45 | 8,192 |
  | 14 | 15 | 16,384 |

- **Birth country (both sides):**

  | Country | Ancestors |
  | :--- | ---: |
  | US | 296 |
  | UK | 144 |
  | Unknown | 123 |
  | Germany | 45 |
  | Ireland | 17 |
  | France | 6 |
  | Netherlands | 4 |
  | Poland | 2 |
  | Switzerland | 1 |

- **US birth states:** mostly colonial New England (Massachusetts 103, Connecticut 48, New Hampshire 42), then California (20).
- **Story-bearing events on direct ancestors:**
  - 87 arrivals, 29 departures (many with ship names), 21 military, 8 naturalizations, 30 probate.
  - Newspaper items: obituaries and wedding announcements.
- **Notes:** the 241 long "GEDCOM import" notes are **mostly Gramps import logs**, not written stories. Still useful, because they list attached records: census pages, passenger lists, yearbooks, and lineage-society applications (Mayflower descendants, Sons of the American Revolution). Those records back up famous-ancestor claims. The written story text lives in **event descriptions**.

**Known gaps:**

1. ~~Half the family missing from the direct line~~ **Fixed 2026-12-13** (§ 7 step 2).
2. **Photos aren't linked to people in BigQuery.** The `media` table has no person links. Photo-to-person links come from the `.gramps` XML (`objref` on each person). Image files are copied from the vault or staging; copies only, the vault is never modified.
3. **Unknown places:** 123 ancestors have no known birth country.
4. **Unverified claims:** Ancestry trees often include unverified hints. Claims about famous events or ships go on a slide only if they are backed by an attached record or are well-documented general history, and each one is labeled that way in the fact sheet.
5. **Duplicate records:** a few ancestors appear more than once at the same spot in tree-2. The merged view counts them once.

## 5. Storyline (outline approved 2026-12-13; adapted for kids)

| # | Slide | Content |
| :--- | :--- | :--- |
| 1 | **Title** | "Michael's Lore: Where You Come From" |
| 2 | **You are here** | Fan chart: you → your dad → grandparents → great-grandparents → beyond. Both sides, shared by all the cousins |
| 3 | **By the numbers** | Ancestors found, generations, about 500 years, photos and documents saved |
| 4 | **Where they were born** | Map of birth countries, plus the top US states |
| 5 | **The crossings** | Timeline of ocean crossings, by era: 1620 → 1630s → 1700s → 1800s |
| 6 | **Our surnames** | Top surnames on each grandparent's side |
| 7–11 | **Ancestor spotlights** | One per era, balanced across both sides: a 1620 voyage, the Revolution, the Gold Rush (two slides), and an 1880s ocean crossing |
| 12 | **Fun facts** | Short sourced surprises from both sides |
| 13 | **Mysteries** | Where the trail ends: "Can you help?" |
| 14 | **How we saved it** | The family owns open copies, backed up in two places |
| 15 | **What's next** | Photos, recordings, asking grandparents questions |

**As built (2026-12-13): 16 slides.** Changes from the outline above:

- Added **"Meet your great-grandparents"** (one photo card per great-grandparent) after "You are here".
- "You are here" is an **upside-down family tree** (you at the bottom, four rows up) instead of a fan chart: easier to label at kid-readable sizes.
- "Where they were born" is a **bubble map by region** (bubble size = number of ancestors), because the tree has no map coordinates.
- Birthplace counts on screen **leave out living people** (so the US shows 294, not 296).
- Spotlights: 1620 voyage and Revolution (grandmother's side), Gold Rush and a postmaster family (grandfather's side), 1880 crossing (grandmother's side). Fun facts are three per side.
- Look: warm parchment and ink-navy, orange for the grandfather's side and blue for the grandmother's side (always labeled in words too). Fonts: Fraunces, Nunito, Caveat (Google Fonts, free).

**Design principles:**

- One idea per slide.
- Big type (body text at least 28 px on the 1920 px slide canvas).
- High contrast; real records over clip art.
- Plain words.
- Speaker notes on every slide.

## 6. Format & Tools (decided 2026-12-13)

- **Format:** a web slideshow made with Claude's **Slides artifact type**.
  - Created private, and the builder shares the link.
  - Viewers can page through it, present it, or download it as PDF/PowerPoint.
  - **\$0.** No hosting, no domain.
- **Supporting tools (all free):**
  - BigQuery queries (`scripts/query_bq.py`, plus private research scripts).
  - Hand-drawn SVG charts and maps inside the slides.
  - Image copies from the vault/staging media.
- **Not chosen:** Google Slides, PowerPoint, Canva/Adobe, and a custom domain. A custom domain would cost about \$12/yr; ask first if it's ever wanted.

## 7. Build Steps

1. ~~Lock decisions~~ **Done 2026-12-13**: kids audience, published web slideshow.
2. ~~Combined direct line~~ **Done 2026-12-13, PASS.**
   - `scripts/deploy_views.py` now takes one root per tree (`ROOT_PERSONS` in `.env`).
   - It deploys `v_direct_ancestors_merged`, which matches the same real person across trees by their **position in the pedigree** (lineage path), not by name. The trees spell some names differently (maiden vs. married name).
   - Result: generations 2–5 are complete (4/4, 8/8, 16/16, 32/32). The direct line grew from 286 (tree-1 only) to 639 ancestors.
3. ~~Spotlights~~ **Done 2026-12-13:** five spotlights, balanced across both sides. The builder can swap any of them at review.
4. ~~Private fact sheet~~ **Done 2026-12-13:** `local-private/presentation/fact-sheet.md`, with each fact's source and the known discrepancies between records.
5. **Sensitive-content review (builder): OPEN.** Living people; painful history; anything family may disagree about. (One known painful event was deliberately left out.)
6. ~~Visuals~~ **Done 2026-12-13:** family tree, bubble map, crossings timeline, surname bars, 13 photos and documents (web-size copies; the vault is untouched).
7. ~~Build the deck~~ **Done 2026-12-13:** 16 slides with speaker notes, published privately. Previewed at full size before handover; four layout fixes made (overlapping photo captions, one style clash).
8. **Review with the builder, then revise: OPEN.**
9. **Check it on a phone/tablet and a laptop: OPEN** (needs the builder signed in to claude.ai).
10. **Save and record:** `HANDOFF.md` and this spec updated 2026-12-13. The builder shares the link when ready.

## 8. Costs

**Expected: \$0.**

- BigQuery reads are a few MB per query, inside the free tier (1 TB/month).
- The Slides artifact and the Python scripts are free.
- No Gemini/Vertex calls are planned; ask first if one becomes useful.

## 9. Risks & Mitigations

1. **Wrong facts from unverified hints.** Everything on screen goes in the fact sheet with its source. Famous claims need an attached record or well-known history; otherwise they're worded as "our family tree records…".
2. **One side of the family left out.** Use the merged direct line, and balance spotlights across both sides.
3. **Living-person privacy on a web page.** Follow § 3. Children are never named or pictured.
4. **Upsetting surprises in old records.** The sensitive-content review (step 5) comes before any family member sees the deck.
5. **Too much for kids.** One idea per slide, stories over numbers, relationships spelled out ("your 6x-great-grandfather").
6. **Unlabeled or poor-quality photos.** Use only photos whose link to a person comes from the tree.
7. **Private content leaking into the public repo.** Private files stay in gitignored paths. Before any commit, check `git status` and search the changes for names.

## 10. Definition of Done & Test (written before testing)

**PASS when all are true:**

- [x] **Outline:** the deck follows § 5 (16 slides, changes listed under "As built"), each with speaker notes. *PASS 2026-12-13.*
- [x] **Fact check:** 10 on-screen facts checked against BigQuery and the Gramps event records: **10/10 match** (direct-line count, earliest birth, birthplace counts, Mayflower passengers in the line, and six dated events across both sides). *PASS 2026-12-13.*
- [x] **Both sides represented:** the family tree shows both grandparents' lines; spotlights are 3 + 2, fun facts 3 + 3, great-grandparents 2 + 2. *PASS 2026-12-13.*
- [x] **Privacy:** *PASS 2026-12-13 (automated scan of every slide for living people's full names, birth years and birthplaces: 0 hits).*
  - 0 children named or pictured;
  - 0 birthdates, birthplaces or photos of living people;
  - living adults by first name only.
- [ ] Sensitive-content review done and signed off by the builder. *OPEN.*
- [ ] **Readable:** no text under 28 px on the slide canvas (*PASS: smallest size in the deck is 28 px*); checked on a laptop and a phone (*OPEN: builder*).
- [x] **Published privately:** the deck is a private claude.ai artifact (read access: owner only); the builder controls sharing. The link is kept in `local-private/presentation/README.md`, not in this public repo. *PASS 2026-12-13.*
- [x] **Repo stays clean:** the fact sheet, research output, photo copies and source files are in gitignored `local-private/presentation/`. The one public deck file is the approved exception in § 3. *PASS, with one warning:* an unrelated untracked `presentation/index.html` at the repo root holds family names and is not gitignored (see `HANDOFF.md`). It was **not** committed.
- [ ] Builder approves the final deck. *OPEN.*

**FAIL if any of these happen:**

- Any fact fails the spot-check.
- A child is identifiable.
- Any living-person detail appears beyond first names.
- Any private content is committed to the repo.

## 11. Open Decisions

- None blocking. The spotlight picks can be swapped at review (step 8).

## 12. Dated Decisions

- **2026-12-13:** The presentation is a one-off for family. Its spec lives in its own file (`specs/family-presentation.md`), separate from `DESIGN-PLAN.md`, which links to it.
- **2026-12-13:** Outline approved. The audience is the next generation (the cousins), and the deck is published as a web slideshow, a private Claude Slides artifact shared by the builder. The direct line now combines both trees (`v_direct_ancestors_merged`). Children are never named or pictured on the web page.
- **2026-12-13:** Built and published privately as a 16-slide deck (Claude). As-built changes from the outline: added a great-grandparents slide, used an upside-down family tree instead of a fan chart, a bubble map by region instead of a geographic map, and birthplace counts without living people. Where records disagree (two birth years), the slide says so and makes it a "mystery" for the kids instead of picking one.
- **2026-12-13:** The builder decided the deck can be public on GitHub, so he can run it on his desktop. Claude built a standalone HTML version (photos embedded; arrow keys, click or swipe to move; F = full screen; N = speaker notes; fonts from Google Fonts with offline fallbacks) and committed only that file, as `family-presentation/michaels-lore.html` (see § 3 Exception). Its build script stays private in `local-private/presentation/scripts/build_standalone.py`. The Claude artifact stays private.
