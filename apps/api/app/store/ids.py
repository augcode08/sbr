"""Unique identifier generator for businesses.

Owns generation of immutable SBR-<8 base32> identifiers;
must not access the database or mutate existing records.
"""

import secrets

# Crockford base32 alphabet (32 characters, excludes I, L, O, U)
CROCKFORD_BASE32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
UNIQUE_ID_PREFIX = "SBR-"
UNIQUE_ID_RANDOM_LEN = 8


def new_unique_id() -> str:
    """Return a new unique_id in the format SBR-XXXXXXXX (Crockford base32)."""
    suffix = "".join(secrets.choice(CROCKFORD_BASE32) for _ in range(UNIQUE_ID_RANDOM_LEN))
    return f"{UNIQUE_ID_PREFIX}{suffix}"
