"""Q2/2026 (98 gated rulings): passage matching against ALL Suva picks → grounded judge v1 → judge features.

1. match  : each test ruling's legal passages vs the passages of every ruling Suva picked (xlsx + example summaries,
            Q3/2025–Q1/2026), bge-m3 centred per language, CSLS (same functions as nn/train_match.py).
            → analysis/output/kb/evidence_test.json (top-3 picks per ruling with the passage pairs)
2. inputs : the same judge inputs as nn/judge_prepare.py (top-2 picks, their Suva summary, both paragraphs)
3. judge  : judge v1 prompt (Langfuse suva-triage-judge-de/fr, unchanged), experiment "suva-triage-judge",
            run apertus-v1-5-70b-judge-v1-q2-2026 → analysis/output/kb/judge_test.jsonl
Run: HF_HUB_OFFLINE=1 uv run --no-project --with sentence-transformers==6.3.0 --with langfuse==5.2.0 \
       --with openai==3.60.0 --with pandas python analysis/kb/test_judge.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "llm_probe"), os.path.join(HERE, "..", "nn")]

import run_probe as R  # noqa: E402
import nn_common as N  # noqa: E402
import passages as P  # noqa: E402
import train_match as TM  # noqa: E402
from judge_prepare import HEAD, PARA_CHARS, SUMMARY_CHARS, TOP  # noqa: E402
from judge_prompts import VERDICTS  # noqa: E402
from passages_prepare import is_boilerplate  # noqa: E402
from probe_common import json_file_for  # noqa: E402
from prompts import to_decision  # noqa: E402

KB = os.path.join(N.OUT, "kb")
EVIDENCE = os.path.join(KB, "evidence_test.json")
JUDGE_OUT = os.path.join(KB, "judge_test.jsonl")


def match():
    lab = pd.read_csv(os.path.join(N.OUT, "labels.csv"))
    picks = lab[lab.in_xlsx | lab.in_summaries]
    test = N.test_cases()
    rulings = [(r.case_number, N.TEST_SPLIT, r.json_file) for r in test.itertuples()]
    rulings += [(r.case_number, "train", json_file_for(r.case_number, r.decision_date)) for r in picks.itertuples()]
    rows = []
    for cn, split, jf in rulings:
        if not os.path.exists(os.path.join(N.DATA, split, "decisions", jf)):
            print(f"  skip {cn}: no decision file in {split}")
            continue
        d = N.load_decision(split, jf)
        for p in P.passages_for(d):
            subst = {a for a in p["articles"] if a.split()[0] in TM.SUBSTANTIVE}
            rows.append({"case_number": cn, "language": d.get("language"), "label": p["label"], "text": p["text"],
                         "interp": p["interp"], "subst": sorted(subst), "boilerplate": is_boilerplate(p),
                         "legal": p["interp"] > 0 or bool(subst)})
    df = pd.DataFrame(rows)
    print(f"{df.case_number.nunique()} rulings, {len(df)} passages; anchors = {picks.case_number.nunique()} picks")
    import torch
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer("BAAI/bge-m3", device="mps" if torch.backends.mps.is_available() else "cpu")
    m.max_seq_length = 1024
    X = m.encode(df.text.tolist(), batch_size=8, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
    X = TM.center(X, df.language.values)
    queries, anchors = test.case_number.tolist(), sorted(picks.case_number.unique())
    S, ev = TM.pair_scores(df, X, queries, anchors)
    C = TM.csls(S)
    C[~np.isfinite(S)] = -np.inf
    evidence = {}
    for i, q in enumerate(queries):
        top3 = np.argsort(-np.where(np.isfinite(C[i]), C[i], -9))[:3]
        evidence[q] = [{
            "anchor": anchors[k], "csls": round(float(C[i, k]), 4),
            "query_passage": {"label": df.label.iat[ev[(i, k)][0]], "text": df.text.iat[ev[(i, k)][0]]},
            "anchor_passage": {"label": df.label.iat[ev[(i, k)][1]], "text": df.text.iat[ev[(i, k)][1]]},
            "shared_articles": sorted(set(df.subst.iat[ev[(i, k)][0]]) & set(df.subst.iat[ev[(i, k)][1]])),
        } for k in top3 if (i, k) in ev]
    json.dump(evidence, open(EVIDENCE, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"→ {EVIDENCE} ({sum(1 for v in evidence.values() if v)} rulings with matches)")
    return evidence


def judge_inputs(evidence):
    summaries = {(s["case_number"], s["lang"]): s["text"] for s in N.summary_anchors()}
    test = N.test_cases().set_index("case_number")
    out = {}
    for cn, refs in evidence.items():
        d = N.load_decision(N.TEST_SPLIT, test.loc[cn, "json_file"])
        lang = "fr" if d.get("language") == "fr" else "de"
        h = HEAD[lang]
        blocks = []
        for n, ref in enumerate(refs[:TOP], start=1):
            summ = summaries.get((ref["anchor"], lang)) or summaries.get((ref["anchor"], "fr" if lang == "de" else "de"))
            blocks.append("\n".join([
                f"### {h[0].format(n=n, case=ref['anchor'])}",
                f"{h[1]}: {summ[:SUMMARY_CHARS] if summ else h[2]}",
                f"{h[3].format(label=ref['anchor_passage']['label'])}:\n{ref['anchor_passage']['text'][:PARA_CHARS]}",
                f"{h[4].format(label=ref['query_passage']['label'])}:\n{ref['query_passage']['text'][:PARA_CHARS]}",
                f"{h[5]}: {', '.join(ref['shared_articles']) or '–'}"]))
        issue, _ = N.issue_text(d)
        out[cn] = {"lang": lang, "titel": f"{d['index'].get('subject_area') or ''} · {d['index'].get('title') or ''}",
                   "streitfrage": issue, "referenzen": "\n\n".join(blocks), "references": [r["anchor"] for r in refs[:TOP]],
                   "language": d.get("language"), "area": test.loc[cn, "area"]}
    return out


def run_judge(inputs):
    data = [{"input": {"case_number": cn, **{k: v for k, v in j.items() if k != "referenzen"}}, "metadata": {"area": j["area"]}}
            for cn, j in inputs.items()]

    async def task(*, item, **kw):
        cn = item["input"]["case_number"]
        j = inputs[cn]
        prompt = R.get_prompt("judge", j["lang"])
        messages = prompt.compile(fall=cn, titel=j["titel"], streitfrage=j["streitfrage"], referenzen=j["referenzen"])
        resp = await R.client.chat.completions.create(
            model="apertus-v1-5-70b", messages=messages, temperature=0.0, max_tokens=1500, langfuse_prompt=prompt,
            name=f"triage-judge-{j['lang']}", metadata={"case_number": cn, "prompt_lang": j["lang"], "split": N.TEST_SPLIT})
        parsed = R.parse_last_json(resp.choices[0].message.content or "")
        out = {"parse_ok": False, "prompt_lang": j["lang"]}
        if isinstance(parsed, dict):
            out.update(parsed)
            v = str(parsed.get("verdict") or "").strip().lower()
            out["verdict"] = v if v in VERDICTS else None
            out["own_legal_point_bool"] = to_decision(parsed.get("own_legal_point"))
            out["parse_ok"] = out["verdict"] is not None and out["own_legal_point_bool"] is not None
        return out

    res = R.lf.run_experiment(name="suva-triage-judge", run_name="apertus-v1-5-70b-judge-v1-q2-2026", data=data, task=task,
                              max_concurrency=8, description="Judge v1 on the 98 gated Q2/2026 rulings vs all Suva picks.",
                              metadata={"model": "apertus-v1-5-70b", "split": N.TEST_SPLIT})
    R.lf.flush()
    with open(JUDGE_OUT, "w", encoding="utf-8") as fh:
        for r in res.item_results:
            fh.write(json.dumps({"case_number": r.item["input"]["case_number"],
                                 "references": inputs[r.item["input"]["case_number"]]["references"],
                                 "output": r.output, "trace_id": r.trace_id}, ensure_ascii=False) + "\n")
    ok = sum(1 for r in res.item_results if (r.output or {}).get("parse_ok"))
    print(f"judge parsed {ok}/{len(res.item_results)} → {JUDGE_OUT}")


if __name__ == "__main__":
    ev = json.load(open(EVIDENCE, encoding="utf-8")) if os.path.exists(EVIDENCE) else match()
    run_judge(judge_inputs(ev))
