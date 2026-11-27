"""Turn browser HAR exports of bger.ch daily lists into the crawler's cache.

bger.ch is protected by Imperva bot protection, which blocks plain HTTP clients
and automated browsers within a page or two. The daily "Neue Entscheide" lists
for this project were therefore opened in a normal browser (after a person
solved the CAPTCHA) and saved as HAR files with response bodies. This step
extracts each list page into ``<dataset>/raw/news/YYYY-MM-DD.html``, where
``bger-crawl`` picks it up instead of contacting bger.ch.

Usage:

    uv run bger-har data/q2-2026/raw/news "/path/to/har/bger-2026-04-*.har"
"""

from __future__ import annotations

import argparse
import base64
import glob
import json
import re
import sys
from pathlib import Path

LIST_URL = re.compile(r"index_aza\.php\?date=(\d{8})&.*mode=news")


def extract(har_path: str, out: Path) -> list[str]:
    """Save every real list page found in one HAR file; return report lines."""
    report: list[str] = []
    saved = False
    for e in json.load(open(har_path, encoding="utf-8"))["log"]["entries"]:
        m = LIST_URL.search(e["request"]["url"])
        content = e["response"].get("content", {})
        if not m or e["response"]["status"] != 200 or "text" not in content:
            continue
        body = (
            base64.b64decode(content["text"])
            if content.get("encoding") == "base64"
            else content["text"].encode("utf-8")
        )
        if b"Neue Entscheide" not in body or b"Incapsula incident" in body:
            report.append(f"{har_path}: list response is not a real list page")
            continue
        d = m.group(1)
        name = f"{d[:4]}-{d[4:6]}-{d[6:]}.html"
        (out / name).write_bytes(body)
        saved = True
        truncated = b"</html>" not in body.lower()  # HAR exports may cut large bodies
        report.append(
            f"{name}: {len(body)} bytes, {body.count(b'show_document')} decisions"
            + ("  ** TRUNCATED **" if truncated else "")
        )
    if not saved:
        report.append(f"{har_path}: no list page found")
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Extract bger.ch daily list pages from HAR files.")
    p.add_argument("out", type=Path, help="target folder, e.g. data/q2-2026/raw/news")
    p.add_argument("hars", nargs="+", help="HAR files or glob patterns")
    args = p.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    files = sorted({f for pattern in args.hars for f in glob.glob(pattern)})
    if not files:
        p.error("no HAR files matched")
    for f in files:
        for line in extract(f, args.out):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
