"""Add bger.ch publication metadata to decisions selected by decision date.

Datasets built with ``bger-crawl --by-decision-date`` come from the
entscheidsuche.ch mirror, which has no publication date, subject area, short
title or BGE star. Those only appear on bger.ch's daily "Neue Entscheide"
lists. This step matches the saved list pages (``raw/news/*.html``) against the
dataset by document id (decision date + case number) and fills those fields in
``index.jsonl`` and every ``decisions/*.json``. No network access.

Usage:

    uv run bger-enrich data/train --lists data/train/raw/news data/q2-2026/raw/news
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import date
from pathlib import Path

from .parse import IndexEntry, decode, parse_news_page

log = logging.getLogger("bger.enrich")

FIELDS = ("published_date", "subject_area", "title", "starred")


def load_lists(folders: list[Path]) -> dict[str, IndexEntry]:
    """docid -> list entry, from every saved daily list page in the given folders."""
    by_docid: dict[str, IndexEntry] = {}
    pages = 0
    for folder in folders:
        for f in sorted(folder.glob("*.html")):
            try:
                day = date.fromisoformat(f.stem)
            except ValueError:
                continue
            pages += 1
            for e in parse_news_page(decode(f.read_bytes()), day):
                by_docid.setdefault(e.docid, e)  # keep the first (earliest) publication
    log.info("lists: %d pages, %d decisions", pages, len(by_docid))
    return by_docid


def enrich(dataset: Path, lists: dict[str, IndexEntry]) -> tuple[int, int]:
    index_path = dataset / "index.jsonl"
    rows = [json.loads(line) for line in index_path.open(encoding="utf-8")]
    matched = 0
    for row in rows:
        hit = lists.get(row["docid"])
        if hit is None:
            continue
        matched += 1
        for k in FIELDS:
            row[k] = getattr(hit, k)
        p = dataset / "decisions" / f"{row['docid'].removeprefix('aza://').replace('/', '_')}.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            d["index"] = {**d.get("index", {}), **{k: row[k] for k in FIELDS}}
            tmp = p.with_suffix(f".tmp-{os.getpid()}")
            tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, p)

    tmp = index_path.with_suffix(f".tmp-{os.getpid()}")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(tmp, index_path)
    log.info("%s: %d of %d decisions matched a bger.ch list entry", dataset, matched, len(rows))
    return matched, len(rows)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Add bger.ch publication date / subject / BGE star to a dataset.")
    p.add_argument("dataset", type=Path, help="dataset folder with index.jsonl and decisions/")
    p.add_argument("--lists", type=Path, nargs="+", required=True, help="folders with saved daily list pages")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    enrich(args.dataset, load_lists(args.lists))
    return 0


if __name__ == "__main__":
    sys.exit(main())
