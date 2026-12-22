# Project Context & Guardrails

> Reference document capturing the initial architecture, end-to-end flow, and legal/compliance guardrails.

---

## 1. Subsystems Overview

| Subsystem | Notes & Stages | Interpreted Deliverable |
| :--- | :--- | :--- |
| **Scraper (Research)** | - **Stage 1**: Requirement filter (geo location, type of business).<br>- **Stage 2**: Legal scraping by business type, Indian businesses first.<br>- **Stage 3**: Save to a database in structured form.<br>- **Stage 4**: Type filter and name filter connected to the DB, with an `EXTRACT` button.<br>- **Stage 5**: `EXTRACT` triggers research on parallel, well-developed, profitable competitors.<br>- **Stage 6**: PDF for the builder containing scraper findings and extractor research. Analysis of raw text, raw images, and online presence into the content of the business. | A web operator console plus a backend pipeline that collects public information about a business, turns it into a structured profile, stores it, lets an operator filter it, and produces a competitor research PDF. |
| **Builder (Development)** | - **Stage 1**: Non-AI UI/UX first: new designs, human-centric colours and phrases, minimalistic but problem-solving and modular, futuristic enough for later integration.<br>- **Stage 2**: Coding in MERN or Python, modular, no unwanted code.<br>- **Stage 3**: Testing for every stack (frontend, backend, DB, connectivity, Git CI/CD, hosting).<br>- **Stage 4**: AI integration only where it solves a real problem, no overhyped AI. Zero-cost, suit-and-tech constraint. | A generator that creates a ready-to-show website (demo product) for each scraped business from a profile, deployed on free-tier hosting, with a tested codebase on GitHub. |
| **Associate (Client reach-out)** | - Scraper data is saved in the database. From the DB, get name, email, and WhatsApp (if available).<br>- Developed product is hosted on Render and Vercel, codebase on GitHub.<br>- Mail integration: unique ID with name, a `GET CHECKOUT` button, and an email body containing the developed product and a reach-out script.<br>- The unique ID for a business is fixed at scrape time and never changes. | An outreach module that composes personalised emails with the business's unique demo link and checkout link, queues them for human approval, sends them, and tracks the funnel. |

---

## 2. End-to-End Flow

```text
[Operator sets Geo + Type]
     │
     ▼
Stage 1-2   Requirement filter → legal source check → public-source capture
     │      (text, images, online presence) with provenance
     ▼
Analysis    LLM structures raw captures into a Business Profile (JSON, validated)
     │
     ▼
Stage 3     Save: business + unique_id (fixed forever) + profile + contacts
     │
     ▼
Stage 4-5   Operator filters by Type / Name → EXTRACT
     │      → competitor research job (parallel) → Stage 6 PDF report
     ▼
Builder     Profile → template → demo site at /s/{unique_id} → tests → deploy
     │
     ▼
Associate   Contacts (business-level first) → compliance gate → email draft
     │      → HUMAN APPROVAL → send → opt-out handling → funnel events
     ▼
Checkout    GET CHECKOUT → payment link tied to unique_id
```

---

## 3. Legal and Compliance Guardrails

> **Note:** These are hard requirements built into code, not policies to remember. They are enforced by the compliance module (Phase 2) and tested in CI. This section is engineering guidance, not legal advice. Have an Indian lawyer review the final outreach process before the first real email is sent.

### 3.1 Sourcing
- Allowed sources are kept in a registry table (`source`) with a `status` field. Only allowed sources can be fetched.
- Starting list for review: MCA21 public company data, GST public search, Udyam registry, the business's own public website, and directories only where their terms allow it.
- **Blocked by default:** LinkedIn, Instagram, Facebook, any site requiring login, any CAPTCHA bypass, any paywalled content.
- `robots.txt` is fetched and obeyed for every domain. A disallowed path is logged and skipped.
- **Rate limit:** Default 1 request per domain every 5 seconds, with exponential backoff on `429` and `5xx` responses.
- Identifiable `User-Agent` that includes a contact URL or email.
- **Provenance on every record:** `source_url`, `fetched_at`, `method`, and a content hash.
- **Maps and places data:** If Google Places is used, follow its terms on caching and storage. Store only what the terms allow, and refresh or delete as required.

