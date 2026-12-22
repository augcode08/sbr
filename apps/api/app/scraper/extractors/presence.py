"""Online presence link extractor (URLs only, never fetched).

Owns detecting links to official social and directory pages in HTML;
must never fetch social or listing URLs.
"""

from urllib.parse import urljoin, urlparse

from selectolax.lexbor import LexborHTMLParser as HTMLParser

PRESENCE_DOMAINS: frozenset[str] = frozenset(
    {
        "linkedin.com",
        "instagram.com",
        "facebook.com",
        "twitter.com",
        "x.com",
        "youtube.com",
        "justdial.com",
        "indiamart.com",
        "sulekha.com",
    }
)


def _is_presence_host(host: str) -> bool:
    """Return True if host matches or is a subdomain of a known presence domain."""
    clean = host.lower()
    return any(clean == dom or clean.endswith(f".{dom}") for dom in PRESENCE_DOMAINS)


def extract_presence_urls(html: str, base_url: str) -> list[str]:
    """Return deduplicated social/listing URLs found in <a> tags without fetching them."""
    tree = HTMLParser(html)
    found: list[str] = []
    seen: set[str] = set()
    for anchor in tree.css("a[href]"):
        href = anchor.attributes.get("href")
        if not href:
            continue
        abs_url = urljoin(base_url, href.strip())
        parsed = urlparse(abs_url)
        if (
            parsed.scheme in {"http", "https"}
            and _is_presence_host(parsed.netloc)
            and abs_url not in seen
        ):
            seen.add(abs_url)
            found.append(abs_url)
    return found
