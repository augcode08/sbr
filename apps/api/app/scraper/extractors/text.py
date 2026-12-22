"""HTML text extractor using selectolax.

Owns extracting title, meta description, visible text, and raw contact-like blocks;
must not classify personal data or call any LLM.
"""

import re
from dataclasses import dataclass

from selectolax.lexbor import LexborHTMLParser as HTMLParser

CONTACT_HINT_RE = re.compile(r"(@|tel:|mailto:|\+91|\bcontact\b|\bphone\b|\bemail\b)", re.I)


@dataclass(frozen=True)
class ExtractedText:
    """Raw text extraction output from an HTML document."""

    title: str | None
    meta_description: str | None
    visible_text: str
    contact_blocks: list[str]


def extract_text(html: str) -> ExtractedText:
    """Extract title, meta description, visible text, and raw contact-like blocks."""
    tree = HTMLParser(html)
    title_node = tree.css_first("title")
    title = title_node.text(strip=True) if title_node is not None else None
    if title == "":
        title = None

    meta_description: str | None = None
    meta_node = tree.css_first('meta[name="description"]')
    if meta_node is not None:
        raw_desc = meta_node.attributes.get("content")
        if raw_desc is not None and raw_desc.strip():
            meta_description = raw_desc.strip()

    for tag in tree.css("script, style, noscript"):
        tag.decompose()

    contact_blocks: list[str] = []
    seen_blocks: set[str] = set()
    for node in tree.css("p, li, address, footer, div.contact, section.contact"):
        block = " ".join(node.text(separator=" ", strip=True).split())
        if block and CONTACT_HINT_RE.search(block) and block not in seen_blocks:
            seen_blocks.add(block)
            contact_blocks.append(block)

    body = tree.body
    raw_visible = body.text(separator=" ", strip=True) if body is not None else tree.text()
    visible_text = " ".join(raw_visible.split())

    return ExtractedText(
        title=title,
        meta_description=meta_description,
        visible_text=visible_text,
        contact_blocks=contact_blocks,
    )
