"""Requirement filter validation and POST /queries endpoint.

Owns Stage 1 validation of Indian geo locations and controlled business types;
must not perform scraping or external HTTP calls.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, cast

import yaml
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.store.db import get_db
from app.store.models import RequirementQuery

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "business_types.yaml"

router = APIRouter(tags=["queries"])


class RequirementConfig(BaseModel):
    """Controlled geo and business type allowlists loaded from YAML."""

    business_types: list[str]
    indian_states: list[str]
    indian_cities: dict[str, str]


class QueryCreateRequest(BaseModel):
    """Input payload for POST /queries."""

    geo: str = Field(min_length=2, max_length=255)
    business_type: str = Field(min_length=2, max_length=100)


class QueryResponse(BaseModel):
    """Serialized requirement_query record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    geo: str
    business_type: str
    created_at: datetime


def load_requirement_config(path: Path = CONFIG_PATH) -> RequirementConfig:
    """Load controlled business types and Indian geos from YAML."""
    raw = cast(dict[str, Any], yaml.safe_load(path.read_text(encoding="utf-8")))
    return RequirementConfig.model_validate(raw)


def validate_requirement(
    geo: str,
    business_type: str,
    config: RequirementConfig | None = None,
) -> tuple[str, str]:
    """Validate geo and business_type against controlled Indian lists."""
    cfg = config or load_requirement_config()
    normalized_type = business_type.strip().lower()
    if normalized_type not in cfg.business_types:
        raise ValueError(
            f"Unsupported business_type '{business_type}'. "
            f"Allowed: {', '.join(cfg.business_types)}"
        )

    cleaned_geo = geo.strip()
    city_map = {k.lower(): k for k in cfg.indian_cities}
    state_map = {s.lower(): s for s in cfg.indian_states}

    parts = [p.strip() for p in cleaned_geo.split(",") if p.strip()]
    if len(parts) == 1 and parts[0].lower() in state_map:
        return state_map[parts[0].lower()], normalized_type
    if len(parts) == 1 and parts[0].lower() in city_map:
        city = city_map[parts[0].lower()]
        return f"{city}, {cfg.indian_cities[city]}", normalized_type
    if len(parts) == 2 and parts[0].lower() in city_map:
        city = city_map[parts[0].lower()]
        expected_state = cfg.indian_cities[city]
        if parts[1].lower() == expected_state.lower():
            return f"{city}, {expected_state}", normalized_type

    raise ValueError(f"Unsupported Indian geo '{geo}'. Provide a valid Indian city or state.")


@router.post("/queries", response_model=QueryResponse, status_code=status.HTTP_201_CREATED)
def create_query(
    payload: QueryCreateRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> RequirementQuery:
    """Validate and persist a requirement_query."""
    try:
        geo, business_type = validate_requirement(payload.geo, payload.business_type)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    record = RequirementQuery(geo=geo, business_type=business_type)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
