"""robots.txt fetcher, 24-hour cache, and path allowance check.

Owns robots.txt compliance per Section 2.1;
must not bypass disallowed paths or fetch non-robots content.
"""

import logging
import time
from collections.abc import Callable
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = "SBRBot/0.1 (+https://augmencord.example/sbr-bot)"
ROBOTS_CACHE_TTL_SECONDS = 86400.0

RobotsFetcher = Callable[[str], str | None]


def _parse_robots(robots_url: str, body: str | None) -> RobotFileParser:
    """Parse robots.txt text into a RobotFileParser (allow all if 404/None)."""
    parser = RobotFileParser()
    parser.set_url(robots_url)
    if body is None:
        parser.parse([])
    else:
        parser.parse(body.splitlines())
    return parser


class RobotsCache:
    """Per-domain robots.txt cache with 24-hour TTL and injectable clock/fetcher."""

    def __init__(
        self,
        fetcher: RobotsFetcher,
        *,
        clock: Callable[[], float] = time.monotonic,
        ttl_seconds: float = ROBOTS_CACHE_TTL_SECONDS,
        user_agent: str = DEFAULT_USER_AGENT,
    ) -> None:
        self._fetcher = fetcher
        self._clock = clock
        self._ttl_seconds = ttl_seconds
        self._user_agent = user_agent
        self._cache: dict[str, tuple[float, RobotFileParser]] = {}

    def is_allowed(self, url: str) -> bool:
        """Return True if url is permitted by the domain's robots.txt."""
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        now = self._clock()

        cached = self._cache.get(domain)
        if cached is not None and (now - cached[0]) < self._ttl_seconds:
            parser = cached[1]
        else:
            robots_url = f"{parsed.scheme}://{domain}/robots.txt"
            body = self._fetcher(robots_url)
            parser = _parse_robots(robots_url, body)
            self._cache[domain] = (now, parser)

        allowed = parser.can_fetch(self._user_agent, url)
        if not allowed:
            logger.info("robots_disallowed", extra={"domain": domain, "path": parsed.path})
        return allowed
