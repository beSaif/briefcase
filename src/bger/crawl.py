"""Step 1: crawl bger.ch decisions in a date window.

By default, walks the daily "Neue Entscheide" lists on bger.ch, builds an index of
every decision published in the window (publication date, subject area, BGE star),
then downloads and parses each decision's full text. Everything is cached under
the output directory, so re-runs only fetch what is missing.

With ``--by-decision-date``, selects decisions by decision date from the
entscheidsuche.ch listing instead (no bger.ch requests); ``bger-enrich`` then adds
the list metadata. This is how the project defines a quarter, matching Suva's own
list: the Q2 2026 test pool is ``data/q2-2026-decided``.

Full texts come from entscheidsuche.ch by default: an open-data mirror of Swiss
court decisions that holds the same bger.ch HTML. That keeps the load on
bger.ch to one request per day in the window. Decisions missing from the mirror
fall back to bger.ch. Use ``--source bger`` to fetch everything from bger.ch.

Output layout (default ``data/``, which is git-ignored):

    data/index.jsonl              one line per published decision (metadata)
    data/decisions/<docid>.json   parsed decision (header, facts, considerations, ...)
    data/raw/news/<date>.html     cached daily list pages
    data/raw/docs/<docid>.html    cached decision pages
    data/raw/entscheidsuche_CH_BGer_listing.html   cached mirror file listing (shared)

Usage:

    uv run bger-crawl --by-decision-date --since 2026-04-01 --until 2026-06-30 --out data/q2-2026-decided
    uv run bger-crawl --since 2026-04-01 --until 2026-06-30 --out data/q2-2026   # by publication date
    uv run bger-crawl                                  # last 3 months
    uv run bger-crawl --since 2025-10-01 --until 2026-04-30
    uv run bger-crawl --index-only                     # metadata only, no full texts
    uv run bger-crawl --chambers 8C,9C                 # full texts only for these chambers
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import httpx

from .parse import IndexEntry, decode, document_url, news_url, parse_decision, parse_news_page

log = logging.getLogger("bger.crawl")

USER_AGENT = "suva-bger-research-crawler/0.1 (+hackathon prototype)"
ROBOTS_CRAWL_DELAY = 2.0  # bger.ch robots.txt: Crawl-delay: 2
BGER_DEFAULT_DELAY = 5.0  # slower than robots.txt asks: 2s got us a temporary 403
ES_BASE = "https://entscheidsuche.ch/docs/CH_BGer/"
ES_DEFAULT_DELAY = 1.0


class Blocked(RuntimeError):
    """The server answered 401/403: we must stop crawling, not retry."""


class PoliteClient:
    """httpx client that enforces a minimum delay between requests and retries."""

    def __init__(self, delay: float, retries: int = 4, timeout: float = 60.0):
        self.delay = delay
        self.retries = retries
        self._last = 0.0
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "de-CH,de;q=0.9,fr;q=0.8"},
            timeout=timeout,
            follow_redirects=True,
        )

    def get(self, url: str) -> bytes:
        for attempt in range(1, self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = self._client.get(url)
                if r.status_code == 200:
                    # bger.ch's bot protection (Imperva/Incapsula) answers 200 with a tiny refusal page
                    if len(r.content) < 5000 and b"Incapsula incident" in r.content:
                        raise Blocked(f"bot-protection page from {url} – the server is refusing requests; stopping")
                    return r.content
                if r.status_code in (401, 403):
                    # The site is refusing us: stop instead of hammering it with retries.
                    raise Blocked(f"HTTP {r.status_code} from {url} – the server is refusing requests; stopping")
                if r.status_code in (429, 500, 502, 503, 504):
                    raise httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
                r.raise_for_status()
                return r.content
            except (httpx.TransportError, httpx.HTTPStatusError) as e:
                if attempt == self.retries:
                    raise
                backoff = self.delay * 2**attempt
                log.warning("%s (attempt %d/%d) – retrying in %.0fs: %s", url, attempt, self.retries, backoff, e)
                time.sleep(backoff)
        raise RuntimeError("unreachable")

    def close(self) -> None:
        self._client.close()


class BrowserClient:
    """Loads bger.ch pages in a real Chrome via Playwright, at the same polite pace.

    bger.ch sits behind bot protection that expects a normal browser (JavaScript,
    cookies). This is a plain browser session: no stealth tricks, no proxy
    rotation, and it stops as soon as the site serves its refusal page.
    """

    def __init__(self, delay: float, headed: bool = False):
        from playwright.sync_api import sync_playwright

        self.delay = delay
        self._last = 0.0
        self._pw = sync_playwright().start()
        try:
            self._browser = self._pw.chromium.launch(channel="chrome", headless=not headed)
        except Exception:  # no system Chrome: use Playwright's Chromium (`uv run playwright install chromium`)
            self._browser = self._pw.chromium.launch(headless=not headed)
        self._page = self._browser.new_page(locale="de-CH")

    def get(self, url: str) -> bytes:
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        resp = self._page.goto(url, wait_until="domcontentloaded", timeout=90_000)
        try:  # the protection layer may run a JS check first; wait until real content (or a refusal) shows
            self._page.wait_for_function(
                "() => document.body && /Neue Entscheide|Bundesgericht|Incapsula incident/.test(document.body.innerText)",
                timeout=30_000,
            )
        except Exception:
            pass
        html = self._page.content()
        status = resp.status if resp else 0
        if status in (401, 403) or "Incapsula incident" in html:
            raise Blocked(f"bot-protection page from {url} – the server is refusing requests; stopping")
        if status != 200:
            raise RuntimeError(f"HTTP {status} for {url}")
        return html.encode("utf-8")

    def close(self) -> None:
        self._browser.close()
        self._pw.stop()


def slug(docid: str) -> str:
    return docid.removeprefix("aza://").replace("/", "_")


def daterange(since: date, until: date):
    d = since
    while d <= until:
        yield d
        d += timedelta(days=1)


def crawl_index(client: PoliteClient, out: Path, since: date, until: date, refresh_days: int) -> list[IndexEntry]:
    raw_dir = out / "raw" / "news"
    raw_dir.mkdir(parents=True, exist_ok=True)
    today = date.today()
    entries: dict[str, IndexEntry] = {}

    for day in daterange(since, until):
        cache = raw_dir / f"{day.isoformat()}.html"
        stale = (today - day).days < refresh_days
        if cache.exists() and not stale:
            html = decode(cache.read_bytes())
        else:
            raw = client.get(news_url(day))
            cache.write_bytes(raw)
            html = decode(raw)
        day_entries = parse_news_page(html, day)
        for e in day_entries:
            entries.setdefault(e.docid, e)
        if day_entries:
            log.info("%s  %3d decisions", day.isoformat(), len(day_entries))

    result = sorted(entries.values(), key=lambda e: (e.published_date, e.case_number))
    tmp = out / f"index.jsonl.tmp-{os.getpid()}"
    with tmp.open("w", encoding="utf-8") as f:
        for e in result:
            f.write(json.dumps(e.to_dict(), ensure_ascii=False) + "\n")
    os.replace(tmp, out / "index.jsonl")
    log.info("index: %d decisions published %s … %s -> %s", len(result), since, until, out / "index.jsonl")
    return result


def es_key(case_number: str, decision_date: str) -> tuple[str, str]:
    """8C_129/2025 + 2025-11-11 -> ("8C-129-2025", "2025-11-11"), as in mirror file names."""
    return re.sub(r"[_/]", "-", case_number), decision_date


def load_es_listing(path: Path, client: PoliteClient, refresh: bool) -> dict[tuple[str, str], str]:
    """Map (case, decision date) -> file name in the entscheidsuche.ch CH_BGer folder."""
    if refresh or not path.exists():
        log.info("downloading entscheidsuche.ch CH_BGer listing (~120 MB) -> %s", path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(client.get(ES_BASE))
    listing = path.read_text(encoding="utf-8", errors="replace")
    files: dict[tuple[str, str], str] = {}
    for m in re.finditer(r'href="(CH_BGer_\d+_([^"]+)_(\d{4}-\d{2}-\d{2})\.html)"', listing):
        files.setdefault((m.group(2), m.group(3)), m.group(1))
    log.info("entscheidsuche listing: %d decisions", len(files))
    return files


def mirror_index(es_files: dict[tuple[str, str], str], out: Path, since: date, until: date) -> list[IndexEntry]:
    """Index of all decisions with a DECISION date in [since, until], from the mirror listing alone."""
    entries: list[IndexEntry] = []
    for (num, decided), _file in es_files.items():
        if not (since.isoformat() <= decided <= until.isoformat()):
            continue
        m = re.fullmatch(r"(\d+[A-Z]+)-(\d+)-(\d{4})", num)
        if not m:  # unusual file names (e.g. multiple case numbers): skip rather than guess
            continue
        case_number = f"{m.group(1)}_{m.group(2)}/{m.group(3)}"
        y, mo, d = decided.split("-")
        docid = f"aza://{d}-{mo}-{y}-{m.group(1)}_{m.group(2)}-{m.group(3)}"
        entries.append(
            IndexEntry(
                case_number=case_number,
                docid=docid,
                published_date="",
                decision_date=decided,
                chamber=m.group(1),
                subject_area="",
                title="",
                starred=False,
                url=document_url(docid),
            )
        )
    entries.sort(key=lambda e: (e.decision_date, e.case_number))
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / f"index.jsonl.tmp-{os.getpid()}"
    with tmp.open("w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e.to_dict(), ensure_ascii=False) + "\n")
    os.replace(tmp, out / "index.jsonl")
    log.info("mirror index: %d decisions decided %s … %s -> %s", len(entries), since, until, out / "index.jsonl")
    return entries


def crawl_documents(
    bger: PoliteClient,
    out: Path,
    entries: list[IndexEntry],
    force: bool,
    es: PoliteClient | None = None,
    es_files: dict[tuple[str, str], str] | None = None,
) -> None:
    raw_dir = out / "raw" / "docs"
    dec_dir = out / "decisions"
    raw_dir.mkdir(parents=True, exist_ok=True)
    dec_dir.mkdir(parents=True, exist_ok=True)

    todo = [e for e in entries if force or not (dec_dir / f"{slug(e.docid)}.json").exists()]
    log.info("full texts: %d to fetch, %d already cached", len(todo), len(entries) - len(todo))
    failed: list[str] = []
    from_bger = 0
    bger_blocked = False

    for n, e in enumerate(todo, 1):
        s = slug(e.docid)
        raw_path = raw_dir / f"{s}.html"
        try:
            if raw_path.exists() and not force:
                raw = raw_path.read_bytes()
            else:
                mirror = es_files.get(es_key(e.case_number, e.decision_date)) if es_files is not None else None
                if es is not None and mirror:
                    raw = es.get(ES_BASE + mirror)
                elif bger_blocked:
                    raise RuntimeError("not in mirror and bger.ch is refusing requests")
                else:
                    try:
                        raw = bger.get(e.url)
                    except Blocked:
                        if es is None:
                            raise  # bger.ch is the only source: stop the run
                        bger_blocked = True  # keep using the mirror, skip bger.ch fallbacks from now on
                        log.warning("bger.ch refuses requests – decisions missing from the mirror will be skipped")
                        raise RuntimeError("not in mirror and bger.ch is refusing requests")
                    from_bger += 1
                raw_path.write_bytes(raw)
            d = parse_decision(decode(raw), e.docid, e.case_number)
            if not d.full_text:
                raise ValueError("empty document body")
            record = {**d.to_dict(), "index": e.to_dict()}
            (dec_dir / f"{s}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            if n % 25 == 0 or n == len(todo):
                log.info("[%d/%d] %s (%s, %d chars)", n, len(todo), e.case_number, d.language, d.meta["chars"])
        except Blocked:
            raise
        except Exception as ex:  # keep going; report at the end
            failed.append(e.case_number)
            log.error("[%d/%d] %s failed: %s", n, len(todo), e.case_number, ex)

    if from_bger:
        log.info("%d full texts came from bger.ch (not in the mirror)", from_bger)
    if failed:
        log.warning("%d documents failed (re-run to retry): %s", len(failed), ", ".join(failed))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Crawl bger.ch decisions published in a date window.")
    p.add_argument("--since", type=date.fromisoformat, help="first publication date (default: until - 3 months)")
    p.add_argument("--until", type=date.fromisoformat, default=date.today(), help="last publication date (default: today)")
    p.add_argument("--months", type=int, default=3, help="window length if --since is not given (default: 3)")
    p.add_argument("--out", type=Path, default=Path("data"), help="output directory (default: data/)")
    p.add_argument("--delay", type=float, default=BGER_DEFAULT_DELAY, help="seconds between bger.ch requests (default 5, min 2 per robots.txt)")
    p.add_argument("--browser", action="store_true", help="load bger.ch pages in Chrome via Playwright instead of plain HTTP")
    p.add_argument("--headed", action="store_true", help="with --browser: show the browser window")
    p.add_argument("--source", choices=["entscheidsuche", "bger"], default="entscheidsuche", help="where to fetch full texts (default: entscheidsuche.ch mirror, bger.ch fallback)")
    p.add_argument("--es-delay", type=float, default=ES_DEFAULT_DELAY, help="seconds between entscheidsuche.ch requests (default 1)")
    p.add_argument("--es-listing", type=Path, default=Path("data/raw/entscheidsuche_CH_BGer_listing.html"), help="cached mirror listing")
    p.add_argument("--refresh-listing", action="store_true", help="re-download the mirror listing")
    p.add_argument("--index-only", action="store_true", help="only build the index, skip full texts")
    p.add_argument(
        "--by-decision-date",
        action="store_true",
        help="select decisions by DECISION date from the entscheidsuche.ch listing instead of the bger.ch "
        "publication lists (no bger.ch requests; no publication date / BGE star)",
    )
    p.add_argument("--chambers", help="comma-separated case prefixes to fetch full texts for, e.g. 8C,9C (default: all)")
    p.add_argument("--shard", help="I/N: fetch only every N-th decision starting at I, to run N downloaders in parallel")
    p.add_argument("--limit", type=int, help="fetch at most N full texts (for testing)")
    p.add_argument("--refresh-days", type=int, default=2, help="re-fetch list pages younger than N days (default: 2)")
    p.add_argument("--force", action="store_true", help="re-fetch and re-parse cached decisions")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    until: date = args.until
    since: date = args.since or (until - timedelta(days=round(args.months * 30.44)))
    if since > until:
        p.error("--since must be before --until")

    delay = max(args.delay, ROBOTS_CRAWL_DELAY)
    client = BrowserClient(delay, headed=args.headed) if args.browser else PoliteClient(delay=delay)
    es = PoliteClient(delay=args.es_delay) if args.source == "entscheidsuche" else None
    try:
        if args.by_decision_date:
            if es is None:
                p.error("--by-decision-date needs --source entscheidsuche")
            es_files = load_es_listing(args.es_listing, es, args.refresh_listing)
            entries = mirror_index(es_files, args.out, since, until)
        else:
            entries = crawl_index(client, args.out, since, until, args.refresh_days)
        if args.index_only:
            return 0
        if args.chambers:
            wanted = {c.strip().upper() for c in args.chambers.split(",")}
            entries = [e for e in entries if e.chamber.upper() in wanted]
        if args.shard:
            i, n = (int(x) for x in args.shard.split("/"))
            entries = entries[i - 1 :: n]  # every n-th decision, starting at i (1-based)
            log.info("shard %d/%d: %d decisions", i, n, len(entries))
        if args.limit:
            entries = entries[: args.limit]
        if not args.by_decision_date:
            es_files = load_es_listing(args.es_listing, es, args.refresh_listing) if es is not None else None
        crawl_documents(client, args.out, entries, args.force, es, es_files)
    except Blocked as ex:
        log.error("%s. Progress is cached; wait before re-running, ideally with a larger --delay.", ex)
        return 2
    except KeyboardInterrupt:
        log.warning("interrupted – progress is cached, re-run to resume")
        return 130
    finally:
        client.close()
        if es is not None:
            es.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
