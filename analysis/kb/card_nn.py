"""Nearest neighbours on the legal-point CARDS (concept level), not on raw paragraphs.

Card text = legal question + rule stated + legal concepts + decisive provisions (in the ruling's language),
embedded with bge-m3 (local, offline) and centred per language (removes the DE/FR offset).
Features per ruling, against labelled rulings decided EARLIER (time-honest):
  Q4 query → the other Q4 rulings (leave-one-out; Q4 is the fitting fold)
  Q1 query → all Q4 rulings
  Q2 test  → all 220 train rulings
  card_sim_pick     cosine to the closest picked card
  card_sim_nonpick  cosine to the closest not-picked card
  card_margin       sim_pick − sim_nonpick  (closer to Suva's picks than to its skips?)
  card_knn          share of picks among the k=7 nearest labelled cards, same area
  card_nn_case      the closest picked ruling (for the explanation / the judge)
Output: analysis/output/kb/card_nn_{train,test}.csv
Run: HF_HUB_OFFLINE=1 uv run --no-project --with sentence-transformers==6.3.0 --with pandas python analysis/kb/card_nn.py
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.join(HERE, "..", "output", "kb")
K = 7


def card_text(c):
    return " · ".join([str(c.get("legal_question") or ""), str(c.get("rule_stated") or "").replace("NONE", ""),
                       ", ".join(c.get("legal_concepts") or []), ", ".join(c.get("decisive_provisions") or [])])


def load(split):
    rows = [json.loads(l) for l in open(os.path.join(KB, f"cards_{split}.jsonl"), encoding="utf-8")]
    df = pd.DataFrame([{"case_number": r["case_number"], "quarter": r["quarter"], "area": r["area"], "y": r["y"],
                        "lang": r.get("prompt_lang") or "de", "text": card_text(r.get("card") or {}), "ok": bool(r.get("card"))}
                       for r in rows])
    return df


def embed(texts):
    import torch
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer("BAAI/bge-m3", device="mps" if torch.backends.mps.is_available() else "cpu")
    return m.encode(texts, batch_size=8, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)


def centre(e, langs):
    e = e.copy()
    for lang in set(langs):
        m = np.array(langs) == lang
        e[m] -= e[m].mean(0)
    return e / np.linalg.norm(e, axis=1, keepdims=True)


def features(q_idx, ref_idx, E, df, exclude_self):
    out = []
    for i in q_idx:
        refs = [j for j in ref_idx if not (exclude_self and j == i) and df.ok[j]]
        if not df.ok[i] or not refs:
            out.append(dict(card_sim_pick=np.nan, card_sim_nonpick=np.nan, card_margin=np.nan, card_knn=np.nan, card_nn_case=None))
            continue
        s = E[refs] @ E[i]
        y = df.y.values[refs].astype(bool)
        same = df.area.values[refs] == df.area[i]
        pi, ni = np.where(y)[0], np.where(~y)[0]
        sp = s[pi].max() if len(pi) else np.nan
        sn = s[ni].max() if len(ni) else np.nan
        order = [k for k in np.argsort(-s) if same[k]][:K]
        out.append(dict(card_sim_pick=sp, card_sim_nonpick=sn, card_margin=sp - sn, card_knn=y[order].mean() if order else np.nan,
                        card_nn_case=df.case_number[refs[pi[np.argmax(s[pi])]]] if len(pi) else None))
    return pd.DataFrame(out, index=q_idx)


def main():
    tr, te = load("train"), load("test")
    df = pd.concat([tr, te], ignore_index=True)
    df["y"] = df.y.astype(object).where(df.y.notna(), False)
    E = centre(embed(df.text.tolist()), df.lang.tolist())
    n_tr = len(tr)
    q4 = [i for i in range(n_tr) if df.quarter[i] == "2025 Q4"]
    q1 = [i for i in range(n_tr) if df.quarter[i] == "2026 Q1"]
    test = list(range(n_tr, len(df)))
    f_tr = pd.concat([features(q4, q4, E, df, True), features(q1, q4, E, df, False)])
    f_te = features(test, list(range(n_tr)), E, df, False)
    for name, idx, f in (("train", q4 + q1, f_tr), ("test", test, f_te)):
        out = df.loc[idx, ["case_number", "quarter", "area", "y"]].join(f)
        out.to_csv(os.path.join(KB, f"card_nn_{name}.csv"), index=False)
        print(f"{name}: {len(out)} rulings → card_nn_{name}.csv")


if __name__ == "__main__":
    main()
