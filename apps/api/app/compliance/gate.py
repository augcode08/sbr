"""Single compliance gate through which every external fetch must pass.

Owns check_fetch(url) enforcing URL validity, source allowlist/blocklist, and robots.txt;
must not perform content scraping or bypass compliance checks.
"""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

from app.compliance.robots import RobotsCache
from app.compliance.source_registry import SourcesConfig, check_domain_status

DenyReason = Literal[
    "allowed",
    "invalid_url",
    "blocked_source",
    "unlisted_source",
    "robots_disallowed",
]


@dataclass(frozen=True)
class Decision:
    """Result of check_fetch(url)."""

    allowed: bool
    reason: DenyReason
    domain: str


def check_fetch(
    url: str,
    *,
    sources: SourcesConfig,
    robots: RobotsCache,
) -> Decision:
    """Evaluate whether url may be fetched under Section 2.1 rules."""
    parsed = urlparse(url.strip())
    domain = parsed.netloc.lower()
    if parsed.scheme not in {"http", "https"} or not domain:
        return Decision(allowed=False, reason="invalid_url", domain=domain)

    status = check_domain_status(domain, sources)
    if status == "blocked":
        return Decision(allowed=False, reason="blocked_source", domain=domain)
    if status == "unlisted":
        return Decision(allowed=False, reason="unlisted_source", domain=domain)

    if not robots.is_allowed(url):
        return Decision(allowed=False, reason="robots_disallowed", domain=domain)

    return Decision(allowed=True, reason="allowed", domain=domain)
