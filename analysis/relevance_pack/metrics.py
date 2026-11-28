"""F2 (recall weighted 4×, Suva's scoring), ROC AUC, and the F2-optimal cut-off."""
import numpy as np


def auc(scores, labels):
    """ROC AUC; ties count half. None if one class is missing."""
    s, y = np.asarray(scores, float), np.asarray(labels, bool)
    pos, neg = s[y], s[~y]
    if not len(pos) or not len(neg):
        return None
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg)))


def f2(flags, labels):
    d, y = np.asarray(flags, bool), np.asarray(labels, bool)
    tp, fp, fn = int((d & y).sum()), int((d & ~y).sum()), int((~d & y).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"f2": 5 * p * r / (4 * p + r) if p + r else 0.0, "precision": p, "recall": r, "flagged": tp + fp, "tp": tp}


def best_cutoff(scores, labels, base=None):
    """Cut-off t maximising F2 of (base | score ≥ t); base = flags that are always on (e.g. the rule)."""
    s = np.asarray(scores, float)
    b = np.zeros(len(s), bool) if base is None else np.asarray(base, bool)
    return max((f2(b | (s >= t), labels)["f2"], t) for t in np.unique(s))
