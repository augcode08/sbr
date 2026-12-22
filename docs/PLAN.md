# SBR (Scout–Build–Reach) — Implementation Plan

**Version:** 1.0 **Date:** 22 December 2026 **Source:** Handwritten notes "Scrap\_Build\_Reach" (4 pages) **Execution method:** Vibe coding in Google Antigravity, model **Gemini 4 Hydrogen**, thinking level **Medium** **Owner:** Augmencord Research Studio

---

## 0\. How to use this document

1. Read Sections 1–4 once before writing any code.  
2. Create the repository and the context files in Phase 0 (Section 5.P0).  
3. For **every** phase: open a **new** Antigravity conversation, paste the **Session Opener** (Section 4.4), then paste the phase prompt from Section 5\. When the phase is done, paste the **Session Closer** (Section 4.4) and wait for the model to update the status files.  
4. Never run two phases in one conversation. Never skip an acceptance check.  
5. Only move to the next phase when every acceptance criterion of the current phase is ticked in `docs/STATUS.md`.

---

## 1\. What we are building

### 1.1 Interpretation of the notes

The notes describe three connected subsystems that form one pipeline. The notes are short, so some wording has been interpreted. Where the notes are unclear, the item is listed as a decision in Section 1.4.

| Subsystem | What the notes say | Interpreted deliverable |
| :---- | :---- | :---- |
| **Scraper** (Research) | Stage 1 requirement filter (geo location, type of business). Stage 2 legal scraping by business type, Indian businesses first. Stage 3 save to a database in structured form. Stage 4 type filter and name filter connected to the DB, with an EXTRACT button. Stage 5 EXTRACT triggers research on parallel, well-developed, profitable competitors. Stage 6 PDF for the builder containing scraper findings and extractor research. Analysis of raw text, raw images and online presence into the content of the business. | A web operator console plus a backend pipeline that collects public information about a business, turns it into a structured profile, stores it, lets an operator filter it, and produces a competitor research PDF. |
| **Builder** (Development) | Non-AI UI/UX first: new designs, human-centric colours and phrases, minimalistic but problem-solving and modular, futuristic enough for later integration. Stage 2 coding in MERN or Python, modular, no unwanted code. Stage 3 testing for every stack (frontend, backend, DB, connectivity, Git CI/CD, hosting). Stage 4 AI integration only where it solves a real problem, no overhyped AI. Zero-cost, suit-and-tech constraint. | A generator that creates a ready-to-show website (demo product) for each scraped business from a profile, deployed on free-tier hosting, with a tested codebase on GitHub. |
| **Associate** (Client reach-out) | Scraper data is saved in the database. From the DB, get name, email and WhatsApp (if available). Developed product is hosted on Render and Vercel, codebase on GitHub. Mail integration: unique ID with name, a GET CHECKOUT button, and an email body containing the developed product and a reach-out script. The unique ID for a business is fixed at scrape time and never changes. | An outreach module that composes personalised emails with the business's unique demo link and checkout link, queues them for human approval, sends them, and tracks the funnel. |

### 1.2 End-to-end flow

```
[Operator sets Geo + Type]
        │
        ▼
Stage 1–2  Requirement filter → legal source check → public-source capture
        │   (text, images, online presence) with provenance
        ▼
Analysis   LLM structures raw captures into a Business Profile (JSON, validated)
        │
        ▼
Stage 3    Save: business + unique_id (fixed forever) + profile + contacts
        │
        ▼
Stage 4–5  Operator filters by Type / Name → EXTRACT
        │   → competitor research job (parallel) → Stage 6 PDF report
        ▼
Builder    Profile → template → demo site at /s/{unique_id} → tests → deploy
        │
        ▼
Associate  Contacts (business-level first) → compliance gate → email draft
        │   → HUMAN APPROVAL → send → opt-out handling → funnel events
        ▼
Checkout   GET CHECKOUT → payment link tied to unique_id
```

### 1.3 What "done" means for the whole system (MVP)

- An operator can enter Geo \+ Type, run the pipeline on one real query, see structured business profiles, extract competitor research, and get a PDF.  
- Each business gets one demo site at `/s/{unique_id}` that passes the test suite and renders on mobile and desktop.  
- An outreach email can be generated, reviewed, approved, sent to a test inbox, and opted out of, with every record logged.  
- Every collected record shows its source URL and fetch time.  
- No code path sends a message without a recorded human approval.

### 1.4 Decisions needed (record each in `docs/DECISIONS.md`)

These are not blockers for Phases 0–4. They **are** blockers before Phase 11 (contacts) and Phase 12 (sending).

| ID | Question | Recommended default for MVP |
| :---- | :---- | :---- |
| D1 | What is sold at GET CHECKOUT, at what price, through which gateway? | One fixed "website \+ hosting" package priced in INR. Razorpay Payment Links (common in India, link per order). |
| D2 | Which contact channels are allowed in MVP? | Business-level addresses (info@, contact form) only. No personal emails, no WhatsApp, no phone calls until counsel reviews. |
| D3 | Is the demo site an unsolicited pitch? Who approves it before it is public? | Demo is public only at its unique URL and stays `draft` until a human marks it `reviewed`. Images and logos are never reused from the source (see Section 2). |
| D4 | Who approves each outbound email? | A human, every time, in MVP. Auto-send is disabled and cannot be switched on in this version. |
| D5 | Which business type is the first vertical? | One type only (for example, CA firms). Your notes and memory list CA firms, clinics and software founders as candidate segments; pick one to start. |
| D6 | Free-tier hosting terms | Vercel Hobby and Render free are intended for personal or non-commercial use. Before the first client email goes out, move hosting to a paid tier, or confirm the terms with the provider. |
| D7 | Search API for competitor research | Pick a search API that offers a free tier and allows the intended use. Check its terms before Phase 6\. |

---

## 2\. Legal and compliance guardrails

These are **hard requirements built into code**, not policies to remember. They are enforced by the compliance module (Phase 2\) and tested in CI. This section is engineering guidance, not legal advice. Have an Indian lawyer review the final outreach process before the first real email is sent.

### 2.1 Sourcing

- **Allowed sources** are kept in a registry table (`source`) with a status field. Only `allowed` sources can be fetched. Starting list for review: MCA21 public company data, GST public search, Udyam registry, the business's own public website, and directories only where their terms allow it.  
- **Blocked by default:** LinkedIn, Instagram, Facebook, any site requiring login, any CAPTCHA bypass, any paywalled content.  
- **robots.txt** is fetched and obeyed for every domain. A disallowed path is logged and skipped.  
- **Rate limit:** default 1 request per domain every 5 seconds, with exponential backoff on 429 and 5xx responses.  
- **Identifiable User-Agent** that includes a contact URL or email.  
- **Provenance on every record:** `source_url`, `fetched_at`, `method`, and a content hash.  
- **Maps and places data:** if Google Places is used, follow its terms on caching and storage. Store only what the terms allow, and refresh or delete as required.

