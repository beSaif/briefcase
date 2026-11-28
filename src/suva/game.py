"""Lawyer or Apertus?: rounds for the guessing game in the UI.

Each round is one ruling with two briefs in one language: the one Suva's legal service wrote
(judgements/Export_*.html) and the one Apertus wrote for the leave-one-out evaluation, i.e. without
that human brief in its few-shot pool or terminology. Only cases with such a held-out output qualify:
the 12 dev cases of the latest dev run and the test cases reproduced in results/summary_eval_samples.md.

    python -m suva.game          # rebuild results/game_rounds.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import config
from .examples import load_examples

ROUNDS_PATH = config.RESULTS_DIR / "game_rounds.json"
DEV_RUN = config.VAR_DIR / "summary_eval" / "after4-style-dev.json"
SAMPLES_MD = config.RESULTS_DIR / "summary_eval_samples.md"


def _paras(text: str) -> str:
    return "\n\n".join(p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip())


def _from_samples(md: str) -> dict[str, dict[str, str]]:
    """case number -> {lang: our text} from the test samples in the evaluation write-up."""
    out: dict[str, dict[str, str]] = {}
    for sec in re.split(r"\n## ", md)[1:]:
        m = re.match(r"(\d{1,2}[A-Z]_\d+/\d{4}) ", sec)
        if not m:
            continue
        for lm in re.finditer(r"### (DE|FR)\b.*?\*\*Ours\*\*\n\n(.*?)\n\n\*Verification", sec, re.S):
            out.setdefault(m.group(1), {})[lm.group(1).lower()] = _paras(lm.group(2))
    return out


def _person(author: str) -> str:
    """'Frei Thomas (FRT), Rechtsanwalt' -> 'Thomas Frei'."""
    name = re.split(r"[,(]", author or "")[0].strip().split()
    return " ".join(name[1:] + name[:1]) if len(name) >= 2 else " ".join(name)


def build() -> list[dict]:
    ours: dict[str, tuple[str, dict[str, str]]] = {}
    if DEV_RUN.exists():
        for cn, g in json.loads(DEV_RUN.read_text(encoding="utf-8"))["outputs"].items():
            ours[cn] = ("dev", {l: _paras(g[l]["text"]) for l in ("de", "fr") if g.get(l, {}).get("text")})
    if SAMPLES_MD.exists():
        for cn, texts in _from_samples(SAMPLES_MD.read_text(encoding="utf-8")).items():
            ours.setdefault(cn, ("test", texts))
    rounds = []
    for ex in load_examples():
        cn = ex["case_number"]
        if cn not in ours:
            continue
        split, texts = ours[cn]
        briefs = {l: {"suva": _paras(ex["text_" + l]), "apertus": texts[l]}
                  for l in ("de", "fr") if texts.get(l) and ex.get("text_" + l)}
        if briefs:
            rounds.append({"case_number": cn, "author": _person(ex["author"]), "split": split, "briefs": briefs})
    return sorted(rounds, key=lambda r: r["case_number"])


def load() -> list[dict]:
    return json.loads(ROUNDS_PATH.read_text(encoding="utf-8")) if ROUNDS_PATH.exists() else []


if __name__ == "__main__":
    rs = build()
    ROUNDS_PATH.write_text(json.dumps(rs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rs)} rulings, {sum(len(r['briefs']) for r in rs)} rounds -> {ROUNDS_PATH}")
