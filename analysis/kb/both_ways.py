"""Stability check: fit on one labelled quarter, test on the other, in BOTH directions (Q4→Q1 and Q1→Q4).
Signals: rules, card fields (cards.py), Apertus judge v1 (train_score.py). No API calls.
Run: uv run --no-project --with pandas --with scikit-learn python -W ignore analysis/kb/both_ways.py
"""
import os
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_val_predict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "llm_probe"), os.path.join(HERE, "..", "nn")]

import score as S  # noqa: E402
import train_score as T  # noqa: E402
from probe_common import auc, classification_metrics  # noqa: E402

VERSIONS = {"rules only": S.RULES, "rules + judge": S.RULES + S.JUDGE, "rules + cards": S.RULES + S.CARD,
            "rules + cards + judge": S.RULES + S.CARD + S.JUDGE}


def main():
    f = S.card_features(T.load(), S.cards("train"))
    rows = []
    for fit_q, test_q in (("2025 Q4", "2026 Q1"), ("2026 Q1", "2025 Q4")):
        a, b = f[f.quarter == fit_q], f[f.quarter == test_q]
        ya, yb = a.y.values.astype(bool), b.y.values.astype(bool)
        rb = ((b.area == "UV/MV") | (b.outcome != "dismissed")).values
        r = classification_metrics(list(zip(rb, yb)))
        rows.append((f"{fit_q} → {test_q}", "fixed rule (list)", None, None, None, r["f2"], r["recall"], None))
        for name, cols in VERSIONS.items():
            cv = StratifiedKFold(5, shuffle=True, random_state=0)
            t = T.best_threshold(cross_val_predict(T.model(), a[cols], ya, cv=cv, method="predict_proba")[:, 1], ya)
            p = T.model().fit(a[cols], ya).predict_proba(b[cols])[:, 1]
            m = classification_metrics(list(zip(p >= t, yb)))
            uv, iv = (b.area == "UV/MV").values, (b.area == "IV").values
            rows.append((f"{fit_q} → {test_q}", name, auc(list(zip(p, yb))), auc(list(zip(p[uv], yb[uv]))),
                         auc(list(zip(p[iv], yb[iv]))), m["f2"], m["recall"],
                         f"{int(yb[np.argsort(-p)[:30]].sum())} of {int(yb.sum())}"))
    print("| fit → test | version | AUC | AUC UV | AUC IV | F2 | recall | picks in top 30 |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    fmt = lambda v: "–" if v is None else f"{v:.3f}"  # noqa: E731
    for d, n, a_, u, i, f2, rc, top in rows:
        print(f"| {d} | {n} | {fmt(a_)} | {fmt(u)} | {fmt(i)} | {f2:.3f} | {rc:.2f} | {top or '–'} |")


if __name__ == "__main__":
    main()
