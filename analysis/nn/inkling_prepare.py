"""Build the Inkling embedding inputs and push them to a private Hugging Face dataset.

Rows (inputs.jsonl):
  kind=test     the 98 H2-gated test cases (q2-2026-decided); text = header + facts + dispositive (no considerations)
  kind=summary  Suva's 55 example summaries, German and French version as separate rows (110)
Pushed to the PRIVATE dataset repo abby3017/suva-inkling-embed-inputs (created if missing).

Run: uv run --no-project --with huggingface_hub==2.5.0 --with pandas python analysis/nn/inkling_prepare.py [--no-push]
"""
import json
import os
import sys

import nn_common as N

REPO_ID = "abby3017/suva-inkling-embed-inputs"
OUT_DIR = os.path.join(N.OUT, "nn_inkling")
SEP = "\n\n---\n\n"


def ruling_text(d):
    """Header + facts + dispositive, in the ruling's own language."""
    parts = [(d.get("header") or "").strip(), (d.get("facts") or "").strip(), (d.get("dispositive") or "").strip()]
    return SEP.join(p for p in parts if p)


def build_rows():
    rows = []
    te = N.test_cases()
    for r in te.itertuples():
        d = N.load_decision(N.TEST_SPLIT, r.json_file)
        rows.append({"id": f"test:{d['case_number']}", "kind": "test", "case_number": d["case_number"],
                     "language": d.get("language"), "area": r.area, "outcome": r.outcome, "json_file": r.json_file,
                     "text": ruling_text(d)})
    for s in N.summary_anchors():
        rows.append({"id": f"summary:{s['case_number']}:{s['lang']}", "kind": "summary", "case_number": s["case_number"],
                     "language": s["lang"], "area": None, "outcome": None, "json_file": None, "text": s["text"]})
    return rows


def main():
    rows = build_rows()
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "inputs.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    test = [r for r in rows if r["kind"] == "test"]
    summ = [r for r in rows if r["kind"] == "summary"]
    lens = sorted(len(r["text"]) for r in test)
    print(f"test: {len(test)} ({sum(r['language'] == 'de' for r in test)} de, {sum(r['language'] == 'fr' for r in test)} fr, "
          f"{sum(r['language'] == 'it' for r in test)} it), chars min {lens[0]} median {lens[len(lens) // 2]} max {lens[-1]}")
    print(f"summaries: {len(summ)} ({sum(r['language'] == 'de' for r in summ)} de, {sum(r['language'] == 'fr' for r in summ)} fr)")
    print(f"→ {path}")
    if "--no-push" in sys.argv:
        return

    from huggingface_hub import HfApi
    api = HfApi()
    api.create_repo(REPO_ID, repo_type="dataset", private=True, exist_ok=True)
    info = api.repo_info(REPO_ID, repo_type="dataset")
    if not info.private:
        sys.exit(f"{REPO_ID} exists and is PUBLIC; refusing to upload. Make it private first.")
    readme = (
        "---\nlicense: other\nprivate: true\n---\n"
        "# suva-inkling-embed-inputs (private)\n\n"
        "Inputs for embedding experiments with thinkingmachines/Inkling-2-Mini.\n\n"
        "- `inputs.jsonl`: kind=test → 98 Swiss Federal Supreme Court rulings (Q2 2026, H2-gated), text = header + facts + dispositive; "
        "kind=summary → Suva's example summaries (German and French).\n"
        "- Court rulings are public and anonymised by the court.\n"
    )
    api.upload_file(path_or_fileobj=readme.encode("utf-8"), path_in_repo="README.md", repo_id=REPO_ID, repo_type="dataset",
                    commit_message="Add dataset card")
    api.upload_file(path_or_fileobj=path, path_in_repo="inputs.jsonl", repo_id=REPO_ID, repo_type="dataset",
                    commit_message=f"Add inputs: {len(test)} test rulings, {len(summ)} summary texts")
    print(f"→ https://huggingface.co/datasets/{REPO_ID} (private)")


if __name__ == "__main__":
    main()
