"""Local evaluation metrics (no external packages): ROUGE-L F1, chrF (n=6, beta=2), set P/R/F1,
terminology recall against the human summary."""
from __future__ import annotations

import re
from collections import Counter

from . import style

_TOK = re.compile(r"\w+", re.U)


def tokens(t: str) -> list[str]:
    return _TOK.findall((t or "").lower())


def rouge_l(ref: str, hyp: str) -> float:
    a, b = tokens(ref), tokens(hyp)
    if not a or not b:
        return 0.0
    # LCS length, O(len(a)*len(b)) with rolling rows
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0] * (len(b) + 1)
        for j, y in enumerate(b, 1):
            cur[j] = prev[j - 1] + 1 if x == y else max(prev[j], cur[j - 1])
        prev = cur
    lcs = prev[-1]
    if lcs == 0:
        return 0.0
    p, r = lcs / len(b), lcs / len(a)
    return 2 * p * r / (p + r)


def chrf(ref: str, hyp: str, n: int = 6, beta: float = 2.0) -> float:
    r = re.sub(r"\s+", "", ref or ""); h = re.sub(r"\s+", "", hyp or "")
    ps, rs = [], []
    for k in range(1, n + 1):
        rc = Counter(r[i:i + k] for i in range(len(r) - k + 1))
        hc = Counter(h[i:i + k] for i in range(len(h) - k + 1))
        if not rc or not hc:
            continue
        m = sum((rc & hc).values())
        ps.append(m / sum(hc.values())); rs.append(m / sum(rc.values()))
    if not ps:
        return 0.0
    p, rr = sum(ps) / len(ps), sum(rs) / len(rs)
    if p + rr == 0:
        return 0.0
    return 100 * (1 + beta ** 2) * p * rr / (beta ** 2 * p + rr)


def prf(ref: set, hyp: set) -> dict:
    tp = len(ref & hyp)
    p = tp / len(hyp) if hyp else None
    r = tp / len(ref) if ref else None
    f = (2 * p * r / (p + r)) if p and r else (0.0 if (p is not None and r is not None) else None)
    return {"p": p, "r": r, "f": f, "tp": tp, "n_ref": len(ref), "n_hyp": len(hyp)}


def term_recall(human: str, ours: str, lang: str, exclude_case: str | None = None) -> dict:
    """Of the attested Suva terms the human summary uses (in this language), how many does ours use?"""
    need, hit, missed = 0, 0, []
    for t in style.terms():
        if not [s for s in t.get("sources", []) if s != exclude_case]:
            continue
        if t["cat"] == "procedure" and t[lang][0] in ("Beschwerde", "recours", "Verfügung", "décision", "E.", "consid."):
            continue  # too generic to be informative
        if any(style._has(human, v) for v in t[lang]):
            need += 1
            if any(style._has(ours, v) for v in t[lang]):
                hit += 1
            else:
                missed.append(t[lang][0])
    return {"recall": hit / need if need else None, "need": need, "hit": hit, "missed": missed}
