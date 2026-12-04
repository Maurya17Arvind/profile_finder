"""Extract outbound links from an HTML page (anchors and ``rel="me"`` links)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin

MAX_LINKS = 500

logger = logging.getLogger("profilefinder.integrations")


@dataclass(frozen=True)
class PageLink:
    url: str
    rel_me: bool


class _LinkParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.links: dict[str, bool] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "base":
            href = dict(attrs).get("href")
            if href:
                self.base_url = urljoin(self.base_url, href.strip())
            return
        if tag not in ("a", "link") or len(self.links) >= MAX_LINKS:
            return
        values = dict(attrs)
        href = (values.get("href") or "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            return
        rel_me = "me" in (values.get("rel") or "").lower().split()
        if tag == "link" and not rel_me:
            return  # stylesheets, icons, preloads: not links to profiles
        url, _ = urldefrag(urljoin(self.base_url, href))
        if url.startswith(("http://", "https://")):
            self.links[url] = self.links.get(url, False) or rel_me


def extract_links(html: str, base_url: str) -> list[PageLink]:
    parser = _LinkParser(base_url)
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # noqa: BLE001 — malformed HTML: keep whatever was parsed
        logger.info("Stopped parsing malformed HTML from %s", base_url)
    return [PageLink(url, rel_me) for url, rel_me in parser.links.items()]


_URL = re.compile(r"https?://[^\s<>\"')\]]+")


def urls_in(text: str | None, limit: int = 50) -> tuple[str, ...]:
    """Plain-text URLs (e.g. in a channel description), de-duplicated, in order."""
    found = [m.group(0).rstrip(".,;:!?") for m in _URL.finditer(text or "")]
    return tuple(dict.fromkeys(found))[:limit]
