"""Step 3: grounded judge (Apertus 70B). Each ruling is compared with its 2 best-matching Suva picks (step 2):
Suva's own summary of the pick, the pick's matching paragraph and the ruling's matching paragraph.
Answers: own_legal_point (yes|no) and verdict (new_aspect | departure | applied | different_issue) + reason.
Output: output/judge_<split>.jsonl
Run: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas \
       python analysis/relevance_pack/step3_judge.py --split train|test [--limit N]
"""
import argparse
import json
import os

import config as C
import data as D
import llm
from prompts_judge import JUDGE_PROMPTS, VERDICTS

HEAD = {
    "de": ("Referenz {n}: Urteil {case}, das die Suva in ihre Sammlung aufgenommen hat",
           "Zusammenfassung der Suva", "keine Zusammenfassung vorhanden",
           "Passende Erwägung im Referenzurteil ({label})", "Passende Erwägung im neuen Urteil ({label})",
           "Gemeinsam zitierte Artikel"),
    "fr": ("Référence {n} : arrêt {case}, retenu par la Suva dans son recueil",
           "Résumé de la Suva", "pas de résumé disponible",
           "Considérant correspondant de l'arrêt de référence ({label})", "Considérant correspondant du nouvel arrêt ({label})",
           "Articles cités en commun"),
}


def judge_inputs(split):
    evidence = json.load(open(os.path.join(C.OUTPUT, f"evidence_{split}.json"), encoding="utf-8"))
    summ = D.summaries()
    cases = D.cases(split).set_index("case_number")
    out = {}
    for cn, refs in evidence.items():
        r = cases.loc[cn]
        d = D.load_decision(r.split, r.json_file)
        lang = D.prompt_lang(d.get("language"))
        h = HEAD[lang]
        blocks = []
        for n, ref in enumerate(refs[:C.JUDGE_REFS], start=1):
            s = summ.get((ref["anchor"], lang)) or summ.get((ref["anchor"], "fr" if lang == "de" else "de"))
            blocks.append("\n".join([
                f"### {h[0].format(n=n, case=ref['anchor'])}",
                f"{h[1]}: {s[:C.SUMMARY_CHARS] if s else h[2]}",
                f"{h[3].format(label=ref['anchor_passage']['label'])}:\n{ref['anchor_passage']['text'][:C.PARA_CHARS]}",
                f"{h[4].format(label=ref['query_passage']['label'])}:\n{ref['query_passage']['text'][:C.PARA_CHARS]}",
                f"{h[5]}: {', '.join(ref['shared_articles']) or '–'}"]))
        out[cn] = {"lang": lang, "titel": f"{d['index'].get('subject_area') or ''} · {d['index'].get('title') or ''}",
                   "streitfrage": D.issue_text(d), "referenzen": "\n\n".join(blocks),
                   "references": [x["anchor"] for x in refs[:C.JUDGE_REFS]], "area": r.area, "quarter": r.quarter,
                   "y": None if r.y is None else bool(r.y)}
    return out


def make_task(inputs):
    lf, client = llm.clients()
    prompts = {}

    async def task(*, item, **kw):
        cn = item["input"]["case_number"]
        j = inputs[cn]
        if j["lang"] not in prompts:
            prompts[j["lang"]] = lf.get_prompt(C.JUDGE_PROMPTS[j["lang"]], label=C.PROMPT_LABEL, type="chat")
        p = prompts[j["lang"]]
        resp = await client.chat.completions.create(
            model=C.LLM, messages=p.compile(fall=cn, titel=j["titel"], streitfrage=j["streitfrage"], referenzen=j["referenzen"]),
            temperature=0.0, max_tokens=1500, langfuse_prompt=p, name=f"triage-judge-{j['lang']}",
            metadata={"case_number": cn, "prompt_lang": j["lang"]})
        parsed = llm.parse_last_json(resp.choices[0].message.content or "")
        out = {"parse_ok": False, "prompt_lang": j["lang"]}
        if isinstance(parsed, dict):
            out.update(parsed)
            v = str(parsed.get("verdict") or "").strip().lower()
            out["verdict"] = v if v in VERDICTS else None
            out["own_legal_point_bool"] = llm.to_bool(parsed.get("own_legal_point"))
            out["parse_ok"] = out["verdict"] is not None and out["own_legal_point_bool"] is not None
        return out

    return task


def ev_verdict(*, output, **kw):
    from langfuse import Evaluation
    if not output.get("parse_ok"):
        return Evaluation(name="parse_ok", value=False, data_type="BOOLEAN")
    return [Evaluation(name="parse_ok", value=True, data_type="BOOLEAN"),
            Evaluation(name="verdict", value=output["verdict"], data_type="CATEGORICAL", comment=str(output.get("reason") or "")[:400])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("train", "test"), required=True)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    llm.push_prompts(JUDGE_PROMPTS, C.JUDGE_PROMPTS, "judge v1: grounded in picked rulings + Suva summaries")
    inputs = judge_inputs(a.split)
    data = [{"input": {"case_number": cn}, "expected_output": {"relevant": j["y"]},
             "metadata": {"area": j["area"], "quarter": j["quarter"]}} for cn, j in inputs.items()]
    data = data[: a.limit] if a.limit else data
    tag = a.split + (f"-smoke{a.limit}" if a.limit else "")
    results = llm.run(C.EXPERIMENTS["judge"], f"{C.LLM}-judge-v1-pack-{tag}", data, make_task(inputs), [ev_verdict],
                      "Grounded judge vs the 2 best-matching Suva picks (relevance pack, step 3).",
                      {"model": C.LLM, "split": a.split})
    path = os.path.join(C.OUTPUT, f"judge_{a.split}" + (f"_smoke{a.limit}" if a.limit else "") + ".jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for r in results:
            cn = r.item["input"]["case_number"]
            fh.write(json.dumps({"case_number": cn, "references": inputs[cn]["references"], "output": r.output,
                                 "trace_id": r.trace_id}, ensure_ascii=False) + "\n")
    print(f"{sum(1 for r in results if (r.output or {}).get('parse_ok'))}/{len(results)} verdicts parsed → {path}")


if __name__ == "__main__":
    main()
