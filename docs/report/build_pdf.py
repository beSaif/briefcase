"""Build TeamName_Report.pdf from technical_report.md (no network, no CDN, system fonts).

    uv run python docs/report/build_pdf.py            # -> TeamName_Report.pdf in the repo root
    uv run python docs/report/build_pdf.py --html x.html   # also keep the intermediate HTML

The Markdown is converted by a small converter for the subset the report uses (headings, paragraphs,
lists, pipe tables, fenced code, images, links, bold/italic/code), rendered by headless Chromium
(Python Playwright) and printed with page.pdf(). The script also checks the organisers' limit:
at most 6 pages before the References section (which starts on a new page).
"""
from __future__ import annotations

import argparse
import glob
import html
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "technical_report.md"
OUT = ROOT / "TeamName_Report.pdf"
MAX_PAGES = 6

# ------------------------------------------------------------------ Markdown subset -> HTML


def inline(text: str) -> str:
    """Inline Markdown: code spans, images, links, autolinks, bold, italic."""
    slots: list[str] = []

    def keep(fragment: str) -> str:
        slots.append(fragment)
        return f"\x00{len(slots) - 1}\x00"

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
                  lambda m: keep(f'<img src="{html.escape(m.group(2))}" alt="{html.escape(m.group(1))}">'), text)
    links: list[tuple[str, str]] = []

    def link(m: re.Match) -> str:
        links.append((m.group(1), m.group(2)))
        return f"\x01{len(links) - 1}\x01"

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"`([^`]+)`", lambda m: keep(
        f'<code{" class=nw" if len(m.group(1)) <= 32 else ""}>{html.escape(m.group(1))}</code>'), text)
    text = re.sub(r"<(https?://[^>\s]+)>",
                  lambda m: keep(f'<a href="{html.escape(m.group(1))}">{html.escape(m.group(1))}</a>'), text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<![\s*])\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\x01(\d+)\x01",
                  lambda m: f'<a href="{html.escape(links[int(m.group(1))][1])}">'
                            f'{inline(links[int(m.group(1))][0])}</a>', text)
    return re.sub(r"\x00(\d+)\x00", lambda m: slots[int(m.group(1))], text)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def md_to_html(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    first_list_done = False
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):                                   # fenced code
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j])) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"(#{1,4})\s+(.*)", line)                        # heading
        if m:
            level, text = len(m.group(1)), m.group(2).strip()
            out.append(f'<h{level} id="{slug(text)}">{inline(text)}</h{level}>')
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"\|\s*:?-{3,}", lines[i + 1]):
            rows = []
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                if j != i + 1:
                    rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            head, body = rows[0], rows[1:]
            t = ["<table>", "<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead>",
                 "<tbody>"]
            t += ["<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body]
            out.append("\n".join(t + ["</tbody></table>"]))
            i = j
            continue
        if line.startswith("<"):                                      # raw HTML block (e.g. image row)
            j = i
            while j < len(lines) and lines[j].strip():
                j += 1
            out.append(f'<div class="raw">{chr(10).join(lines[i:j])}</div>')
            i = j
            continue
        if re.match(r"!\[[^\]]*\]\([^)]+\)\s*$", line):               # image on its own line -> figure
            src = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
            cls = "fig-wide" if src.group(2).endswith(".svg") else "fig-shot"
            out.append(f'<figure class="{cls}"><img src="{html.escape(src.group(2))}" '
                       f'alt="{html.escape(src.group(1))}"></figure>')
            i += 1
            continue
        lm = re.match(r"(\s*)([-*]|\d+\.)\s+", line)
        if lm:                                                        # list (one level)
            ordered = lm.group(2)[0].isdigit()
            items: list[str] = []
            j = i
            while j < len(lines):
                cur = lines[j]
                im = re.match(r"([-*]|\d+\.)\s+(.*)", cur)
                if im:
                    items.append(im.group(2))
                elif cur.strip() and cur.startswith("  ") and items:
                    items[-1] += " " + cur.strip()
                else:
                    break
                j += 1
            tag = "ol" if ordered else "ul"
            cls = ' class="meta"' if not first_list_done and not ordered and out and out[-1].startswith("<h1") else ""
            first_list_done = True
            out.append(f"<{tag}{cls}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
            i = j
            continue
        j = i                                                         # paragraph
        para: list[str] = []
        while j < len(lines) and lines[j].strip() and not re.match(r"(#{1,4}\s|```|\||[-*]\s|\d+\.\s|!\[)",
                                                                    lines[j]):
            para.append(lines[j].strip())
            j += 1
        if not para:  # a line the block rules did not take
            para, j = [line.strip()], i + 1
        text = " ".join(para)
        cls = ""
        if re.match(r"\*(Figure|Table) \d", text):
            cls = ' class="caption"'
        elif text.startswith("¹"):
            cls = ' class="note"'
        elif re.fullmatch(r"\*\*[^*]+\*\*(\s*\([^)]*\))?\.?", text):   # lead-in line before a list
            cls = ' class="lead"'
        out.append(f"<p{cls}>{inline(text)}</p>")
        i = j
    return "\n".join(out)


CSS = """
@page { size: A4; margin: 14mm 15mm 15mm 15mm; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: Lato, "Liberation Sans", "DejaVu Sans", Arial, sans-serif; font-size: 9pt;
       line-height: 1.34; color: #1b232d; margin: 0; background: #fff; hyphens: auto; }
h1 { font-size: 15.5pt; margin: 0 0 5pt; color: #13294b; line-height: 1.2; }
h2 { font-size: 11.6pt; margin: 11pt 0 4pt; color: #13294b; border-bottom: 0.8pt solid #c9d3e0;
     padding-bottom: 1.5pt; break-after: avoid; }
h3 { font-size: 10pt; margin: 8pt 0 3pt; color: #13294b; break-after: avoid; }
p { margin: 0 0 4.5pt; text-align: left; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 4.5pt; padding-left: 14pt; }
li { margin: 0 0 2pt; }
ul.meta { list-style: none; padding: 5pt 8pt; margin: 0 0 6pt; background: #f2f5f9;
          border-left: 2.5pt solid #33557f; columns: 1; }
ul.meta li { margin: 0 0 1pt; }
code { font-family: "DejaVu Sans Mono", "Liberation Mono", monospace; font-size: 0.86em;
       background: #f1f3f6; padding: 0 1.5pt; border-radius: 1.5pt; }
pre { background: #f4f6f8; border: 0.6pt solid #dde2e8; border-radius: 2pt; padding: 4pt 6pt;
      margin: 0 0 5pt; font-size: 7.1pt; line-height: 1.32; white-space: pre-wrap; overflow-wrap: anywhere;
      break-inside: avoid; }
code.nw { white-space: nowrap; }
pre code { background: none; padding: 0; font-size: 1em; }
a { color: #1f4f8f; text-decoration: none; }
table { border-collapse: collapse; width: 100%; margin: 2pt 0 6pt; font-size: 7.8pt; line-height: 1.28;
        break-inside: avoid; }
th, td { border-bottom: 0.5pt solid #d5dbe3; padding: 2.2pt 4pt; vertical-align: top; text-align: left; }
th { background: #e9eef5; font-weight: 700; color: #13294b; border-bottom: 0.8pt solid #9fb0c6; }
tr:nth-child(even) td { background: #fafbfc; }
td code, th code { font-size: 0.92em; }
figure { margin: 4pt 0 2pt; break-inside: avoid; text-align: center; }
figure img { max-width: 100%; }
figure.fig-wide img { width: 100%; }
figure.fig-shot img { width: 94%; border: 0.6pt solid #c3cbd6; }
div.raw { break-inside: avoid; margin: 4pt 0 2pt; }
div.raw p[align="center"] { display: flex; justify-content: space-between; align-items: flex-start; margin: 0; }
div.raw img { border: 0.6pt solid #c3cbd6; }
p.caption { font-size: 8pt; color: #3d4754; margin: 2pt 0 7pt; break-before: avoid; }
p.caption + table { break-before: avoid; }
p.lead { break-after: avoid; margin-bottom: 2pt; }
p.note { font-size: 7.8pt; color: #3d4754; }
h2#references { break-before: page; }
h2#references ~ ol { font-size: 8.4pt; }
.hide-refs h2#references, .hide-refs h2#references ~ * { display: none; }
"""

FOOTER = ('<div style="font-size:7pt;color:#6b7480;width:100%;padding:0 15mm;display:flex;'
          'justify-content:space-between;font-family:Lato,Liberation Sans,sans-serif">'
          '<span>Technical report · Suva challenge · HackApertus Zurich</span>'
          '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')


def build_html(md: str, hide_refs: bool = False) -> str:
    body = md_to_html(md)
    title = re.sub(r"[`*]", "", md.splitlines()[0].lstrip("# ").strip())
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<base href="{ROOT.as_uri()}/"><title>{html.escape(title)}</title>'
            f'<style>{CSS}</style></head><body class="{"hide-refs" if hide_refs else ""}">{body}</body></html>')


def count_pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", pdf))


def launch(p):
    """Bundled Chromium headless shell; falls back to any installed one (version mismatch after upgrades)."""
    try:
        return p.chromium.launch()
    except Exception:
        home = os.path.expanduser("~/.cache/ms-playwright")
        for pattern in ("chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell",
                        "chromium-*/chrome-linux*/chrome"):
            found = sorted(glob.glob(os.path.join(home, pattern)))
            if found:
                return p.chromium.launch(executable_path=found[-1])
        raise


def render(page, html_text: str, tmpdir: Path) -> bytes:
    f = tmpdir / "report.html"
    f.write_text(html_text, encoding="utf-8")
    page.goto(f.as_uri(), wait_until="load")
    page.evaluate("document.fonts.ready")
    return page.pdf(format="A4", print_background=True, display_header_footer=True,
                    header_template="<span></span>", footer_template=FOOTER,
                    margin={"top": "14mm", "bottom": "15mm", "left": "15mm", "right": "15mm"})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--html", type=Path, help="also write the intermediate HTML here")
    a = ap.parse_args()

    from playwright.sync_api import sync_playwright

    md = SRC.read_text(encoding="utf-8")
    full_html = build_html(md)
    if a.html:
        a.html.write_text(full_html, encoding="utf-8")
    with tempfile.TemporaryDirectory() as td, sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page()
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
        pdf = render(page, full_html, Path(td))
        main_pages = count_pages(render(page, build_html(md, hide_refs=True), Path(td)))
        browser.close()
    a.out.write_bytes(pdf)
    total = count_pages(pdf)
    print(f"wrote {a.out.relative_to(ROOT) if a.out.is_relative_to(ROOT) else a.out}: {total} pages "
          f"({main_pages} before References, limit {MAX_PAGES})")
    if main_pages > MAX_PAGES:
        print(f"ERROR: {main_pages} pages before References exceed the {MAX_PAGES}-page limit", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
