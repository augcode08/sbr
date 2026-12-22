"""Business profile builder with PII redaction, validation, retry, and versioning.

Owns analysis.profile_builder.build(business_id) -> BusinessProfile;
must not scrape websites, invent ungrounded facts, or send outreach.
"""

import logging
import re
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis.llm_client import LLMClient
from app.analysis.schemas import BusinessProfile
from app.core.config import settings
from app.store.models import Business, RawCapture
from app.store.models import BusinessProfile as BusinessProfileRow

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "profile_v1.md"

PERSONAL_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@(?:gmail\.com|yahoo\.com|yahoo\.co\.in|outlook\.com|hotmail\.com|icloud\.com|proton\.me)\b",
    re.IGNORECASE,
)
PHONE_RE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b")


class ProfileBuildError(Exception):
    """Raised when profile generation fails after retry without saving partial state."""


def redact_personal_data(text: str) -> str:
    """Remove personal emails and personal phone numbers before sending text to an LLM."""
    redacted = PERSONAL_EMAIL_RE.sub("[REDACTED_PERSONAL_EMAIL]", text)
    return PHONE_RE.sub("[REDACTED_PHONE]", redacted)


def _load_prompt_template() -> str:
    """Read the versioned v1 prompt template."""
    return PROMPT_PATH.read_text(encoding="utf-8")


def _render_prompt(business: Business, captures: list[RawCapture], store_dir: Path) -> str:
    """Build the redacted prompt containing capture IDs and raw text."""
    parts = [
        _load_prompt_template(),
        f"\nBusiness: {business.name} (type={business.business_type}, "
        f"city={business.city}, state={business.state})",
        "\nCaptures:",
    ]
    for cap in captures:
        if cap.kind != "text":
            continue
        file_path = store_dir / cap.content_ref
        raw_text = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
        parts.append(
            f"\n--- Capture ID {cap.id} (url={cap.url}) ---\n"
            f"{redact_personal_data(raw_text)}"
        )
    return "\n".join(parts)


def _validate_capture_ids(profile: BusinessProfile, valid_ids: set[int]) -> None:
    """Ensure every referenced evidence capture ID belongs to this business."""
    for field_name, ids in profile.evidence.items():
        unknown = [cid for cid in ids if cid not in valid_ids]
        if unknown:
            raise ValueError(
                f"Evidence for '{field_name}' references unknown capture IDs: {unknown}"
            )


def build(
    business_id: int,
    *,
    session: Session,
    llm_client: LLMClient,
    raw_store_path: Path | None = None,
    model_name: str = "gemini-2.5-flash",
) -> BusinessProfile:
    """Build, validate, and persist an immutable BusinessProfile version."""
    business = session.get(Business, business_id)
    if business is None:
        raise ValueError(f"Business {business_id} not found")

    captures = list(
        session.scalars(
            select(RawCapture)
            .where(RawCapture.business_id == business_id)
            .order_by(RawCapture.id)
        )
    )
    if not captures:
        raise ValueError(f"No raw captures found for business {business_id}")

    store_dir = raw_store_path or Path(settings.raw_store_path)
    prompt = _render_prompt(business, captures, store_dir)
    valid_ids = {cap.id for cap in captures}

    last_error: Exception | None = None
    profile: BusinessProfile | None = None
    for attempt in range(2):
        raw_json = llm_client.generate_json(prompt, BusinessProfile)
        try:
            candidate = BusinessProfile.model_validate_json(raw_json)
            _validate_capture_ids(candidate, valid_ids)
            profile = candidate
            break
        except (ValidationError, ValueError) as exc:
            last_error = exc
            logger.warning(
                "profile_validation_failed",
                extra={"business_id": business_id, "attempt": attempt + 1, "error": str(exc)},
            )

    if profile is None:
        raise ProfileBuildError(
            f"Failed to build valid BusinessProfile after retry: {last_error}"
        ) from last_error

    max_ver = session.scalar(
        select(func.coalesce(func.max(BusinessProfileRow.version), 0)).where(
            BusinessProfileRow.business_id == business_id
        )
    )
    next_version = int(max_ver or 0) + 1
    row = BusinessProfileRow(
        business_id=business_id,
        version=next_version,
        data=profile.model_dump(),
        model_name=model_name,
    )
    session.add(row)
    session.commit()
    return profile