### 2.2 Personal data (Digital Personal Data Protection Act, 2023 and DPDP Rules, 2025\)

- Founders' names, personal emails, and personal phone numbers are **personal data**. Company-level data (business name, address, business email, GST number) is generally not personal data, but mixed records need care.  
- The Act's exemption for data made public by the individual is narrow. Do not assume a scraped personal email is covered by it.  
- The Act does not contain a general "legitimate interest" ground for processing as the GDPR does. Processing needs consent or a specified legitimate use. Plan for consent-based outreach to individuals.  
- The core obligations (notice, consent, rights handling, penalties) are scheduled to take effect around **May 2027**. Build to that standard now, because the outreach module is the most exposed part of the system.  
- Data minimisation: collect only what a phase needs. Keep raw captures for a fixed retention period (default 90 days, set in `docs/DECISIONS.md`) and then delete them. Profiles and contacts stay until the business opts out or is deleted.  
- Each record has a `basis` field (for example `public_business_listing`, `consent_given`, `none`). Contacts with basis `none` cannot be used in outreach.

### 2.3 Outreach channels

- **Email:** every message shows the sender's identity and postal address, has a one-click opt-out link, and checks the suppression list before sending. Opt-outs are honoured immediately and permanently.  
- **WhatsApp:** only to numbers that have opted in. WhatsApp Business policies prohibit unsolicited marketing messages. Not in MVP.  
- **Phone calls and SMS:** Indian telecom rules (TRAI, including the DND registry for commercial communications) apply. Not in MVP.

### 2.4 Content and copyright

- The builder **never reuses** a business's photos, logos, copy, or proprietary text. It generates original layouts and uses only the business's factual details (name, services, location, contact details that the business has published).  
- A logo is used only if the business supplies it, or a neutral placeholder is shown.  
- Every generated site carries a visible "Demo prepared for \[Business Name\] — not affiliated with the business" line in the footer.

### 2.5 Operator rules

- Every send requires a recorded human approval (`approved_by`, `approved_at`).  
- A global kill switch in configuration stops all sending.  
- A deletion request (from a business or individual) removes the business's records and adds the contact to the suppression list.

---

## 3\. Architecture (zero-cost MVP)

### 3.1 Components

| Layer | Choice | Why | Free-tier note |
| :---- | :---- | :---- | :---- |
| Backend API and workers | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 | Scraping, LLM and data work are simplest in Python. Strong typing for validation. | Render free web service (sleeps when idle). |
| Database | PostgreSQL 16 | Relational data, JSONB for profiles, unique constraints for IDs. | Local Docker for development. Neon or Supabase free tier for hosted. |
| Job queue | `jobs` table with `SELECT … FOR UPDATE SKIP LOCKED` | No Redis cost, easy to inspect and test. | None needed. |
| Scraping | httpx, selectolax, Playwright (only where JavaScript rendering is required), Pillow, imagehash | Lightweight by default, browser only when needed. | None. |
| LLM | Gemini API via a provider interface, JSON-schema output, Pydantic validation | Single provider behind an interface so it can be swapped. | Check current free-tier limits before relying on them. |
| Operator console | React, Vite, Tailwind, TanStack Table | Fast to build, filter-heavy UI. | Vercel Hobby (see D6). |
| Demo site generator and showcase | Template components in React, rendered by a single showcase app at `/s/[unique_id]` | One deployment serves every demo site. Avoids one project per business, which would exhaust free limits. | Vercel (see D6). |
| Email | Provider interface, first adapter Brevo or Resend | Free tier is enough for early tests. | Check current daily limits. |
| Payments | Razorpay Payment Links (decision D1) | Common in India, one link per order. | Pay-per-transaction fees. |
| CI/CD | GitHub Actions: lint, type-check, tests, build, deploy hooks | Free for public repos and within free minutes for private ones. | Check minute limits. |
| Secrets | `.env` locally, platform environment variables in production | Never committed. | None. |

### 3.2 Repository layout

```
sbr/
├── AGENTS.md                      # Rules the AI agent follows (Section 4.3)
├── docs/
│   ├── PLAN.md                    # This document (stable)
│   ├── STATUS.md                  # Phase checklist, updated every session
│   ├── DECISIONS.md               # Decision log (D1–D7 and later)
│   └── HANDOFF.md                 # Summary of the last session (overwritten each time)
├── apps/
│   ├── api/                       # FastAPI backend
│   │   ├── app/
│   │   │   ├── core/              # config, logging, errors
│   │   │   ├── compliance/        # source_registry, robots, rate_limit, suppression, basis
│   │   │   ├── filters/           # requirement filter (geo, type)
│   │   │   ├── scraper/           # fetchers/, extractors/, pipeline.py
│   │   │   ├── analysis/          # llm_client.py, schemas.py, profile_builder.py
│   │   │   ├── store/             # models.py, repositories.py, alembic/
│   │   │   ├── research/          # competitors.py, pdf_report.py
│   │   │   ├── sites/             # site generation jobs and records
│   │   │   ├── contacts/          # contact extraction and classification
│   │   │   ├── outreach/          # templates.py, queue.py, sender.py, optout.py, tracking.py
│   │   │   └── jobs/              # worker.py (DB-backed)
│   │   └── tests/
│   │       ├── fixtures/          # recorded HTML and images; no live network in CI
│   │       └── …
│   ├── web/                       # Operator console (React + Vite)
│   └── showcase/                  # Demo site renderer at /s/[unique_id]
├── packages/
│   └── site-templates/            # Design tokens, section components (non-AI)
├── infra/
│   ├── docker-compose.yml         # PostgreSQL for local development
│   ├── render.yaml
│   └── vercel.json
└── .github/workflows/ci.yml
```

### 3.3 Core data model

