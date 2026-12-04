"""Draft a knowledge base from a client's website. ALWAYS review the result by hand.

  python -m scripts.import_website https://www.example.dk bager-hansen [max_pages]

Crawls pages on the same domain, extracts headings and text, and writes
clients/<id>/knowledge_draft.yaml with one entry per section. Clean it up, then copy the
good entries into knowledge.yaml. Only use it on sites your client owns and has asked you to use.
"""
from __future__ import annotations

import re
import sys
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urljoin, urldefrag, urlparse

import httpx
import yaml

from app.config import CLIENTS_DIR

SKIP_TAGS = {"script", "style", "nav", "footer", "noscript", "svg", "form"}


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.sections = [], []
        self._skip, self._heading, self._title, self._buf = 0, None, "", []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in ("h1", "h2", "h3") and not self._skip:
            self._flush()
            self._heading = []

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        if tag in ("h1", "h2", "h3") and self._heading is not None:
            self._title = " ".join(self._heading).strip()
            self._heading = None

    def handle_data(self, data):
        if self._skip:
            return
        text = re.sub(r"\s+", " ", data).strip()
        if not text:
            return
        (self._heading if self._heading is not None else self._buf).append(text)

    def _flush(self):
        body = " ".join(self._buf).strip()
        if self._title and len(body) > 40:
            self.sections.append((self._title, body))
        self._buf = []

    def close(self):
        self._flush()
        super().close()


def slug(s: str) -> str:
    s = s.lower().translate(str.maketrans("æøå", "aoa"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "afsnit"


def main(start: str, client_id: str, max_pages: int = 30) -> None:
    host = urlparse(start).netloc
    seen, queue, entries, ids = set(), deque([start]), [], set()
    with httpx.Client(timeout=15, follow_redirects=True, headers={"User-Agent": "Kundeassistent-import"}) as http:
        while queue and len(seen) < max_pages:
            url = urldefrag(queue.popleft())[0]
            if url in seen:
                continue
            seen.add(url)
            try:
                r = http.get(url)
            except httpx.HTTPError:
                continue
            if "text/html" not in r.headers.get("content-type", ""):
                continue
            p = Extractor()
            p.feed(r.text)
            p.close()
            for title, body in p.sections:
                eid = slug(title)
                while eid in ids:
                    eid += "-2"
                ids.add(eid)
                entries.append({"id": eid, "title": title, "keywords": "", "text": body[:1200], "kilde": url})
            for href in p.links:
                nxt = urljoin(url, href)
                if urlparse(nxt).netloc == host and not re.search(r"\.(pdf|jpg|png|zip)$", nxt, re.I):
                    queue.append(nxt)
            print(f"{len(seen):>3} {url} ({len(p.sections)} afsnit)")

    out = CLIENTS_DIR / client_id / "knowledge_draft.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# UDKAST: gennemgå, ret og flyt de gode afsnit til knowledge.yaml\n"
                   + yaml.safe_dump(entries, allow_unicode=True, sort_keys=False, width=100), encoding="utf-8")
    print(f"\n{len(entries)} afsnit fra {len(seen)} sider -> {out}")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit("Brug: python -m scripts.import_website <url> <client-id> [max_pages]")
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) == 4 else 30)
