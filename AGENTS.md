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
