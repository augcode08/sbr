# Project Status

## Milestone 1 — Scraper core
- [x] **P0**: Bootstrap the project and context files
  - [x] `docker compose -f infra/docker-compose.yml up -d` starts PostgreSQL & API connects (`sbr-postgres` healthy, `alembic` + `pytest` connected)
  - [x] `GET /health` returns `{"status":"ok"}` (`pytest` → `tests/test_health.py::test_health_returns_ok`, `1 passed`)
  - [x] `ruff`, `mypy`, `pytest` all pass locally (`ruff check app tests`, `python -m mypy app tests`, `pytest`)
  - [x] CI workflow passes on push (`gh run watch` → run `51014619271` green on `main`)
  - [x] `docs/STATUS.md` lists every phase P0–P13
  - [x] Git repo initialised; P0 commit `c35762f` tagged `p00-bootstrap-done`
- [x] **P1**: Data model and migrations
  - [x] `alembic upgrade head` creates all 14 tables on an empty PostgreSQL 16 DB
  - [x] `alembic downgrade base` removes all 14 tables and trigger cleanly
  - [x] Test: inserting two businesses with the same `unique_id` fails (`test_duplicate_business_unique_id_fails`)
  - [x] Test: updating `unique_id` on an existing business fails (`test_updating_business_unique_id_fails`)
  - [x] Test: `new_unique_id()` returns 1,000 unique values in `SBR-<8 base32>` format (`test_new_unique_id_1000_unique_valid_format`)
  - [x] Test: `contact` cannot have a duplicate `(business_id, channel, value)` (`test_duplicate_contact_per_business_channel_value_fails`)
- [x] **P2**: Requirement filter, source registry, and compliance gate
  - [x] `POST /queries` creates `requirement_query` and returns 422 on invalid geo/type (`tests/test_filters.py`)
  - [x] Blocked domain (e.g. `linkedin.com`) denied with `blocked_source` (`tests/test_compliance.py::test_check_fetch_decision_table`)
  - [x] Disallowed `robots.txt` path denied with `robots_disallowed` (`tests/test_compliance.py::test_check_fetch_decision_table`)
  - [x] Rate limiter spaces per-domain requests ≥5s using fake clock (`tests/test_compliance.py::test_rate_limiter_spaces_requests_by_five_seconds`)
  - [x] Suppression checks SHA-256 hash without storing raw value (`tests/test_compliance.py::test_suppression_stores_hash_not_raw_value`)
  - [x] 100% of `compliance/` code paths covered by tests (`pytest --cov=app/compliance` → 165/165 statements, 100%)
- [x] **P3**: Scraper pipeline (raw capture)
  - [x] Recorded HTML fixtures create `raw_capture` rows with `source_url`, `fetched_at`, `method`, `content_hash` (`test_pipeline_captures_dedup_images_and_presence`)
  - [x] Disallowed URL in fixtures skipped and logged as denied (`test_pipeline_captures_dedup_images_and_presence`)
  - [x] Re-running on same fixtures does not duplicate captures (`test_pipeline_captures_dedup_images_and_presence`)
  - [x] Images <200px skipped; duplicate images (`imagehash`) stored once (`test_pipeline_captures_dedup_images_and_presence`)
  - [x] Retention job deletes expired captures and files (`test_retention_job_purges_expired_captures_and_files`)
  - [x] No test makes a live network call (`tests/conftest.py` + `test_sockets_are_blocked_in_tests`)
  - [x] Social/listing pages recorded as presence URLs and never fetched (`test_pipeline_captures_dedup_images_and_presence`)
- [x] **P4**: Analysis: raw captures to structured business profile
  - [x] Fixture captures produce a valid `BusinessProfile` with evidence IDs (`test_build_returns_valid_profile_with_evidence`)
  - [x] Profile with a non-null field lacking evidence is rejected (`test_profile_without_evidence_rejected`)
  - [x] Personal emails and phone numbers are redacted from the prompt (`test_personal_data_redacted_from_prompt`)
  - [x] Malformed response retried once, then fails with logged error and no partial save (`test_malformed_response_retried_and_fails_cleanly`)
  - [x] Profile versions are immutable; new run creates version N+1 (`test_profile_versioning_creates_n_plus_1`)
  - [x] Live Gemini call blocked unless `LLM_LIVE=1` is set (`test_gemini_client_blocked_without_llm_live`)
- [ ] **M1 Checkpoint**: Manual review of 1 real query output

## Milestone 2 — Operator and research
- [ ] **P5**: Operator console: filters and EXTRACT button
- [ ] **P6**: Competitor research and PDF report
- [ ] **M2 Checkpoint**: Manual review of 1 real EXTRACT PDF

## Milestone 3 — Builder
- [ ] **P7**: Builder: design system (non-AI)
- [ ] **P8**: Site generator and showcase renderer
- [ ] **P9**: Testing, CI/CD, and hosting
- [ ] **P10**: AI integration where it solves a problem
- [ ] **M3 Checkpoint**: Manual review of 10 generated demo sites

## Milestone 4 — Reach
- [ ] **P11**: Associate: contact extraction and classification
- [ ] **P12**: Outreach: drafts, approval, sending, opt-out, checkout link
- [ ] **P13**: Funnel tracking, hardening, and go-live checklist