### 3.2 Personal Data (Digital Personal Data Protection Act, 2023 and DPDP Rules, 2025)
- Founders' names, personal emails, and personal phone numbers are personal data. Company-level data (business name, address, business email, GST number) is generally not personal data, but mixed records need care.
- The Act's exemption for data made public by the individual is narrow. Do not assume a scraped personal email is covered by it.
- The Act does not contain a general "legitimate interest" ground for processing as the GDPR does. Processing needs consent or a specified legitimate use. Plan for consent-based outreach to individuals.
- The core obligations (notice, consent, rights handling, penalties) are scheduled to take effect around May 2027. Build to that standard now, because the outreach module is the most exposed part of the system.
- **Data minimisation:** Collect only what a phase needs. Keep raw captures for a fixed retention period (default 90 days, set in `docs/DECISIONS.md`) and then delete them. Profiles and contacts stay until the business opts out or is deleted.
- Each record has a `basis` field (for example `public_business_listing`, `consent_given`, `none`). Contacts with `basis` `none` cannot be used in outreach.

### 3.3 Outreach Channels
- **Email:** Every message shows the sender's identity and postal address, has a one-click opt-out link, and checks the suppression list before sending. Opt-outs are honoured immediately and permanently.
- **WhatsApp:** Only to numbers that have opted in. WhatsApp Business policies prohibit unsolicited marketing messages. **Not in MVP.**
- **Phone calls and SMS:** Indian telecom rules (TRAI, including the DND registry for commercial communications) apply. **Not in MVP.**

### 3.4 Content and Copyright
- The builder never reuses a business's photos, logos, copy, or proprietary text. It generates original layouts and uses only the business's factual details (name, services, location, contact details that the business has published).
- A logo is used only if the business supplies it, or a neutral placeholder is shown.
- Every generated site carries a visible `"Demo prepared for [Business Name] — not affiliated with the business"` line in the footer.

### 3.5 Operator Rules
- Every send requires a recorded human approval (`approved_by`, `approved_at`).
- A global kill switch in configuration stops all sending.
- A deletion request (from a business or individual) removes the business's records and adds the contact to the suppression list.

---

## 4. Architecture & Tech Stack (Components)

| Layer | Choice | Why | Free-tier Note |
| :--- | :--- | :--- | :--- |
| **Backend API and workers** | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 | Scraping, LLM and data work are simplest in Python. Strong typing for validation. | Render free web service (sleeps when idle). |
| **Database** | PostgreSQL 16 | Relational data, JSONB for profiles, unique constraints for IDs. | Local Docker for development. Neon or Supabase free tier for hosted. |
| **Job queue** | `jobs` table with `SELECT ... FOR UPDATE SKIP LOCKED` | No Redis cost, easy to inspect and test. | None needed. |
| **Scraping** | `httpx`, `selectolax`, Playwright (only where JavaScript rendering is required), Pillow, `imagehash` | Lightweight by default, browser only when needed. | None. |
| **LLM** | Gemini API via a provider interface, JSON-schema output, Pydantic validation | Single provider behind an interface so it can be swapped. | Check current free-tier limits before relying on them. |
| **Operator console** | React, Vite, Tailwind, TanStack Table | Fast to build, filter-heavy UI. | Vercel Hobby (see D6). |
| **Demo site generator and showcase** | Template components in React, rendered by a single showcase app at `/s/[unique_id]` | One deployment serves every demo site. Avoids one project per business, which would exhaust free limits. | Vercel (see D6). |
| **Email** | Provider interface, first adapter Brevo or Resend | Free tier is enough for early tests. | Check current daily limits. |
| **Payments** | Razorpay Payment Links (decision D1) | Common in India, one link per order. | Pay-per-transaction fees. |
| **CI/CD** | GitHub Actions: lint, type-check, tests, build, deploy hooks | Free for public repos and within free minutes for private ones. | Check minute limits. |
| **Secrets** | `.env` locally, platform environment variables in production | Never committed. | None. |

---

## 5. Engineering & CI/CD Quality Gate

