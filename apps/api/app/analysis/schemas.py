"""Pydantic v2 schemas and evidence validator for structured BusinessProfile.

Owns BusinessProfile validation and the 'null when no evidence' rule;
must not call any LLM or access the database.
"""

from pydantic import BaseModel, Field, model_validator

EVIDENCE_TRACKED_FIELDS: tuple[str, ...] = (
    "name",
    "business_type",
    "description",
    "services",
    "location",
    "public_contact",
    "online_presence",
    "languages",
)


class LocationInfo(BaseModel):
    """Published business location details."""

    city: str | None = None
    state: str | None = None
    address: str | None = None


class PublicContactInfo(BaseModel):
    """Business-level public contact details only."""

    email: str | None = None
    phone: str | None = None
    website: str | None = None


class BusinessProfile(BaseModel):
    """Validated structured profile built from raw captures."""

    name: str
    business_type: str
    description: str | None = Field(default=None, max_length=400)
    services: list[str] | None = None
    location: LocationInfo | None = None
    public_contact: PublicContactInfo | None = None
    online_presence: list[str] | None = None
    languages: list[str] | None = None
    evidence: dict[str, list[int]] = Field(default_factory=dict)
    confidence: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_evidence_and_confidence(self) -> "BusinessProfile":
        """Enforce that every non-null tracked field has at least one evidence capture ID."""
        for field_name in EVIDENCE_TRACKED_FIELDS:
            value = getattr(self, field_name)
            if value is not None:
                capture_ids = self.evidence.get(field_name, [])
                if not capture_ids:
                    raise ValueError(
                        f"Field '{field_name}' is non-null but has no evidence capture IDs"
                    )
        for section, score in self.confidence.items():
            if not 0.0 <= score <= 1.0:
                raise ValueError(
                    f"Confidence for '{section}' must be between 0.0 and 1.0, got {score}"
                )
        return self
