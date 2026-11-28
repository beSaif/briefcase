"""The ruling as bger.ch shows it, for the decision view.

The crawler keeps each ruling's page (data/<pool>/raw/docs/<id>.html, bger.ch / entscheidsuche.ch
markup: one div.para per line). This turns it into plain data the UI builds DOM from, so no
markup from outside ever reaches innerHTML: paragraphs of text runs, each run marked bold /
italic / superscript, an article reference, or a link to a cited BGE on search.bger.ch.

Every paragraph also says which part of the ruling it belongs to (rubrum, facts, considerations,
dispositive), and a numbered consideration ("4.4.3.") carries its number, so a citation in a
summary can find and mark its passage.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, NavigableString, Tag

from bger.parse import _HEADING_CONSIDERATIONS, _HEADING_DISPOSITIVE, _HEADING_FACTS

from .. import config

BGER = "https://search.bger.ch/ext/eurospider/live/de/php/aza/http/"
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
_NUM = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,5})\.$")      # "4.", "4.4.3."
_FACT = re.compile(r"^([A-Z](?:\.[a-z]{1,2})?)\.$")          # "A.", "A.a."
_STYLE = {"b": "b", "strong": "b", "i": "i", "em": "i", "u": "u", "sup": "sup", "sub": "sub"}


def path_of(did: str) -> Path | None:
    """The stored page of a decision, looked up in every pool's crawl."""
    if not _ID.match(did) or ".." in did:
        return None
    for p in sorted(config.DATA_DIR.glob(f"*/raw/docs/{did}.html")):
        return p
    return None


def _href(raw: str) -> str | None:
    """Absolute https link on bger.ch, or None (no javascript:, no other hosts)."""
    raw = raw.strip()
    if raw.startswith("/php/"):   # entscheidsuche.ch copies bger's links without their /ext/eurospider/... root
        raw = BGER.split("/php/")[0] + raw
    url = urljoin(BGER, raw)
    u = urlparse(url)
    return url if u.scheme == "https" and u.hostname and u.hostname.endswith("bger.ch") else None


def _runs(node: Tag) -> list[dict]:
    """Text runs of one paragraph; neighbours with the same style are merged."""
    out: list[dict] = []

    def emit(text: str, style: tuple[str, ...], ref: str | None, href: str | None) -> None:
        text = re.sub(r"\s+", " ", text)
        if not text:
            return
        run = {"t": text, **{s: 1 for s in style}}
        if ref:
            run["ref"] = ref
        if href:
            run["href"] = href
        if out and {k: v for k, v in out[-1].items() if k != "t"} == {k: v for k, v in run.items() if k != "t"}:
            out[-1]["t"] += text
        else:
            out.append(run)

    def walk(el: Tag, style: tuple[str, ...], ref: str | None, href: str | None) -> None:
        for ch in el.children:
            if isinstance(ch, NavigableString):
                if ch.__class__.__name__ in ("Comment", "Doctype", "CData", "ProcessingInstruction"):
                    continue
                emit(str(ch), style, ref, href)
            elif isinstance(ch, Tag):
                name = ch.name.lower()
                if name in ("script", "style", "img", "artref"):
                    continue          # <artref> are empty start/end markers next to span.artref
                if name == "br":
                    emit(" ", style, ref, href)
                    continue
                s, r, hr = style, ref, href
                if name in _STYLE and _STYLE[name] not in s:
                    s = (*s, _STYLE[name])
                classes = ch.get("class") or []
                if name == "span" and "artref" in classes:
                    r = "art"
                if name == "a" and ch.get("href"):
                    hr = _href(ch["href"])
                    r = "bge" if hr and "bgeref_id" in classes else ("link" if hr else r)
                walk(ch, s, r, hr)

    walk(node, (), None, None)
    if out:
        out[0]["t"] = out[0]["t"].lstrip()
        out[-1]["t"] = out[-1]["t"].rstrip()
    return [r for r in out if r["t"]]


def parse(html: str) -> list[dict]:
    """Paragraphs of the ruling: {"sec", "runs", optional "n" | "fact" | "head" | "gap" | "logo"}."""
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one("#highlight_content .content") or soup.select_one("div.content")
    if content is None:
        return []
    paras: list[dict] = []
    sec = "header"
    for div in content.select("div.para"):
        # the court's logo under the rubrum: kept as a mark, the UI draws its own copy (no outside image)
        if any((img.get("src") or "").endswith("/bger_logo.png") for img in div.find_all("img")):
            paras.append({"sec": sec, "logo": 1, "runs": []})
            continue
        runs = _runs(div)
        text = "".join(r["t"] for r in runs).strip()
        if not text:
            if paras and not paras[-1].get("gap"):
                paras.append({"sec": sec, "gap": 1, "runs": []})
            continue
        p: dict = {"sec": sec, "runs": runs}
        if sec == "header" and _HEADING_FACTS.match(text):
            sec = p["sec"] = "facts"; p["head"] = 1
        elif sec in ("header", "facts") and _HEADING_CONSIDERATIONS.match(text):
            sec = p["sec"] = "considerations"; p["head"] = 1
        elif sec in ("header", "facts", "considerations") and _HEADING_DISPOSITIVE.match(text):
            sec = p["sec"] = "dispositive"; p["head"] = 1
        # the number is the paragraph's leading bold run: "<b>4.4.3.</b> Text" or "<b>4.</b>" alone
        lead = runs[0]["t"].strip() if runs and runs[0].get("b") else ""
        if sec == "considerations" and (m := _NUM.match(lead)):
            p["n"] = m.group(1)
        elif sec == "facts" and (m := _FACT.match(lead)):
            p["fact"] = m.group(1)
        paras.append(p)
    while paras and paras[0].get("gap"):
        paras.pop(0)
    while paras and paras[-1].get("gap"):
        paras.pop()
    return paras


def load(did: str) -> list[dict] | None:
    p = path_of(did)
    if p is None:
        return None
    raw = p.read_bytes()
    try:
        html = raw.decode("utf-8")
    except UnicodeDecodeError:
        html = raw.decode("cp1252", errors="replace")
    return parse(html) or None
