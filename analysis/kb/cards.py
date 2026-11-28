"""Step 1 of the knowledge approach: one legal-point card per ruling (220 gated train + 98 gated Q2/2026 test).

Each ruling is read once by Apertus 70B with the card prompt (card_prompts.py) in its own language
(de/it → DE prompt, fr → FR prompt). Runs as a Langfuse experiment "suva-kb-cards" on local items.
Outputs analysis/output/kb/cards_<split>.jsonl  (case_number, split, quarter, area, y, card, trace_id).
Run: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas \
       python analysis/kb/cards.py --split train|test [--limit N] [--concurrency K]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "llm_probe"), os.path.join(HERE, "..", "nn")]

import run_probe as R  # noqa: E402  (loads .env, Langfuse client, async Keera client)
import nn_common as N  # noqa: E402
from card_prompts import CARD_PROMPT_NAMES, CARD_PROMPTS, COURT_ACTIONS  # noqa: E402
from langfuse import Evaluation  # noqa: E402
from prompts import prompt_lang  # noqa: E402
from push_assets import push_one  # noqa: E402

MODEL = "apertus-v1-5-70b"
VERSION = "v1"
KB_OUT = os.path.join(N.OUT, "kb")
os.makedirs(KB_OUT, exist_ok=True)
CONS_HEAD, CONS_TAIL = 12000, 8000  # more of the considerations than the classify probe: the card needs the decisive point


def items(split):
    if split == "train":
        df = N.train_cases()
        rows = [(r.case_number, r.json_file, "train", r.quarter, r.area, bool(r.positive)) for r in df.itertuples()]
    else:
        df = N.test_cases()
        rows = [(r.case_number, r.json_file, N.TEST_SPLIT, "2026 Q2", r.area, None) for r in df.itertuples()]
    return [{"input": {"case_number": c, "json_file": j, "split": s},
             "expected_output": {"relevant": y},
             "metadata": {"quarter": q, "area": a}} for c, j, s, q, a, y in rows]


def excerpt(text):
    return text if len(text) <= CONS_HEAD + CONS_TAIL else text[:CONS_HEAD] + "\n[…]\n" + text[-CONS_TAIL:]


_prompts = {}


def get_prompt(lang):
    if lang not in _prompts:
        _prompts[lang] = R.lf.get_prompt(CARD_PROMPT_NAMES[lang], label="latest", type="chat")
    return _prompts[lang]


async def task(*, item, **kw):
    inp = item["input"] if isinstance(item, dict) else item.input
    d = N.load_decision(inp["split"], inp["json_file"])
    lang = prompt_lang(d.get("language"))
    prompt = get_prompt(lang)
    messages = prompt.compile(
        fall=d["case_number"], sachgebiet=d["index"].get("subject_area") or "", titel=d["index"].get("title") or "",
        kopf=(d.get("header") or "")[:R.HEAD_CHARS], sachverhalt=(d.get("facts") or "")[:R.FACTS_CHARS],
        erwaegungen=excerpt(d.get("considerations") or ""), dispositiv=(d.get("dispositive") or "")[:R.DISP_CHARS])
    resp = await R.client.chat.completions.create(
        model=MODEL, messages=messages, temperature=0.0, max_tokens=1500, langfuse_prompt=prompt,
        name=f"kb-card-{lang}", metadata={"case_number": inp["case_number"], "prompt_lang": lang})
    content = resp.choices[0].message.content or ""
    card = R.parse_last_json(content)
    ok = isinstance(card, dict)
    if ok:  # keep the card; an off-list enum value becomes None (e.g. the outcome "remanded" written into court_action)
        ca = str(card.get("court_action") or "").strip().lower()
        card["court_action"] = ca if ca in COURT_ACTIONS else None
    return {"parse_ok": ok, "prompt_lang": lang, "language": d.get("language"),
            "card": card if isinstance(card, dict) else None, "raw": None if ok else content[-1500:]}


def ev_card(*, output, **kw):
    out = [Evaluation(name="parse_ok", value=bool(output.get("parse_ok")), data_type="BOOLEAN")]
    if output.get("parse_ok"):
        c = output["card"]
        out.append(Evaluation(name="court_action", value=c["court_action"] or "invalid", data_type="CATEGORICAL",
                              comment=str(c.get("rule_stated") or "")[:400]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("train", "test"), required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--concurrency", type=int, default=8)
    a = ap.parse_args()
    for lang, messages in CARD_PROMPTS.items():
        push_one(R.lf, CARD_PROMPT_NAMES[lang], lang, messages, "kb card v1: structured legal-point card per ruling")
    data = items(a.split)[: a.limit] if a.limit else items(a.split)
    run_name = f"{MODEL}-cards-{VERSION}-{a.split}" + (f"-smoke{a.limit}" if a.limit else "")
    res = R.lf.run_experiment(name="suva-kb-cards", run_name=run_name, data=data, task=task, evaluators=[ev_card],
                              max_concurrency=a.concurrency,
                              description="Legal-point card per gated ruling (knowledge base, step 1).",
                              metadata={"model": MODEL, "version": VERSION, "split": a.split})
    R.lf.flush()
    path = os.path.join(KB_OUT, f"cards_{a.split}" + (f"_smoke{a.limit}" if a.limit else "") + ".jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for r in res.item_results:
            it, o = r.item, r.output or {}
            fh.write(json.dumps({**it["input"], **it["metadata"], "y": it["expected_output"]["relevant"], **o,
                                 "trace_id": r.trace_id}, ensure_ascii=False) + "\n")
    ok = sum(1 for r in res.item_results if (r.output or {}).get("parse_ok"))
    print(f"{ok}/{len(res.item_results)} cards parsed → {path}")


if __name__ == "__main__":
    main()
