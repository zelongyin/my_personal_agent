"""HTML → text and link extraction for mail bodies. Stdlib only."""
from __future__ import annotations

import re
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlparse

BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "section", "article", "table", "ul", "ol"}
SKIP = {"script", "style", "head", "title", "noscript"}
STRIKE = {"s", "strike", "del"}  # crossed out: kept as ~~text~~, so a moved time reads "~~9:00 AM~~ 10:00 AM" (2026-12-07)
STRIKE_STYLE = re.compile(r"text-decoration(?:-line)?\s*:[^;]*line-through", re.I)
VOID = {"br", "img", "hr", "meta", "link", "input", "wbr", "col", "area", "base", "source", "track"}
NOISE_TEXT = re.compile(r"unsubscribe|manage (your )?(preferences|subscription)|view (this|in) browser|privacy|terms|update (your )?profile|"
                        r"^(read more|learn more|click here|here|more|open|view|share|tweet|forward|download|sign ?in|log ?in)\.?$", re.I)
NOISE_HOST = re.compile(r"(^|\.)(facebook|twitter|x|linkedin|instagram|youtube|t|google|apple|threads|bsky)\.(com|app|co)$|"
                        r"(^|\.)(mailchimp|list-manage|substack|beehiiv|sendgrid|hubspot|mailgun)\.(com|net)$", re.I)


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0
        self.links: list[dict] = []
        self._a: dict | None = None
        self.open: dict[str, int] = {}          # tag -> how many are open, to close a crossed-out span at its own end
        self.strikes: list[tuple[str, int]] = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        if tag in BLOCK:
            self.parts.append("\n")
        if tag not in VOID:
            depth = self.open[tag] = self.open.get(tag, 0) + 1
            if not self.skip and (tag in STRIKE or STRIKE_STYLE.search(dict(attrs).get("style") or "")):
                self.strikes.append((tag, depth))
                self.parts.append("~~")
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self._a = {"href": href.strip(), "text": []}

    def handle_endtag(self, tag):
        depth = self.open.get(tag, 0)
        if self.strikes and self.strikes[-1] == (tag, depth):
            self.strikes.pop()
            self.parts.append("~~")
        if depth:
            self.open[tag] = depth - 1
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag in BLOCK:
            self.parts.append("\n")
        if tag == "a" and self._a is not None:
            text = " ".join("".join(self._a["text"]).split())
            if self._a["href"].startswith(("http://", "https://")):
                self.links.append({"href": self._a["href"], "text": text, "pos": len(self.parts)})
            self._a = None

    def handle_data(self, data):
        if self.skip:
            return
        self.parts.append(data)
        if self._a is not None:
            self._a["text"].append(data)


def parse_html(html: str) -> tuple[str, list[dict]]:
    """(plain text, links). Text keeps paragraph breaks; links carry anchor text and an index into the text parts."""
    p = _Text()
    try:
        p.feed(html or "")
        p.close()
    except Exception:  # noqa: BLE001 - malformed HTML: keep whatever was parsed
        pass
    p.parts += ["~~"] * len(p.strikes)  # a crossed-out part the mail never closed
    text = unescape("".join(p.parts))
    text = re.sub(r"~~(\s*)~~", r"\1", text)  # nothing crossed out: no marks
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    for lk in p.links:
        ctx = "".join(p.parts[lk["pos"]: lk["pos"] + 12])
        lk["context"] = " ".join(ctx.split())[:300]
    return text, p.links


def html_to_text(html: str) -> str:
    return parse_html(html)[0]


def article_links(links: list[dict], sender_domain: str = "", max_links: int = 20) -> list[dict]:
    """Keep links that look like articles: a real headline as anchor text, not nav/footer/social noise."""
    out, seen = [], set()
    for lk in links:
        text = lk.get("text", "")
        href = lk["href"]
        host = (urlparse(href).hostname or "").lower()
        if len(text.split()) < 4 or len(text) > 220 or NOISE_TEXT.search(text):
            continue
        if NOISE_HOST.search(host) or href.lower().startswith("mailto:"):
            continue
        key = (text.lower(), href.split("?")[0])
        if key in seen:
            continue
        seen.add(key)
        out.append({"href": href, "title": text, "context": lk.get("context", "")})
        if len(out) >= max_links:
            break
    return out


def snippet(text: str, n: int = 1500) -> str:
    text = " ".join((text or "").split())
    return text[:n]