| Table | Key fields | Notes |
| :---- | :---- | :---- |
| `business` | `id`, **`unique_id`** (unique, immutable), `name`, `business_type`, `city`, `state`, `website`, `created_at` | `unique_id` format `SBR-` \+ 8 characters from a base32 alphabet. Set once. A DB trigger or constraint blocks updates to it. |
| `requirement_query` | `id`, `geo`, `business_type`, `created_at` | Each operator query, for reproducibility. |
| `source` | `id`, `domain`, `kind`, `status` (`allowed`/`blocked`), `rate_limit_seconds`, `notes` | Registry from Section 2.1. |
| `raw_capture` | `id`, `business_id`, `source_id`, `url`, `kind` (`text`/`image`), `content_ref`, `content_hash`, `fetched_at`, `method`, `retain_until` | Raw content is deleted after `retain_until`. |
| `business_profile` | `id`, `business_id`, `version`, `data` (JSONB), `model_name`, `created_at` | Versioned. Validated against a Pydantic schema before saving. |
| `contact` | `id`, `business_id`, `channel` (`email`/`phone`/`whatsapp`), `value`, `is_personal`, `basis`, `source_url` | Unique per (business, channel, value). |
| `suppression` | `id`, `value_hash`, `reason`, `added_at` | Checked before every send. Stores a hash, not the raw value. |
| `competitor_research` | `id`, `business_id`, `query_id`, `result` (JSONB), `created_at` | Output of Stage 5\. |
| `research_report` | `id`, `business_id`, `pdf_path`, `created_at` | Output of Stage 6\. |
| `site` | `business_id` (PK), `unique_id` (FK), `profile_version`, `template_id`, `status` (`draft`/`reviewed`/`live`), `url` | `draft` until human review. |
| `outreach_message` | `id`, `business_id`, `contact_id`, `channel`, `subject`, `body`, `status` (`draft`/`approved`/`sent`/`failed`/`opted_out`), `approved_by`, `approved_at`, `sent_at` | Cannot move to `sent` without `approved_by`. |
| `checkout_link` | `unique_id` (PK), `provider`, `provider_link_id`, `amount_inr`, `status` | Created when D1 is settled. |
| `event` | `id`, `business_id`, `type`, `occurred_at`, `meta` (JSONB) | Funnel: scraped → profiled → site\_built → reviewed → emailed → opened → clicked → paid. |
| `job` | `id`, `type`, `payload` (JSONB), `status`, `attempts`, `run_after`, `locked_at`, `error` | DB-backed queue. |

### 3.4 Pipeline interfaces (contracts the phases must respect)

These are the seams between modules. Keep them stable so that a later phase does not rewrite an earlier one.

- `scraper.pipeline.run(query_id) -> list[RawCapture]`  
- `analysis.profile_builder.build(business_id) -> BusinessProfile` (Pydantic model)  
- `sites.generator.generate(business_id) -> SiteSpec` (JSON consumed by the showcase app)  
- `contacts.extract(business_id) -> list[Contact]` with `basis` filled  
- `outreach.queue.draft(business_id, contact_id) -> OutreachMessage` (status `draft`)  
- `outreach.sender.send(message_id, approver) -> None` (refuses without approval and without a non-suppressed contact)

---

## 4\. Antigravity setup and context management

### 4.1 IDE settings

| Setting | Value | Reason |
| :---- | :---- | :---- |
| Application | Google Antigravity desktop, latest release | The Antigravity model list and modes change often. Check the model picker before each new phase. |
| Model | **Gemini 4 Hydrogen** | Fast execution model for everyday coding and agentic tasks. Available on the free plan as well as paid plans. |
| Thinking level | **Medium** (model string `gemini-4-hydrogen-medium`) | Your chosen setting. Enough reasoning for multi-file work without slowing every turn. |
| Orchestrator | **Off** | Orchestrator pairs a planner with an executor. This plan uses a single executor so that behaviour is predictable. |
| Execution mode | **Auto** (agent asks before each move) for Phases 0–13 | Safer for files, migrations, and anything touching secrets or sending. |
| Turbo mode | **Only** for test-fix loops after acceptance tests are written, and **never** for phases 9, 11, 12, or 13 | Prevents unreviewed deploys, secret handling, and email sending. |
| Planning | Start every phase with the `/plan` command. Read the plan before approving it. | The model's plan is the first thing to check. Reject plans that touch more than the phase scope. |
| Conversation policy | **One conversation per phase** | Stops context from drifting. Old conversations are not reused. |
| Workspace | Open the `sbr/` folder as the workspace root | The agent sees only this project. |
| Rules file | `AGENTS.md` at repo root (Section 4.3). Also add it in Antigravity's rules settings if the IDE offers that option. | Rules are re-read in every session. Confirm the exact file path in Antigravity's documentation. |
| Browser agent | Do not use for scraping. Scraping is done by the code in `apps/api`. | Keeps the scraper testable and legally auditable. |
| Terminal auto-run | Allow: `pytest`, `ruff`, `mypy`, `npm test`, `npm run build`, `alembic` on the local database. Require review: package installs, file deletions, `git push`, any deploy command, any command with a secret in it. | Limits accidental damage. |
| Secrets | Keep `.env` out of the workspace the agent can read where possible. Use `.env.example` with placeholder values only. | Prevents keys ending up in prompts or commits. |

### 4.2 Why this setup keeps context

- **Stable knowledge lives in files, not in the chat.** `AGENTS.md` and `docs/PLAN.md` are read at the start of every session.  
- **Progress lives in `docs/STATUS.md`.** The next session starts from this file, not from memory of the last chat.  
- **Each phase is small.** Target at most eight changed files and one module boundary per phase.  
- **Interfaces are fixed (Section 3.4).** The agent does not need to re-read the whole codebase to know what it may call.  
- **Tests are the specification.** Acceptance tests are written before implementation. The agent can check its own work without a long explanation.  
- **Handoff at the end of every session.** The closer prompt forces a short summary into `docs/HANDOFF.md`.  
- **Git commit and tag per phase** (for example `p04-analysis-done`). Rolling back is cheap if a phase goes wrong.

### 4.3 `AGENTS.md` (copy into the repo root in Phase 0\)

```markdown
# AGENTS.md — rules for every session

## Project
SBR (Scout–Build–Reach): a pipeline that collects public information about Indian
businesses, structures it, builds a demo website per business, and drafts
human-approved outreach. Read docs/PLAN.md before any change.

## Before you start a session
1. Read docs/PLAN.md (the section for the current phase only, plus Sections 2 and 3).
2. Read docs/STATUS.md and docs/DECISIONS.md.
3. Read docs/HANDOFF.md.
4. Restate the phase goal and the acceptance criteria in three lines. Stop and ask
   if anything is unclear. Do not guess decisions D1–D7.

## Hard rules
- Work only on the current phase. Do not start the next phase.
- Keep changes to at most 8 files unless the phase explicitly allows more.
- Never call the live internet from tests. Use recorded fixtures in tests/fixtures.
- Never bypass robots.txt, rate limits, logins, or CAPTCHAs.
- Never scrape LinkedIn, Instagram, Facebook, or any login-only page.
- Never store raw personal emails or phone numbers without the `basis` field set.
- Never send an email, WhatsApp message, SMS, or call from code paths outside
  outreach/sender.py, and never without an approved outreach_message.
- Never reuse images, logos, or copyrighted copy from a source in generated sites.
- Never commit secrets. Use environment variables and update .env.example.
- Never change the unique_id of an existing business. It is permanent.
- Do not add dependencies without listing them in the phase report and why.
- No AI feature is added unless the phase says so and it has a measurable purpose.
- No dead code, no unused abstractions, no commented-out blocks.

## Code standards
- Python 3.12, type hints everywhere, Pydantic v2 models at boundaries,
  ruff + mypy clean, pytest for tests. Functions under 40 lines.
- TypeScript strict mode, React function components, Tailwind utility classes.
- Every module has a short docstring that says what it owns and what it must not do.
- Errors are explicit: no silent except blocks, no bare except.
- Log with structured logs; never log full contact values (log a hash or the last 4 characters).

## Definition of done for every phase
1. All acceptance criteria in docs/PLAN.md for the phase are met and shown by a test or a command.
2. ruff, mypy (or tsc), and the test suite pass.
3. docs/STATUS.md is updated with ticked items.
4. docs/DECISIONS.md has entries for any decision taken.
5. docs/HANDOFF.md is overwritten with the closer summary.
6. Nothing outside the phase scope has changed.
```

