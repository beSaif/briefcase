"""Small, transparent scorer: standardised logistic regression over the evidence vector.

With ~60 positives the model must stay tiny; every coefficient is visible and
is turned into the per-decision evidence chips (logit contribution per feature).
Serialised as plain JSON (var/triage_model.json) so the UI can score a single
judgement without refitting.
"""
from __future__ import annotations

import math

import numpy as np
from sklearn.linear_model import LogisticRegression

C_DEFAULT = 0.1  # L2 strength; results are flat for C in 0.03-1 on the cross-quarter evaluation


class Model:
    def __init__(self, names: list[str], mean, scale, coef, intercept: float, meta: dict | None = None):
        self.names = list(names)
        self.mean = np.asarray(mean, float)
        self.scale = np.asarray(scale, float)
        self.coef = np.asarray(coef, float)
        self.intercept = float(intercept)
        self.meta = meta or {}

    # ------------------------------------------------------------ fit / predict
    @classmethod
    def fit(cls, X: list[dict], y: list[int], w: list[float] | None = None, names: list[str] | None = None,
            C: float = C_DEFAULT, meta: dict | None = None) -> "Model":
        names = names or sorted(X[0])
        A = np.array([[x.get(n, 0.0) for n in names] for x in X], float)
        mean, scale = A.mean(0), A.std(0)
        scale[scale < 1e-9] = 1.0
        Z = (A - mean) / scale
        lr = LogisticRegression(C=C, max_iter=5000, solver="lbfgs")
        lr.fit(Z, np.asarray(y), sample_weight=None if w is None else np.asarray(w, float))
        return cls(names, mean, scale, lr.coef_[0], lr.intercept_[0], {**(meta or {}), "C": C, "n": len(y),
                                                                        "n_pos": int(sum(y))})

    def logit(self, x: dict) -> float:
        z = (np.array([x.get(n, 0.0) for n in self.names]) - self.mean) / self.scale
        return float(z @ self.coef + self.intercept)

    def proba(self, x: dict) -> float:
        return 1.0 / (1.0 + math.exp(-self.logit(x)))

    def contributions(self, x: dict) -> dict[str, float]:
        """Logit contribution of each feature relative to the average decision."""
        z = (np.array([x.get(n, 0.0) for n in self.names]) - self.mean) / self.scale
        return {n: float(c) for n, c in zip(self.names, z * self.coef)}

    # ------------------------------------------------------------ (de)serialise
    def to_json(self) -> dict:
        return {"names": self.names, "mean": self.mean.round(6).tolist(), "scale": self.scale.round(6).tolist(),
                "coef": self.coef.round(6).tolist(), "intercept": round(self.intercept, 6), "meta": self.meta}

    @classmethod
    def from_json(cls, d: dict) -> "Model":
        return cls(d["names"], d["mean"], d["scale"], d["coef"], d["intercept"], d.get("meta"))

    def describe(self) -> list[tuple[str, float]]:
        return sorted(zip(self.names, self.coef.round(3).tolist()), key=lambda t: -abs(t[1]))
