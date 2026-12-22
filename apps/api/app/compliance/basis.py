"""Legal basis validation for contact storage and outreach eligibility.

Owns Section 2.2 basis enforcement;
must not approve or send outreach messages.
"""

ALLOWED_BASES: frozenset[str] = frozenset(
    {"public_business_listing", "consent_given", "none"}
)


def validate_basis(basis: str) -> str:
    """Validate that basis is one of the allowed DPDP basis values."""
    cleaned = basis.strip().lower()
    if cleaned not in ALLOWED_BASES:
        raise ValueError(f"Invalid basis '{basis}'. Allowed: {sorted(ALLOWED_BASES)}")
    return cleaned


def is_outreach_eligible(*, basis: str, is_personal: bool) -> bool:
    """Return True only if contact has a valid non-none basis and meets MVP rules."""
    validated = validate_basis(basis)
    if validated == "none":
        return False
    return not (is_personal and validated != "consent_given")