&nbsp;

### 4.4 Session Opener and Session Closer (paste around every phase)

**Session Opener** — paste first in every new conversation, before the phase prompt:

```
You are working on the SBR project in this workspace.
Step 1: Read AGENTS.md, docs/PLAN.md (Sections 2, 3, and the phase I name below),
docs/STATUS.md, docs/DECISIONS.md, and docs/HANDOFF.md.
Step 2: Reply with three lines only: (a) the phase goal, (b) the acceptance criteria,
(c) anything that blocks you or is unclear. Do not write code yet.
Wait for my go-ahead.
```

**Session Closer** — paste last, after the phase is finished:

```
Close this session.
1. Run ruff, mypy or tsc, and the test suite. Show the results.
2. Tick each acceptance criterion for this phase in docs/STATUS.md with the test or command that proves it.
3. Add any decisions you made to docs/DECISIONS.md with a short rationale.
4. Overwrite docs/HANDOFF.md with: phase completed, files changed, open issues,
   next phase name, and exact first step for the next session. Maximum 25 lines.
5. List any scope you changed outside the phase. If there is none, say "No scope changes."
Do not start the next phase.
```

---

## 5\. Phase plan

Each phase has: **Goal**, **Depends on**, **Deliverables**, **Acceptance criteria** (all must pass), and the **Prompt** to paste after the Session Opener.

Milestones:

| Milestone | Phases | Outcome |
| :---- | :---- | :---- |
| M1 Scraper core | P0–P4 | One query produces structured, provenance-tagged business profiles. |
| M2 Operator and research | P5–P6 | Operator filters, presses EXTRACT, gets a competitor PDF. |
| M3 Builder | P7–P10 | Each business gets a tested, deployable demo site. |
| M4 Reach | P11–P13 | Compliant, approved, tracked outreach with checkout link. |

---

### P0 — Bootstrap the project and context files

**Goal:** Create the repo, the context files, the local database, and a passing CI skeleton. **Depends on:** Nothing.

**Deliverables**

- Monorepo layout from Section 3.2 (empty folders may contain `.gitkeep`).  
- `AGENTS.md`, `docs/PLAN.md` (paste this whole document), `docs/STATUS.md`, `docs/DECISIONS.md` (with D1–D7 listed as OPEN), `docs/HANDOFF.md`.  
- `apps/api` with FastAPI, a `/health` endpoint, ruff, mypy, pytest configured.  
- `infra/docker-compose.yml` for PostgreSQL 16\.  
- `.github/workflows/ci.yml` that runs lint, type-check, and tests on push.  
- `.env.example`, `.gitignore` (ignores `.env`, raw captures, and generated PDFs).

**Acceptance criteria**

- [ ] `docker compose up -d` starts PostgreSQL; the API connects to it.  
- [ ] `GET /health` returns `{"status":"ok"}` (test).  
- [ ] `ruff`, `mypy`, `pytest` all pass locally.  
- [ ] CI workflow passes on the first push.  
- [ ] `docs/STATUS.md` lists every phase P0–P13 with empty checkboxes.  
- [ ] Git repo initialised; first commit tagged `p00-bootstrap-done`.

**Prompt**

```
Execute Phase P0 from docs/PLAN.md, Section 5.
Create the repository layout in Section 3.2 and the files listed under P0 deliverables.
Copy the full contents of this plan into docs/PLAN.md. Create AGENTS.md exactly as in Section 4.3.
Set up FastAPI with a /health endpoint and one pytest test for it. Configure ruff, mypy (strict),
and pytest. Add docker-compose for PostgreSQL 16 and a CI workflow. Do not add any other feature.
Do not add dependencies beyond FastAPI, uvicorn, pydantic, pydantic-settings, sqlalchemy, alembic,
psycopg, pytest, httpx, ruff, mypy. List any other dependency you think is needed and ask first.
When finished, tell me the exact commands to run locally and what each should output.
```

---

### P1 — Data model and migrations

**Goal:** Create every table in Section 3.3 with constraints, and prove the `unique_id` rule. **Depends on:** P0.

**Deliverables**

- SQLAlchemy models for all tables in Section 3.3.  
- Alembic migration `0001_initial`.  
- `store/repositories.py` with create and read functions for `business` and `source` only (others come in later phases).  
- Constraint: `business.unique_id` is unique and cannot be updated (database trigger that raises on change).  
- Generator `new_unique_id()` producing `SBR-` \+ 8 characters from base32 (Crockford alphabet), using the `secrets` module.

**Acceptance criteria**

- [ ] `alembic upgrade head` creates all tables on an empty database.  
- [ ] `alembic downgrade base` removes them cleanly.  
- [ ] Test: inserting two businesses with the same `unique_id` fails.  
- [ ] Test: updating `unique_id` on an existing business fails.  
- [ ] Test: `new_unique_id()` returns 1,000 values with no duplicates and the right format.  
- [ ] Test: `contact` cannot have a duplicate (business\_id, channel, value).

**Prompt**

```
Execute Phase P1 from docs/PLAN.md, Section 5.
Implement the data model in Section 3.3 exactly: tables, columns, types, unique and foreign-key
constraints, and the JSONB fields. Create Alembic migration 0001_initial.
Add the database trigger that makes business.unique_id immutable after insert.
Implement new_unique_id() in store/ids.py. Write the tests listed under P1 acceptance criteria
against a real PostgreSQL container, not SQLite. Do not implement scraping or any other feature.
```

---

### P2 — Requirement filter, source registry, and compliance gate

**Goal:** Stage 1 (geo and type filter) and the compliance module from Section 2\. No scraping yet. **Depends on:** P1.

**Deliverables**

- `filters/requirements.py`: validate Geo (Indian state and city list) and Business Type (from a controlled list in `config/business_types.yaml`).  
- `compliance/source_registry.py`: load allowed sources from `config/sources.yaml` into the `source` table. Blocked domains are listed explicitly.  
- `compliance/robots.py`: fetch and cache robots.txt per domain (cache TTL 24 hours), answer `is_allowed(url)`. Use a mocked fetcher in tests.  
- `compliance/rate_limit.py`: per-domain async limiter with the default in Section 2.1.  
- `compliance/gate.py`: a single function `check_fetch(url) -> Decision` that returns allow or deny with a reason. Every fetch in later phases must pass through it.  
- `compliance/suppression.py`: add and check suppression entries by hashed value.

