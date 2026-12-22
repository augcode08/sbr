"""Playwright browser fetcher for sources marked needs_js: true.

Owns optional JS-rendered fetching behind the compliance gate;
must not run in CI or bypass compliance/gate.py.
"""

import os
from urllib.parse import urlparse

from app.compliance.gate import check_fetch
from app.compliance.rate_limit import DomainRateLimiter
from app.compliance.robots import DEFAULT_USER_AGENT, RobotsCache
from app.compliance.source_registry import SourcesConfig
from app.scraper.fetchers.http import FetchDeniedError, FetchResult


def is_browser_enabled() -> bool:
    """Return True only when Playwright is explicitly enabled and not in CI."""
    if os.environ.get("CI", "").lower() == "true":
        return False
    return os.environ.get("PLAYWRIGHT_ENABLED") == "1"


async def fetch_with_browser(
    url: str,
    *,
    sources: SourcesConfig,
    robots: RobotsCache,
    rate_limiter: DomainRateLimiter,
) -> FetchResult:
    """Fetch a JS-rendered page through the compliance gate when enabled."""
    if not is_browser_enabled():
        raise RuntimeError("Browser fetcher is disabled in CI or without PLAYWRIGHT_ENABLED=1")

    decision = check_fetch(url, sources=sources, robots=robots)
    if not decision.allowed:
        raise FetchDeniedError(decision)

    domain = urlparse(url).netloc.lower()
    await rate_limiter.acquire(domain)

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page(user_agent=DEFAULT_USER_AGENT)
            response = await page.goto(url, wait_until="networkidle")
            html = await page.content()
            status_code = response.status if response is not None else 200
            return FetchResult(
                url=url,
                status_code=status_code,
                content=html.encode("utf-8"),
                method="browser",
            )
        finally:
            await browser.close()
