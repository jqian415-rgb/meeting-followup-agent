"""Fetch public meeting records (IRC/Matrix meetbot logs, plain-text logs, HTML pages) as plain text."""
from __future__ import annotations

import html
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

USER_AGENT = "meeting-followup-agent/0.1 (+https://github.com/jqian415-rgb/meeting-followup-agent)"
MAX_BYTES = 5_000_000
DATE_RE = re.compile(r"(20\d\d|19\d\d)[-_./](\d\d)[-_./](\d\d)")

_BLOCK_TAGS = {"br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "pre", "table", "section", "article"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._skip = 0
        self._href: str | None = None
        self._link_text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self._skip += 1
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._link_text = []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self._skip:
            self._skip -= 1
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._link_text).strip()))
            self._href = None

    def handle_data(self, data):
        if self._skip:
            return
        self.parts.append(data)
        if self._href is not None:
            self._link_text.append(data)


def html_to_text(raw: str) -> tuple[str, list[tuple[str, str]]]:
    p = _TextExtractor()
    p.feed(raw)
    text = html.unescape("".join(p.parts))
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.split("\n")]
    out, blank = [], False
    for ln in lines:
        if not ln:
            if not blank:
                out.append("")
            blank = True
            continue
        out.append(ln)
        blank = False
    return "\n".join(out).strip() + "\n", p.links


def _http_get(url: str, timeout: float = 30.0) -> tuple[str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - http(s) only, checked by caller
        ctype = resp.headers.get("Content-Type", "")
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"{url} is larger than {MAX_BYTES} bytes")
    charset = "utf-8"
    m = re.search(r"charset=([\w-]+)", ctype)
    if m:
        charset = m.group(1)
    return data.decode(charset, errors="replace"), ctype


def _check_url(url: str) -> None:
    if not re.match(r"^https?://", url):
        raise ValueError("only http(s) URLs can be fetched")


def load_text(source: str) -> tuple[str, str]:
    """Return (text, origin) for a local file path or an http(s) URL."""
    if re.match(r"^https?://", source):
        raw, ctype = _http_get(source)
        if "html" in ctype or raw.lstrip().lower().startswith(("<!doctype", "<html")):
            text, _ = html_to_text(raw)
        else:
            text = raw
        return text, source
    path = Path(source).expanduser()
    return path.read_text(encoding="utf-8", errors="replace"), str(path.resolve())


def list_links(index_url: str, pattern: str | None = None) -> list[dict]:
    """List the links on an index page, with any YYYY-MM-DD date found in them, oldest first."""
    _check_url(index_url)
    raw, _ = _http_get(index_url)
    _, links = html_to_text(raw)
    rx = re.compile(pattern) if pattern else None
    seen, out = set(), []
    for href, text in links:
        if not href or href.startswith(("#", "mailto:", "javascript:")):
            continue
        url = urljoin(index_url, href)
        if url in seen:
            continue
        if rx and not (rx.search(url) or rx.search(text)):
            continue
        seen.add(url)
        m = DATE_RE.search(url) or DATE_RE.search(text)
        out.append({"url": url, "text": text[:120], "date": "-".join(m.groups()) if m else None})
    out.sort(key=lambda d: (d["date"] or "", d["url"]))
    return out


def guess_date(text: str, origin: str) -> str | None:
    for s in (origin, text[:2000]):
        m = DATE_RE.search(s)
        if m:
            return "-".join(m.groups())
    return None
