"""Build passage-level inputs: considerations of the 98 H2 test rulings and of the 55 rulings behind Suva's summaries.

Each row = one passage of the considerations (see passages.py), with its legal tags:
  kind        test | anchor (anchor = a ruling Suva picked and summarised)
  label       E. 5.3 …
  interp      number of interpretation / practice-change markers
  articles    normalised article references (FR/IT law names mapped to German)
  boilerplate True for E. 1.x (admissibility, standard of review) and short cost passages; embedded, but skipped in matching
Writes analysis/output/nn_passages/passages.jsonl and uploads it to the private dataset (same repo as before).
Run: uv run --no-project --with huggingface_hub==2.5.0 --with pandas python analysis/nn/passages_prepare.py [--no-push]
"""
import json
import os
import re
import sys

import pandas as pd

import nn_common as N
import passages as P
from probe_common import json_file_for

REPO_ID = "abby3017/suva-inkling-embed-inputs"
OUT_DIR = os.path.join(N.OUT, "nn_passages")
COSTS = re.compile(r"Gerichtskosten|Parteientschädigung|frais judiciaires|dépens|spese giudiziarie|ripetibili", re.I)


def is_boilerplate(p):
    return p["label"] == "E. 1" or p["label"].startswith("E. 1.") or (len(p["text"]) < 1200 and bool(COSTS.search(p["text"])))


def rulings():
    lab = pd.read_csv(os.path.join(N.OUT, "labels.csv"))
    for r in lab[lab.in_summaries].itertuples():
        yield "anchor", "train", r.case_number, json_file_for(r.case_number, r.decision_date)
    for r in N.test_cases().itertuples():
        yield "test", N.TEST_SPLIT, r.case_number, r.json_file


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    rows = []
    for kind, split, cn, jf in rulings():
        d = N.load_decision(split, jf)
        for p in P.passages_for(d):
            rows.append({"id": f"{kind}:{cn}:{p['idx']}", "kind": kind, "case_number": cn, "language": d.get("language"),
                         "label": p["label"], "interp": p["interp"], "articles": p["articles"],
                         "boilerplate": is_boilerplate(p), "text": p["text"]})
    path = os.path.join(OUT_DIR, "passages.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    df = pd.DataFrame(rows)
    print(df.groupby("kind").agg(rulings=("case_number", "nunique"), passages=("id", "size"),
                                 boilerplate=("boilerplate", "sum"), with_interp=("interp", lambda x: int((x > 0).sum()))))
    print(f"→ {path}")
    if "--no-push" in sys.argv:
        return
    from huggingface_hub import HfApi
    api = HfApi()
    if not api.repo_info(REPO_ID, repo_type="dataset").private:
        sys.exit("dataset is not private; refusing to upload")
    api.upload_file(path_or_fileobj=path, path_in_repo="passages.jsonl", repo_id=REPO_ID, repo_type="dataset",
                    commit_message=f"Add passages: {len(df)} consideration passages from {df.case_number.nunique()} rulings")
    print(f"→ https://huggingface.co/datasets/{REPO_ID} (private) / passages.jsonl")


if __name__ == "__main__":
    main()