**Acceptance criteria**

- [ ] `POST /queries` with geo and type creates a `requirement_query`; invalid geo or type returns 422 with a clear message.  
- [ ] A URL on a blocked domain (for example linkedin.com) is denied with reason `blocked_source`.  
- [ ] A URL disallowed by robots.txt is denied with reason `robots_disallowed` (fixture test).  
- [ ] Rate limiter test: two requests to one domain are spaced at least 5 seconds apart (use a fake clock).  
- [ ] Suppression: a suppressed email hash returns `True` for `is_suppressed`; the raw value is not stored.  
- [ ] 100% of `compliance/` code paths covered by tests.

**Prompt**

```
Execute Phase P2 from docs/PLAN.md, Section 5. Read Section 2 in full first.
Build the requirement filter and the compliance gate. Every rule in Section 2.1 and 2.2
must be enforced in code and covered by tests. Use fake clocks and mocked HTTP for all tests.
Do not fetch any real website. Do not implement scraping, analysis, or any UI.
Show me the decision table for check_fetch in a test file, with one row per deny reason.
```

---

### P3 — Scraper pipeline (raw capture)

**Goal:** Collect public text and images for a business from allowed sources, through the compliance gate, and store them with provenance. **Depends on:** P2.

**Deliverables**

- `scraper/fetchers/http.py`: httpx fetcher, identifiable User-Agent, timeouts, retries with backoff on 429 and 5xx.  
- `scraper/fetchers/browser.py`: Playwright fetcher, used only when a source is marked `needs_js: true`. Disabled in CI.  
- `scraper/extractors/text.py`: extract visible text, title, meta description, contact-like blocks (raw, not yet classified). Use selectolax.  
- `scraper/extractors/images.py`: find image URLs, download only through the gate, compute imagehash, store file reference. Skip images under 200 px.  
- `scraper/extractors/presence.py`: detect links to official social or listing pages as **URLs only** (do not fetch them).  
- `scraper/pipeline.py`: `run(query_id)` discovers candidate businesses from allowed sources and writes `raw_capture` rows.  
- `jobs/worker.py`: DB-backed worker that runs `scraper.pipeline` as a job.  
- Retention: a job that deletes `raw_capture` rows and files past `retain_until`.

**Acceptance criteria**

- [ ] Running the pipeline on recorded HTML fixtures creates `raw_capture` rows with `source_url`, `fetched_at`, `method`, and `content_hash`.  
- [ ] A disallowed URL in the fixtures is skipped and logged as denied; no row is written for it.  
- [ ] Re-running on the same fixtures does not duplicate captures (same hash).  
- [ ] Images below 200 px are skipped; duplicate images (same imagehash) are stored once.  
- [ ] Retention job deletes expired captures and their files (test with a fake clock).  
- [ ] No test makes a live network call (verified by a test that blocks sockets).  
- [ ] Social and listing pages are recorded as presence URLs and never fetched.

**Prompt**

```
Execute Phase P3 from docs/PLAN.md, Section 5. Re-read Section 2.1 before writing code.
Every fetch goes through compliance/gate.py from P2. Build the HTTP fetcher, the text, image,
and presence extractors, and the pipeline. Store raw content in a local folder configured by
RAW_STORE_PATH; store only references in the database.
All tests use recorded fixtures in tests/fixtures/. Add a conftest.py that blocks all sockets.
Do not add the analysis step or any LLM call. Do not fetch social pages.
```

---

### P4 — Analysis: raw captures to structured business profile

**Goal:** Turn raw text and images into a validated Business Profile (Stage 3 input), with the LLM behind an interface and fixtures for tests. **Depends on:** P3.

**Deliverables**

- `analysis/schemas.py`: Pydantic `BusinessProfile` with fields: `name`, `business_type`, `description` (max 400 characters), `services` (list), `location` (city, state, address if published), `public_contact` (business-level only), `online_presence` (URLs), `languages`, `evidence` (list of capture IDs per field), `confidence` (0–1 per section).  
- `analysis/llm_client.py`: interface `LLMClient.generate_json(prompt, schema, images=None)` with a Gemini implementation and a fake implementation for tests.  
- `analysis/profile_builder.py`: `build(business_id)` gathers captures, redacts personal data before the LLM call (personal emails and phone numbers removed from prompts), calls the client, validates output, stores a `business_profile` version.  
- `analysis/prompts/profile_v1.md`: the prompt, versioned.  
- Rule: a field with no evidence capture must be null. The model may not invent facts. Prompt says so, and the validator checks that every non-null field has evidence.

**Acceptance criteria**

- [ ] Given fixture captures, `build()` returns a valid `BusinessProfile` with evidence IDs (fake LLM test).  
- [ ] A profile with a field lacking evidence is rejected by the validator (test).  
- [ ] Personal emails and phone numbers are removed from the prompt (test asserts on the prompt text sent to the fake client).  
- [ ] A malformed model response is retried once, then the job fails with a logged error (no partial save).  
- [ ] Profile versions are immutable: a new run creates version N+1.  
- [ ] A live Gemini call is possible only when `LLM_LIVE=1` is set; CI never sets it.

**Prompt**

```
Execute Phase P4 from docs/PLAN.md, Section 5. Read Section 2.2 first.
Implement the schema, the LLM interface with a fake and a Gemini adapter, the redaction step,
the validator, and profile versioning. Use Gemini structured JSON output with the Pydantic schema.
The model must never invent facts: enforce "null when no evidence" in both the prompt and the validator.
Tests use the fake client only. Do not build any UI. Do not add competitor research.
```

---

**M1 checkpoint:** Before P5, run the full pipeline on one real query from a permitted source, review the output by hand, and record the result in `docs/STATUS.md`. Check that every field has evidence and that no personal data appears where it should not.

---

### P5 — Operator console: filters and EXTRACT button (Stages 3–4)

**Goal:** A web console where the operator sees saved businesses, filters by Type and Name (connected to the database), and presses EXTRACT. **Depends on:** P4.

**Deliverables**

- `apps/web` React \+ Vite \+ Tailwind app.  
- Screens: (1) New query with Geo and Type; (2) Business list with TYPE FILTER and NAME FILTER; (3) Business detail showing profile, evidence links, and contacts with their `basis`.  
- API endpoints: `GET /businesses?type=&name=&page=`, `GET /businesses/{id}`, `POST /businesses/{id}/extract`.  
- EXTRACT calls the endpoint, which enqueues a competitor research job (job stub only; real research in P6).  
- Filters are server-side queries, not client-side filtering of a full list.

