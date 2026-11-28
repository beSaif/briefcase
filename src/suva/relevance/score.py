"""Step 4: relevance score = logistic regression on rules + card fields + judge verdict.

Features (all 0/1):
  rules  is_uv, iv_not_dismissed
  card   card_rule_work (interpret | refine | extend | depart), card_fact_only (apply_to_facts | arbitrariness_only),
         card_full_review, card_insured_wins
  judge  own_legal_point, verdict one-hot (new_aspect | departure | applied | different_issue)
List = rule flag (UV/MV, or IV not dismissed) or score >= cut-off. The cut-off is the median F2-optimal value over
20 repeated 5-fold CVs on the fitting data (one CV run alone is fragile). Same model as
analysis/relevance_pack/step4_score.py.
"""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .prompts_judge import VERDICTS

RULES = ["is_uv", "iv_not_dismissed"]
CARD = ["card_rule_work", "card_fact_only", "card_full_review", "card_insured_wins"]
JUDGE = ["own_legal_point"] + [f"v_{v}" for v in VERDICTS]
FEATURES = RULES + CARD + JUDGE
CV_REPEATS = 20
BAND_HIGH = 50.0


def features(area: str, outcome: str, card: dict | None, judge: dict | None) -> dict[str, int]:
    c, j = card or {}, judge or {}
    get = lambda k: str(c.get(k) or "")  # noqa: E731
    f = {"is_uv": int(area == "UV/MV"), "iv_not_dismissed": int(area == "IV" and outcome != "dismissed"),
         "card_rule_work": int(get("court_action") in ("interpret", "refine", "extend", "depart")),
         "card_fact_only": int(get("court_action") in ("apply_to_facts", "arbitrariness_only")),
         "card_full_review": int(get("standard_of_review") == "full"),
         "card_insured_wins": int(get("winner") in ("insured", "mixed")),
         "own_legal_point": int(bool(j.get("own_legal_point_bool")))}
    for v in VERDICTS:
        f[f"v_{v}"] = int(j.get("verdict") == v)
    return f


def rule_flag(f: dict) -> bool:
    return bool(f["is_uv"] or f["iv_not_dismissed"])


def matrix(rows: list[dict]) -> np.ndarray:
    return np.array([[r["x"][n] for n in FEATURES] for r in rows], float)


def model():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.5, class_weight="balanced", max_iter=1000))


def f2(flags, labels) -> dict:
    d, y = np.asarray(flags, bool), np.asarray(labels, bool)
    tp, fp, fn = int((d & y).sum()), int((d & ~y).sum()), int((~d & y).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"f2": 5 * p * r / (4 * p + r) if p + r else 0.0, "precision": p, "recall": r, "flagged": tp + fp}


def auc(scores, labels) -> float | None:
    s, y = np.asarray(scores, float), np.asarray(labels, bool)
    pos, neg = s[y], s[~y]
    if not len(pos) or not len(neg):
        return None
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg)))


class Fitted:
    """A fitted model plus its list cut-off (median over repeated CVs, with the rule flags always on).
    rows: {case_number, x, y, w?}; w is a sample weight (expert overrides count 3x)."""

    def __init__(self, rows: list[dict], quarters: list[str] | None = None):
        rows = sorted(rows, key=lambda r: r["case_number"])  # file order must not change the CV folds
        X, y = matrix(rows), np.array([r["y"] for r in rows], bool)
        w = np.array([r.get("w", 1.0) for r in rows], float)
        base = np.array([rule_flag(r["x"]) for r in rows], bool)
        runs = []
        for seed in range(CV_REPEATS):
            p = cross_val_predict(model(), X, y, cv=StratifiedKFold(5, shuffle=True, random_state=seed), method="predict_proba",
                                  params={"logisticregression__sample_weight": w})[:, 1]
            runs.append(max((f2(base | (p >= t), y)["f2"], t) for t in np.unique(p)))
        self.cv_f2 = float(np.median([r[0] for r in runs]))
        self.cut = float(np.median([r[1] for r in runs]))
        m = model().fit(X, y, logisticregression__sample_weight=w)
        sc, lr = m.named_steps["standardscaler"], m.named_steps["logisticregression"]
        self.lin = Linear(FEATURES, sc.mean_, sc.scale_, lr.coef_[0], lr.intercept_[0], self.cut,
                          {"n": len(rows), "n_pos": int(y.sum()), "n_override": int((w > 1).sum()), "quarters": quarters or [],
                           "cv_f2": round(self.cv_f2, 4)})
        self.n, self.n_pos = len(rows), int(y.sum())

    def proba(self, rows: list[dict]) -> np.ndarray:
        return np.array([self.lin.proba(r["x"]) for r in rows])

    def weights(self) -> dict[str, float]:
        return {n: round(float(w), 3) for n, w in zip(FEATURES, self.lin.coef)}

    def describe(self) -> dict:
        return {"n": self.n, "n_pos": self.n_pos, "cut": round(self.cut, 4), "cv_f2": round(self.cv_f2, 4), "weights": self.weights()}


class Linear:
    """The fitted logistic regression as plain numbers (JSON in var/relevance_model.json): scores one ruling and
    explains it factor by factor without sklearn or a refit.
    logit = intercept + sum_i coef_i * (x_i - mean_i) / scale_i ;  p = 1 / (1 + e^-logit)."""

    def __init__(self, names, mean, scale, coef, intercept, cut, meta=None):
        self.names = list(names)
        self.mean, self.scale = np.asarray(mean, float), np.asarray(scale, float)
        self.coef, self.intercept, self.cut = np.asarray(coef, float), float(intercept), float(cut)
        self.meta = meta or {}

    def _z(self, x: dict) -> np.ndarray:
        return (np.array([x.get(n, 0) for n in self.names], float) - self.mean) / self.scale

    def contributions(self, x: dict) -> dict[str, float]:
        return {n: float(c) for n, c in zip(self.names, self._z(x) * self.coef)}

    def logit(self, x: dict) -> float:
        return float(self._z(x) @ self.coef + self.intercept)

    def proba(self, x: dict) -> float:
        return 1.0 / (1.0 + float(np.exp(-self.logit(x))))

    def to_json(self) -> dict:
        return {"names": self.names, "mean": self.mean.round(6).tolist(), "scale": self.scale.round(6).tolist(),
                "coef": self.coef.round(6).tolist(), "intercept": round(self.intercept, 6), "cut": round(self.cut, 6), "meta": self.meta}

    @classmethod
    def from_json(cls, d: dict) -> "Linear":
        return cls(d["names"], d["mean"], d["scale"], d["coef"], d["intercept"], d["cut"], d.get("meta"))


def band(score: float, in_list: bool) -> str:
    return ("high" if score >= BAND_HIGH else "medium") if in_list else "low"
