# Decision Log

Record key architectural and compliance decisions (D1–D7 and later) here.

## Open Decisions (D1–D7)

- **D1 (OPEN)**: What is sold at GET CHECKOUT, at what price, through which gateway? *(Recommended default: One fixed "website + hosting" package priced in INR via Razorpay Payment Links.)*
- **D2 (OPEN)**: Which contact channels are allowed in MVP? *(Recommended default: Business-level addresses only; no personal emails, WhatsApp, or phone calls until counsel reviews.)*
- **D3 (OPEN)**: Is the demo site an unsolicited pitch? Who approves it before it is public? *(Recommended default: Public only at unique URL, stays `draft` until human marks `reviewed`.)*
- **D4 (OPEN)**: Who approves each outbound email? *(Recommended default: Human approval every time in MVP; auto-send disabled.)*
- **D5 (OPEN)**: Which business type is the first vertical? *(Recommended default: Pick one type to start, e.g., CA firms.)*
- **D6 (OPEN)**: Free-tier hosting terms. *(Note: Move to paid tier or confirm terms with Render/Vercel before the first client email goes out.)*
- **D7 (OPEN)**: Search API for competitor research. *(Pick a search API with a free tier that allows intended use before Phase P6.)*

## Settled Defaults & Phase Decisions

- **Raw capture retention**: Default 90 days (per DPDP Act 2023 / data minimisation guardrail).
- **`requires-python = ">=3.10"` in `apps/api/pyproject.toml` (P0)**: Local environment runs Python 3.10.11 while CI runs Python 3.12; `ruff` (`target-version = "py312"`) and `mypy` (`python_version = "3.12"`, `strict = true`) still enforce Python 3.12 compatibility.
- **Local `SBR_Implementation_Plan.md` untracked (P0)**: Added to `.gitignore` and removed from `origin` per user instruction so the local reference plan is never pushed remotely (`docs/PLAN.md` holds the committed plan).
- **`RUN_PG_TESTS=1` flag for PostgreSQL integration tests (P1)**: P1 tests use a real PostgreSQL 16 container (never SQLite) and are gated by `RUN_PG_TESTS=1`, which is enabled in CI and local Docker runs.
- **`pyyaml>=6.0.0` & `apps/api/config/` (P2)**: Added `pyyaml>=6.0.0` to `apps/api/pyproject.toml` (already installed locally) to load `apps/api/config/business_types.yaml` and `apps/api/config/sources.yaml` directly within the API package.
- **P3 scraper dependencies & `LexborHTMLParser` (P3)**: Added `httpx`, `selectolax>=0.3.21`, `pillow>=10.0.0`, and `imagehash>=4.3.1` to `apps/api/pyproject.toml`. Used `selectolax.lexbor.LexborHTMLParser` because `selectolax>=1.0` removed the deprecated Modest backend.
- **`UP017` ignored in `ruff` & loopback-only test socket guard (P3)**: Kept `timezone.utc` for Python 3.10/3.12 compatibility; `tests/conftest.py` blocks all external DNS/socket connections while permitting `127.0.0.1`/`::1`/`localhost` for `asyncio` self-pipe and local PostgreSQL.
- **Gemini REST adapter via `httpx` & `LLM_LIVE=1` gate (P4)**: `GeminiLLMClient` uses `httpx` against Gemini `generateContent` with `responseSchema` (zero extra SDK dependencies) and refuses live calls unless `LLM_LIVE=1` is set.
