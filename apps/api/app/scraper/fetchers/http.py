"""Compliance-gated async HTTP fetcher with backoff retries.

Owns HTTP GET fetching through compliance/gate.py and DomainRateLimiter;
must not bypass robots.txt, blocked sources, or rate limits.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.compliance.gate import Decision, check_fetch
from app.compliance.rate_limit import DomainRateLimiter
from app.compliance.robots import DEFAULT_USER_AGENT, RobotsCache
from app.compliance.source_registry import SourcesConfig

logger = logging.getLogger(__name__)

AsyncSleeper = Callable[[float], Awaitable[None]]


@dataclass(frozen=True)
class FetchResult:
    """Result of a permitted HTTP fetch."""

    url: str
    status_code: int
    content: bytes
    method: str = "http"

    @property
    def text(self) -> str:
        """Decode response bytes as UTF-8 with replacement for invalid sequences."""
        return self.content.decode("utf-8", errors="replace")


class FetchDeniedError(Exception):
    """Raised when compliance/gate.py denies a URL."""

    def __init__(self, decision: Decision) -> None:
        self.decision = decision
        super().__init__(f"Fetch denied for {decision.domain}: {decision.reason}")


class HttpFetcher:
    """Compliance-gated httpx fetcher with identifiable User-Agent and backoff."""

    def __init__(
        self,
        *,
        sources: SourcesConfig,
        robots: RobotsCache,
        rate_limiter: DomainRateLimiter,
        transport: httpx.AsyncBaseTransport | None = None,
        sleeper: AsyncSleeper = asyncio.sleep,
        max_retries: int = 2,
        base_backoff_seconds: float = 1.0,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._sources = sources
        self._robots = robots
        self._rate_limiter = rate_limiter
        self._transport = transport
        self._sleeper = sleeper
        self._max_retries = max_retries
        self._base_backoff = base_backoff_seconds
        self._timeout = timeout_seconds

    async def fetch(self, url: str) -> FetchResult:
        """Validate url via compliance gate, pace by domain, and fetch with retries."""
        decision = check_fetch(url, sources=self._sources, robots=self._robots)
        if not decision.allowed:
            logger.warning(
                "fetch_denied",
                extra={"domain": decision.domain, "reason": decision.reason},
            )
            raise FetchDeniedError(decision)

        domain = urlparse(url).netloc.lower()
        headers = {"User-Agent": DEFAULT_USER_AGENT}
        async with httpx.AsyncClient(
            transport=self._transport,
            timeout=self._timeout,
            headers=headers,
            follow_redirects=False,
        ) as client:
            for attempt in range(self._max_retries + 1):
                await self._rate_limiter.acquire(domain)
                resp = await client.get(url)
                if resp.status_code != 429 and resp.status_code < 500:
                    resp.raise_for_status()
                    return FetchResult(
                        url=url,
                        status_code=resp.status_code,
                        content=resp.content,
                        method="http",
                    )
                if attempt < self._max_retries:
                    delay = self._base_backoff * (2**attempt)
                    logger.info(
                        "fetch_retry",
                        extra={"domain": domain, "status": resp.status_code, "delay": delay},
                    )
                    await self._sleeper(delay)
            resp.raise_for_status()
        raise RuntimeError("Unreachable fetch loop exit")