- **Single Executor:** Execution uses a single executor (Orchestrator off).
- Every phase/feature must be **fully implemented, executed, and verified** with zero failing checks before moving on to the next feature.
- All CI/CD checks (linting, type-checking, unit/integration tests, builds, and deploy hooks) must be thoroughly checked and passing before advancing.
- Changes are committed and pushed to GitHub **only after explicit user permission**.

---

## 6. Data Model

| Table | Key Fields | Notes |
| :--- | :--- | :--- |
| `business` | `id`, `unique_id` (unique, immutable), `name`, `business_type`, `city`, `state`, `website`, `created_at` | `unique_id` format `SBR-` + 8 characters from a base32 alphabet. Set once. A DB trigger or constraint blocks updates to it. |
| `requirement_query` | `id`, `geo`, `business_type`, `created_at` | Each operator query, for reproducibility. |
| `source` | `id`, `domain`, `kind`, `status` (`allowed`/`blocked`), `rate_limit_seconds`, `notes` | Registry from Section 2.1. |
| `raw_capture` | `id`, `business_id`, `source_id`, `url`, `kind` (`text`/`image`), `content_ref`, `content_hash`, `fetched_at`, `method`, `retain_until` | Raw content is deleted after `retain_until`. |
| `business_profile` | `id`, `business_id`, `version`, `data` (JSONB), `model_name`, `created_at` | Versioned. Validated against a Pydantic schema before saving. |
| `contact` | `id`, `business_id`, `channel` (`email`/`phone`/`whatsapp`), `value`, `is_personal`, `basis`, `source_url` | Unique per `(business, channel, value)`. |
| `suppression` | `id`, `value_hash`, `reason`, `added_at` | Checked before every send. Stores a hash, not the raw value. |
| `competitor_research` | `id`, `business_id`, `query_id`, `result` (JSONB), `created_at` | Output of Stage 5. |
| `research_report` | `id`, `business_id`, `pdf_path`, `created_at` | Output of Stage 6. |
| `site` | `business_id` (PK), `unique_id` (FK), `profile_version`, `template_id`, `status` (`draft`/`reviewed`/`live`), `url` | `draft` until human review. |
| `outreach_message` | `id`, `business_id`, `contact_id`, `channel`, `subject`, `body`, `status` (`draft`/`approved`/`sent`/`failed`/`opted_out`), `approved_by`, `approved_at`, `sent_at` | Cannot move to `sent` without `approved_by`. |
| `checkout_link` | `unique_id` (PK), `provider`, `provider_link_id`, `amount_inr`, `status` | Created when D1 is settled. |
| `event` | `id`, `business_id`, `type`, `occurred_at`, `meta` (JSONB) | Funnel: `scraped` → `profiled` → `site_built` → `reviewed` → `emailed` → `opened` → `clicked` → `paid`. |
| `job` | `id`, `type`, `payload` (JSONB), `status`, `attempts`, `run_after`, `locked_at`, `error` | DB-backed queue. |

---

## 7. Local & CI/CD Pre-Push Verification Protocol

To prevent CI/CD surprises and keep local + remote (`augcode08/sbr`) fully synced across phases:

1. **Packaging check**: Whenever `apps/api/pyproject.toml` or top-level directories under `apps/api/` change, verify `pip install -e ".[dev]"` succeeds cleanly (keep `[tool.setuptools.packages.find] include = ["app*"]` so non-package folders like `config/` do not break flat-layout discovery).
2. **Local full-stack checks (must all pass before closing a phase)**:
   - Ensure Docker PostgreSQL 16 (`infra/docker-compose.yml`) is running.
   - `ruff check app tests`
   - `python -m mypy app tests`
   - `alembic upgrade head` → `alembic downgrade base` → `alembic upgrade head` (whenever migrations change)
   - `RUN_PG_TESTS=1 pytest` (with `--cov=...` when coverage is required)
3. **Clean working tree**: Never commit `.env`, `.coverage`, `raw_store/`, `reports/`, `*.pdf`, or `SBR_Implementation_Plan.md`.
4. **Remote sync & CI verification**: Commit, tag, and push to `origin/main` **only after explicit user permission**, then immediately watch the GitHub Actions run (`gh run watch`) and confirm `success` before moving to the next phase.