**Acceptance criteria**

- [ ] Type filter and Name filter change the list via API query parameters (API test).  
- [ ] Name filter is case-insensitive and matches partial names (test).  
- [ ] EXTRACT returns `202` with a job ID; the job appears in the `job` table.  
- [ ] Business detail shows the `unique_id` and every evidence link.  
- [ ] Web app builds with no TypeScript errors; one component test for the filter bar.  
- [ ] No contact value is shown without its `basis` label.

**Prompt**

```
Execute Phase P5 from docs/PLAN.md, Section 5. Build the three operator screens and the three endpoints.
Filters run on the server. EXTRACT enqueues a job stub only. Keep the UI minimal and functional:
tables, forms, and clear labels. Use the Section 2 rules to decide what is shown: contacts are displayed
with their basis, and personal contacts are masked by default with a reveal action that is logged.
Do not implement the research logic.
```

---

### P6 — Competitor research and PDF report (Stages 5–6)

**Goal:** EXTRACT runs parallel research on well-developed, profitable competitors, then produces the PDF for the builder. **Depends on:** P5. Decision D7 must be recorded.

**Deliverables**

- `research/competitors.py`: given a business profile, build search queries (business type \+ city \+ service keywords), call the chosen search API (D7) in parallel with a concurrency limit of 3, collect competitor candidates, and fetch their public pages through the compliance gate.  
- Competitor scoring: rule-based scoring on observable signals only (site age from public metadata if available, number of services, presence of pricing, reviews count if the source's terms allow it). No invented financial claims. Profitability is described as "not verifiable from public data" unless a public filing supports it.  
- `research/pdf_report.py`: builds a PDF with two sections: Scraper findings (from the profile) and Extractor research (competitors). Each claim has a source link.  
- Stage 6 PDF saved and linked to `research_report`.

**Acceptance criteria**

- [ ] With fixtures, EXTRACT produces `competitor_research` rows for at least three competitors.  
- [ ] Parallel requests never exceed the concurrency limit (test).  
- [ ] Every claim in the PDF has a source URL (test parses the PDF text).  
- [ ] The word "profitable" appears in the report only with a public-filing source; otherwise the report says "profitability not verifiable from public data" (test).  
- [ ] PDF generation is deterministic for the same fixtures (hash of text equal across runs).

**Prompt**

```
Execute Phase P6 from docs/PLAN.md, Section 5. Read D7 in DECISIONS.md; if it is still OPEN, stop and ask me to pick the search API.
Implement competitor search, parallel fetch under the compliance gate, observable-signal scoring,
and the two-section PDF. Each claim in the PDF must carry a source link. Do not state profitability
unless a public filing supports it. Tests use fixtures only.
```

---

**M2 checkpoint:** Run EXTRACT on a real business. Open the PDF and check each claim against its link by hand. Record the result in `docs/STATUS.md`.

---

### P7 — Builder: design system (Builder Stage 1, non-AI)

**Goal:** A small, human-centred, modular design system and section library that the generator can compose. No AI. **Depends on:** P4 (profile schema). Can run in parallel with P5–P6 in a separate conversation if the profile schema is frozen.

**Deliverables**

- `packages/site-templates/tokens.ts`: colour palette (at least three human-centred palettes, with contrast checked to WCAG AA), type scale, spacing scale, radius, motion off by default.  
- Copy style guide in `docs/COPY_STYLE.md`: plain, warm, short sentences, no jargon, no hype words.  
- Section components: Hero, About, Services, Location and contact, Footer with demo disclaimer (Section 2.4), and a simple FAQ.  
- Two layout templates composed from the sections: `template_a` (single column, service-led), `template_b` (two column, location-led).  
- Mobile-first responsive behaviour; no horizontal scroll at 360 px width.  
- A Storybook-free preview page inside `apps/showcase` for visual review.

**Acceptance criteria**

- [ ] Every palette passes WCAG AA contrast for body text (automated test).  
- [ ] Both templates render at 360 px, 768 px, and 1280 px with no horizontal scroll (Playwright test, run locally, not in CI).  
- [ ] Footer disclaimer is present in every template (test).  
- [ ] No image assets are bundled except neutral icons (test lists asset files).  
- [ ] No dead components: every section is used by at least one template.

**Prompt**

```
Execute Phase P7 from docs/PLAN.md, Section 5. Read Sections 2.4 and 3.1 first.
Build the design tokens, the copy style guide, the five section components, and two templates.
Use plain, modular, human-centred design. No animation libraries, no AI features, no images
except neutral icons. Add the contrast test and the layout test. Do not connect to the database yet.
```

---

### P8 — Site generator and showcase renderer (Builder Stage 2\)

**Goal:** For a business with a `reviewed`\-ready profile, generate a `SiteSpec` JSON and render it at `/s/{unique_id}`. **Depends on:** P7, P4.

**Deliverables**

- `sites/generator.py`: `generate(business_id) -> SiteSpec` mapping profile fields to section props. Missing fields are omitted, never filled with placeholders that look real.  
- `SiteSpec` Pydantic model and TypeScript type generated from it (single source of truth).  
- `apps/showcase`: route `/s/[unique_id]` loads the SiteSpec from the API, returns 404 for unknown IDs, returns the `draft` banner for sites not yet `reviewed`.  
- API endpoints: `POST /businesses/{id}/site` (generate draft), `POST /sites/{unique_id}/review` (human marks reviewed).  
- `noindex` meta tag on all draft sites.

**Acceptance criteria**

- [ ] Generating a site for a fixture profile produces a valid SiteSpec (test).  
- [ ] A profile with no `services` produces no Services section (no placeholder text).  
- [ ] `/s/UNKNOWN` returns 404\.  
- [ ] A draft site shows the "Draft — not yet reviewed" banner and has `noindex`.  
- [ ] Only the review endpoint can change status from `draft` to `reviewed`; the operator role is required (test).  
- [ ] Showcase build passes; SiteSpec TypeScript type matches the Pydantic schema (snapshot test).

**Prompt**

```
Execute Phase P8 from docs/PLAN.md, Section 5. Build the generator, SiteSpec (single source of truth in Pydantic,
generated TypeScript type), the showcase route, the draft banner and noindex, and the two endpoints.
Omit sections rather than inventing content. Only the review endpoint changes status to reviewed.
Do not add any AI-generated copy in this phase.
```

---

### P9 — Testing, CI/CD, and hosting (Builder Stage 3\)

**Goal:** Full test coverage per stack, automated checks on every push, and deployment of the API, console, and showcase to free-tier hosting, with D6 respected. **Depends on:** P8.

**Deliverables**

- Test layers documented in `docs/TESTING.md`: unit (per module), contract (SiteSpec and API schemas), integration (API \+ PostgreSQL container), end-to-end (Playwright on the showcase and console, run in CI on a schedule and on demand).  
- Database test: migrations apply on a fresh container in CI.  
- Connectivity test: API health, DB connection, showcase to API call, console to API call.  
- CI workflow extended: backend tests, frontend tests, builds, migrations check, Playwright smoke test.  
- `infra/render.yaml` for the API (with a managed PostgreSQL entry) and `infra/vercel.json` for web and showcase.  
- Deployment only from `main` after CI is green. Manual approval step for production.  
- Environment variables documented in `docs/ENV.md`.  
- Before deploying, record in `DECISIONS.md` the chosen hosting tier and the resolution of D6.

**Acceptance criteria**

- [ ] CI green on `main` for backend, frontend, migrations, integration, and Playwright smoke tests.  
- [ ] Staging API responds on `/health`; staging DB migrations match the repo.  
- [ ] Staging showcase renders one reviewed fixture site at its unique URL.  
- [ ] Staging console can list and filter businesses.  
- [ ] Rollback documented and tested once (redeploy previous commit).  
- [ ] D6 is marked resolved in DECISIONS.md.

**Prompt**

```
Execute Phase P9 from docs/PLAN.md, Section 5. This phase is Turbo-ineligible: run in Auto mode.
Write docs/TESTING.md and docs/ENV.md. Extend CI to run every test layer. Add render.yaml and vercel.json.
Configure deploys from main only, behind a manual approval. Do not run any deploy command yourself;
list the exact commands and wait for my confirmation. Do not add secrets to the repo.
```

---

### P10 — AI integration where it solves a problem (Builder Stage 4\)

**Goal:** Add only the AI features that solve a measured problem, with evaluation. Nothing that is AI for its own sake. **Depends on:** P9 and at least 10 real profiles reviewed by hand.

**Candidate features (each must pass its own test before the next is considered)**

1. **Profile gap detection:** flags missing sections an operator should check (for example, "no services found"). Rule-based first; LLM only if rules miss cases.  
2. **Copy assist for reviewed sites:** drafts a short "About" paragraph from the evidence-backed profile, shown to the operator as a suggestion, never published automatically.  
3. **Reply triage (later, for P12):** classifies replies to outreach as interested, not interested, unsubscribe, or other. Unsubscribe is always handled by rule, not by the model.

**Deliverables**

- `docs/AI_FEATURES.md`: for each feature, the problem, the metric, the baseline, and the result.  
- Evaluation set of at least 20 hand-labelled examples per feature in `tests/eval/`.  
- Feature flags in configuration; default off.

**Acceptance criteria**

- [ ] Each enabled feature beats the rule-based baseline on its evaluation set, or it is disabled.  
- [ ] Copy assist never publishes; output is stored as a suggestion the operator must accept.  
- [ ] Unsubscribe detection is rule-based and has 100% recall on the test list of opt-out phrases.  
- [ ] No AI feature runs in CI without `LLM_LIVE=1`.

**Prompt**

```
Execute Phase P10 from docs/PLAN.md, Section 5. Before writing code, read Section 1.1 Builder Stage 4 and
the "problem solver, not overhyped" rule. Propose, for each candidate feature, the baseline and the metric,
and wait for my approval. Then implement only the approved features behind flags, default off.
Unsubscribe handling must be rule-based. Do not build the reply triage UI yet.
```

---

**M3 checkpoint:** Generate and review 10 demo sites by hand. Check for factual errors, copyright issues (no reused assets), and mobile layout. Record the findings in `docs/STATUS.md`.

---

### P11 — Associate: contact extraction and classification

**Goal:** Build the contact list for each business with a `basis` and a `is_personal` flag, respecting the decisions in Section 1.4. No sending. **Depends on:** P4, D2 recorded.

**Deliverables**

- `contacts/extract.py`: find business-level emails and phone numbers in captures (regex plus context), record `source_url`.  
- `contacts/classify.py`: classify each contact as business-level (generic mailbox such as info@, contact@, sales@ on the business's own domain) or personal (person's name in the local part, personal domains such as gmail, yahoo, outlook). Personal → `is_personal = true`, `basis = none` unless a documented basis exists.  
- `contacts/name.py`: extract a person's name only when a public business page names the person in a role context (for example, "Founder"), store with source.  
- Mapping rule: the business `unique_id` is the only key used in all outreach records. Contacts never create new business IDs.  
- MVP rule (D2): only business-level contacts are eligible for outreach. Personal contacts are stored masked and cannot be selected in the outreach queue.

**Acceptance criteria**

- [ ] Fixture with `info@business.in` and `founder@gmail.com` yields one eligible and one ineligible contact (test).  
- [ ] No outreach query can return a contact with `basis = none` (test).  
- [ ] Every contact has `source_url` and `fetched_at` (test).  
- [ ] Re-running extraction does not change any `unique_id` (test).  
- [ ] Suppressed contacts are excluded from eligible list (test).

**Prompt**

```
Execute Phase P11 from docs/PLAN.md, Section 5. Read Section 2.2 and 2.3 and Decision D2 in DECISIONS.md.
Implement extraction, classification, and the eligibility rule. Personal contacts must be stored masked and
ineligible. Do not send any message and do not write any outreach template.
```

---

### P12 — Outreach: drafts, approval, sending, opt-out, checkout link

**Goal:** Compose personalised emails containing the business's unique demo link and checkout link, require human approval, send through the provider, and honour opt-outs. **Depends on:** P11, P9 (hosting), D1, D3, D4, D6 recorded. Legal review of the process must be recorded in `docs/DECISIONS.md` before this phase starts.

**Deliverables**

- `outreach/templates.py`: one email template with: sender identity (Augmencord Research Studio), postal address (from config), purpose sentence, demo link `https://{showcase}/s/{unique_id}`, checkout link from `checkout_link`, a plain-language explanation that the demo was prepared from public information, and a one-click opt-out line.  
- `outreach/queue.py`: `draft()` creates `outreach_message` in `draft` status for eligible contacts only.  
- `outreach/approval.py`: approval endpoint; records `approved_by` and `approved_at`; approval is per message, not per batch.  
- `outreach/sender.py`: the only function allowed to send email. Refuses if: no approval, contact suppressed, contact not eligible, global kill switch on, or daily cap reached (default 20).  
- `outreach/optout.py`: public opt-out endpoint using a signed token; adds the contact to `suppression` immediately and marks pending messages `opted_out`.  
- `checkout/links.py`: creates a Razorpay Payment Link (per D1) tied to `unique_id`; stores `checkout_link`.  
- Email provider adapter (Brevo or Resend, per the decision recorded in DECISIONS.md).  
- Compliance footer: sender identity, postal address, opt-out link, on every email.

**Acceptance criteria**

- [ ] A message cannot reach `sent` without `approved_by` (test).  
- [ ] Sending to a suppressed contact is refused (test).  
- [ ] Clicking opt-out adds the contact to suppression and marks queued messages `opted_out` (integration test).  
- [ ] Kill switch on: no send occurs; the sender logs the refusal (test).  
- [ ] Daily cap of 20 is enforced (test).  
- [ ] Email contains the unique demo link and the checkout link, and both resolve in staging (manual check, recorded).  
- [ ] Test send goes only to an inbox owned by the operator, and the send is logged with the message ID.  
- [ ] Every email includes the postal address and opt-out link (test on rendered output).

**Prompt**

```
Execute Phase P12 from docs/PLAN.md, Section 5. Before any code, confirm that DECISIONS.md records D1, D3, D4, D6,
and a legal review note. If any is missing, stop and ask me.
Implement the template, draft queue, approval endpoint, sender with all refusal rules, the signed opt-out endpoint,
the checkout link creation, and the provider adapter. sender.py is the only path to send.
Do not enable sending outside the operator's test inbox in this phase. Do not run any send yourself.
```

---

### P13 — Funnel tracking, hardening, and go-live checklist

**Goal:** Measure the funnel, harden security and data handling, and produce a go-live checklist. **Depends on:** P12.

**Deliverables**

- `outreach/tracking.py`: record events (sent, delivered, opened, clicked, opted\_out, replied, paid) from provider webhooks, with signature verification.  
- Funnel dashboard in the console: counts per stage per business type and per city.  
- Security review: authentication on operator endpoints, rate limits on public endpoints, input validation, no raw SQL, dependency audit (`pip-audit`, `npm audit`), secrets scan in CI.  
- Data subject request flow: find a business or contact by unique ID or value hash, delete or suppress, log the action.  
- Retention jobs confirmed running (raw captures, logs).  
- `docs/GO_LIVE.md` checklist: legal review done, D1–D7 resolved, hosting tier confirmed, backups configured, monitoring on, kill switch tested, incident contact named.

**Acceptance criteria**

- [ ] Webhook with a bad signature returns 401 and records nothing (test).  
- [ ] Funnel counts match event rows for a seeded dataset (test).  
- [ ] Operator endpoints reject unauthenticated requests (test).  
- [ ] `pip-audit` and `npm audit` show no high or critical issues, or each is documented with a reason in DECISIONS.md.  
- [ ] A deletion request removes a business's raw captures, contacts, and profile, and adds the contact to suppression (integration test).  
- [ ] GO\_LIVE.md checklist fully ticked by the operator before any production send.

**Prompt**

```
Execute Phase P13 from docs/PLAN.md, Section 5. Implement the webhook receiver with signature verification,
the funnel events and dashboard, operator authentication, the data subject request flow, and the security checks.
Write docs/GO_LIVE.md with the checklist in P13. Do not change production configuration, and do not send any message.
```

---

## 6\. Test strategy (applies to every phase)

| Layer | Scope | Runs in | Rule |
| :---- | :---- | :---- | :---- |
| Unit | Single module functions | Every push | Pure functions where possible. |
| Contract | Pydantic and TypeScript schemas match; API response shapes | Every push | Snapshot the schema JSON. |
| Integration | API plus real PostgreSQL container | Every push | No SQLite. |
| Fixture-based scraping | Recorded HTML and images | Every push | No live network in CI. Socket-blocking conftest. |
| End-to-end | Playwright on console and showcase | Nightly and on demand | Uses staging, not production. |
| Manual review | Real-business output, PDFs, demo sites, emails | At each checkpoint | Recorded in STATUS.md. |

---

## 7\. Risk register

| Risk | Likelihood | Impact | Mitigation |
| :---- | :---- | :---- | :---- |
| Scraping a site whose terms or robots rules forbid it | Medium | High | Source allowlist, robots enforcement, provenance, blocked list (Section 2.1). |
| Personal data sent to outreach without a basis | Medium | High | `basis` field, eligibility rule, masked personal contacts (P11). |
| Demo site uses copyrighted images or copy | Medium | High | No reuse rule, template-only design, copyright test on asset list (P7). |
| Wrong facts on a demo site (hallucinated services, addresses) | High | High | Evidence-required fields, validator, human review before `reviewed` (P4, P8). |
| Mis-targeted outreach wastes time or harms reputation | High | High | Business-level contacts only in MVP, human approval, daily cap, opt-out. |
| Free-tier hosting terms or limits block commercial use | Medium | Medium | D6 resolved before P12. |
| LLM model names, limits, or modes change | High | Medium | Model string in config, not hard-coded; check the Antigravity and Gemini model picker at the start of each phase. |
| Agent drifts beyond a phase's scope | High | Medium | One conversation per phase, `/plan` review, file-count limit, Closer prompt reports scope changes. |
| Context lost between sessions | High | Medium | Files as memory (Section 4.2), handoff note every session. |
| Scope creep from the notes (for example "suggestion for further upgrade") | Medium | Medium | Anything not in Section 5 goes to a backlog list in `docs/DECISIONS.md`, not into a phase. |
| Competitor "profitability" claims that cannot be verified | Medium | High | Only public-filing sources may support the word (P6). |

---

## 8\. Cost model (zero-cost build, with caveats)

| Item | Build phase | Before first client email |
| :---- | :---- | :---- |
| Hosting (API, console, showcase) | Free tiers | Paid tier recommended (D6) |
| Database | Local Docker, free hosted tier | Paid tier or backups recommended |
| LLM | Free tier, within limits | Check limits and costs for expected volume |
| Search API (competitor research) | Free tier (D7) | Check limits |
| Email | Free tier for tests | Paid tier likely for volume |
| Payments | Gateway transaction fees only | Gateway fees per sale |
| Domain | Optional | Needed for a credible sender identity |

Figures change often. Check each provider's current pricing and terms before each phase that depends on it, and record the check in `docs/DECISIONS.md`.

---

## 9\. Backlog (not in MVP)

Recorded here so they do not enter a phase by accident.

- WhatsApp outreach for opted-in contacts only.  
- Phone and SMS outreach under TRAI rules.  
- Automatic sending (disabled and out of scope for this version).  
- Multiple business verticals at once (start with one, D5).  
- The "suggestion for further upgrade" item from the notes, after the MVP has real outreach results.  
- Multi-language sites beyond English and one Indian language.  
- Client self-serve editing of demo sites.

---

## 10\. Immediate next actions

1. Record D1–D7 in `docs/DECISIONS.md` as OPEN. Settle D2, D4, and D5 first; they are cheapest to decide now.  
2. Run Phase P0 in a new Antigravity conversation, using the Antigravity settings in Section 4.1.  
3. Commit the tag `p00-bootstrap-done`, then start P1.  
4. Book a short legal review of the outreach process (Section 2\) before P12.