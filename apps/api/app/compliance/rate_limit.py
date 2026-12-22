"""Per-domain async rate limiter enforcing Section 2.1 request spacing.

Owns per-domain request pacing (default 1 request per 5 seconds);
must not make HTTP requests itself.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable

DEFAULT_MIN_INTERVAL_SECONDS = 5.0

AsyncSleeper = Callable[[float], Awaitable[None]]


class DomainRateLimiter:
    """Async per-domain rate limiter with injectable clock and sleeper."""

    def __init__(
        self,
        *,
        min_interval_seconds: float = DEFAULT_MIN_INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleeper: AsyncSleeper = asyncio.sleep,
    ) -> None:
        self._min_interval = min_interval_seconds
        self._clock = clock
        self._sleeper = sleeper
        self._last_request: dict[str, float] = {}

    async def acquire(self, domain: str) -> float:
        """Wait if needed to maintain min_interval_seconds for domain; return waited seconds."""
        key = domain.strip().lower()
        now = self._clock()
        last = self._last_request.get(key)
        waited = 0.0
        if last is not None:
            elapsed = now - last
            remaining = self._min_interval - elapsed
            if remaining > 0:
                await self._sleeper(remaining)
                waited = remaining
                now = self._clock()
        self._last_request[key] = now
        return waited
