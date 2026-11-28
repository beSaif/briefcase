"""Step 3 of the knowledge approach: every ruling answers every mined operator (yes/no) in one Apertus call.

The operators (operators_v1.json, mined on 2025 Q4 only) are asked in the ruling's language (DE for de/it, FR for fr).
The answer is one line per operator, "<id>: yes|no"; P(yes) for each operator is read from the answer token's
log-probabilities (falls back to 1/0 if the token is not found). Langfuse experiment "suva-kb-operators".
Output: analysis/output/kb/operators_<split>.csv  (case_number, split, quarter, area, y, one P(yes) column per operator)
Run: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas \
       python analysis/kb/run_operators.py --split train|test [--limit N]
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "llm_probe"), os.path.join(HERE, "..", "nn")]

import cards as K  # noqa: E402  (items(), excerpt(), run_probe client, nn_common)
from langfuse import Evaluation  # noqa: E402
from prompts import DE_USER, FR_USER, prompt_lang  # noqa: E402
from push_assets import push_one  # noqa: E402

R, N = K.R, K.N
VERSION = "v1"
OPS_FILE = os.path.join(K.KB_OUT, f"operators_{VERSION}.json")
YES, NO = {"yes", "ja", "oui"}, {"no", "nein", "non"}

HEAD = {
    "de": ("Du bist Jurist oder Juristin im Rechtsdienst der Suva. Lies das Urteil des Bundesgerichts und beantworte "
           "jede der folgenden Fragen ausschliesslich mit yes oder no, gestützt nur auf den Urteilstext.\n\nFragen:\n",
           "\n\nAntworte mit genau einer Zeile pro Frage in der Form «<id>: yes» oder «<id>: no», in der angegebenen "
           "Reihenfolge, ohne weiteren Text."),
    "fr": ("Vous êtes juriste au service juridique de la Suva. Lisez l'arrêt du Tribunal fédéral et répondez à chacune "
           "des questions suivantes uniquement par yes ou no, en vous fondant seulement sur le texte de l'arrêt.\n\nQuestions :\n",
           "\n\nRépondez par exactement une ligne par question, sous la forme « <id>: yes » ou « <id>: no », dans l'ordre "
           "indiqué, sans autre texte."),
}


def load_ops():
    return json.load(open(OPS_FILE, encoding="utf-8"))


def build_prompts(ops):
    out = {}
    for lang, user in (("de", DE_USER), ("fr", FR_USER)):
        qs = "\n".join(f"{o['id']}: {o[lang]}" for o in ops)
        out[lang] = [{"role": "system", "content": HEAD[lang][0] + qs + HEAD[lang][1]}, {"role": "user", "content": user}]
    return out


NAMES = {"de": "suva-kb-operators-de", "fr": "suva-kb-operators-fr"}
LINE = re.compile(r"^\s*([a-z]\d+[a-z0-9_]*)\s*:\s*(yes|no|ja|nein|oui|non)\b", re.I | re.M)


def answers(choice, ids):
    """P(yes) per operator id: from top logprobs of the first token after '<id>:' when available, else 1/0 from the text."""
    text = choice.message.content or ""
    hard = {m.group(1).lower(): float(m.group(2).lower() in YES) for m in LINE.finditer(text)}
    soft = {}
    toks = (choice.logprobs.content if choice.logprobs else None) or []
    buf = ""
    for t in toks:
        line = buf.rsplit("\n", 1)[-1]
        m = re.match(r"^\s*([a-z]\d+[a-z0-9_]*)\s*:\s*$", line, re.I)
        if m and t.token.strip():
            py = sum(math.exp(x.logprob) for x in (t.top_logprobs or []) if x.token.strip().lower() in YES)
            pn = sum(math.exp(x.logprob) for x in (t.top_logprobs or []) if x.token.strip().lower() in NO)
            if py + pn > 0:
                soft[m.group(1).lower()] = py / (py + pn)
        buf += t.token
    return {i: soft.get(i.lower(), hard.get(i.lower())) for i in ids}


def make_task(ops):
    ids = [o["id"] for o in ops]
    prompts = {}

    async def task(*, item, **kw):
        inp = item["input"]
        d = N.load_decision(inp["split"], inp["json_file"])
        lang = prompt_lang(d.get("language"))
        if lang not in prompts:
            prompts[lang] = R.lf.get_prompt(NAMES[lang], label="latest", type="chat")
        p = prompts[lang]
        messages = p.compile(
            fall=d["case_number"], sachgebiet=d["index"].get("subject_area") or "", titel=d["index"].get("title") or "",
            kopf=(d.get("header") or "")[:R.HEAD_CHARS], sachverhalt=(d.get("facts") or "")[:R.FACTS_CHARS],
            erwaegungen=K.excerpt(d.get("considerations") or ""), dispositiv=(d.get("dispositive") or "")[:R.DISP_CHARS])
        resp = await R.client.chat.completions.create(
            model=K.MODEL, messages=messages, temperature=0.0, max_tokens=40 * len(ids), logprobs=True, top_logprobs=10,
            langfuse_prompt=p, name=f"kb-operators-{lang}", metadata={"case_number": inp["case_number"], "prompt_lang": lang})
        a = answers(resp.choices[0], ids)
        n = sum(v is not None for v in a.values())
        return {"prompt_lang": lang, "answers": a, "answered": n, "parse_ok": n == len(ids),
                "raw": (resp.choices[0].message.content or "")[-1500:]}

    return task


def ev_answered(*, output, **kw):
    return Evaluation(name="answered_share", value=round(output.get("answered", 0) / max(len(output.get("answers", {})), 1), 3))


def main():
    import pandas as pd
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("train", "test"), required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--concurrency", type=int, default=8)
    a = ap.parse_args()
    ops = load_ops()
    for lang, messages in build_prompts(ops).items():
        push_one(R.lf, NAMES[lang], lang, messages, f"kb operators {VERSION}: {len(ops)} mined yes/no questions (Q4 only)")
    data = K.items(a.split)[: a.limit] if a.limit else K.items(a.split)
    run_name = f"{K.MODEL}-operators-{VERSION}-{a.split}" + (f"-smoke{a.limit}" if a.limit else "")
    res = R.lf.run_experiment(name="suva-kb-operators", run_name=run_name, data=data, task=make_task(ops),
                              evaluators=[ev_answered], max_concurrency=a.concurrency,
                              description=f"{len(ops)} mined yes/no operators per gated ruling; P(yes) from logprobs.",
                              metadata={"model": K.MODEL, "version": VERSION, "split": a.split})
    R.lf.flush()
    rows = []
    for r in res.item_results:
        it, o = r.item, r.output or {}
        rows.append({**it["input"], **it["metadata"], "y": it["expected_output"]["relevant"], "answered": o.get("answered"),
                     "trace_id": r.trace_id, **{k: v for k, v in (o.get("answers") or {}).items()}})
    path = os.path.join(K.KB_OUT, f"operators_{a.split}" + (f"_smoke{a.limit}" if a.limit else "") + ".csv")
    pd.DataFrame(rows).to_csv(path, index=False)
    full = sum(1 for r in res.item_results if (r.output or {}).get("parse_ok"))
    print(f"{full}/{len(rows)} rulings answered all {len(ops)} operators → {path}")


if __name__ == "__main__":
    main()
