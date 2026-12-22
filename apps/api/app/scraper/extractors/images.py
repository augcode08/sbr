"""HTML image extractor with compliance-gated download, size filter, and imagehash.

Owns finding <img> URLs, filtering images under 200px, and computing perceptual hashes;
must not reuse scraped images in generated sites.
"""

import hashlib
import io
import logging
from dataclasses import dataclass
from urllib.parse import urljoin

import imagehash
from PIL import Image, UnidentifiedImageError
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from app.scraper.fetchers.http import FetchDeniedError, HttpFetcher

logger = logging.getLogger(__name__)

MIN_IMAGE_DIMENSION_PX = 200


@dataclass(frozen=True)
class ExtractedImage:
    """Validated image >= 200px with perceptual hash and SHA-256."""

    url: str
    content: bytes
    phash: str
    content_hash: str
    ext: str


def find_image_urls(html: str, base_url: str) -> list[str]:
    """Return deduplicated absolute image URLs from <img> tags."""
    tree = HTMLParser(html)
    urls: list[str] = []
    seen: set[str] = set()
    for img in tree.css("img"):
        src = img.attributes.get("src")
        if not src or src.strip().startswith("data:"):
            continue
        abs_url = urljoin(base_url, src.strip())
        if abs_url not in seen:
            seen.add(abs_url)
            urls.append(abs_url)
    return urls


async def extract_images(
    html: str,
    base_url: str,
    fetcher: HttpFetcher,
) -> list[ExtractedImage]:
    """Download images through the compliance gate, skip <200px, and deduplicate by phash."""
    results: list[ExtractedImage] = []
    seen_phashes: set[str] = set()

    for img_url in find_image_urls(html, base_url):
        try:
            fetched = await fetcher.fetch(img_url)
        except FetchDeniedError:
            continue

        try:
            with Image.open(io.BytesIO(fetched.content)) as pil_img:
                width, height = pil_img.size
                if width < MIN_IMAGE_DIMENSION_PX or height < MIN_IMAGE_DIMENSION_PX:
                    logger.info("image_too_small", extra={"url": img_url, "w": width, "h": height})
                    continue
                phash = str(imagehash.phash(pil_img))
                fmt = (pil_img.format or "png").lower()
        except (UnidentifiedImageError, OSError):
            continue

        if phash in seen_phashes:
            continue
        seen_phashes.add(phash)
        content_hash = hashlib.sha256(fetched.content).hexdigest()
        results.append(
            ExtractedImage(
                url=img_url,
                content=fetched.content,
                phash=phash,
                content_hash=content_hash,
                ext=fmt,
            )
        )
    return results
