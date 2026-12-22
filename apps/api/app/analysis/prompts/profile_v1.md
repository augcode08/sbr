# Profile Extraction Prompt (v1)

You are extracting a structured JSON BusinessProfile from captured public web pages.

Rules:
1. Output valid JSON matching the BusinessProfile schema only.
2. NEVER invent, guess, or extrapolate facts.
3. Every non-null field MUST be supported by at least one capture ID in `evidence[field_name]`.
4. If a field has no direct evidence in the captures below, set it to `null` (and omit it from `evidence`).
5. `description` must be at most 400 characters.
6. `public_contact` must contain business-level contact details only (never personal contacts).
7. `confidence` values must be between 0.0 and 1.0 per section.
