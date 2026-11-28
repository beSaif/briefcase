"""Step 1: one legal-point card per gated ruling (Apertus 70B, prompt in the ruling's language).

The card records what the court decided and HOW: legal question, decisive provisions, leading cases, concepts,
court_action (interpret | refine | extend | confirm_disputed | apply_to_facts | arbitrariness_only | depart | procedural),
standard of review, revised law, rule stated, outcome, winner, insurer, evidence quote.
Output: output/cards_<split>.jsonl
Run: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas \
       python analysis/relevance_pack/step1_cards.py --split train|test [--limit N]
"""
import argparse
import json
import os

import config as C
import data as D
import llm
from prompts_card import CARD_PROMPTS, COURT_ACTIONS


def excerpt(text):
    """Head and tail of the considerations: admissibility sits at the start, the decisive reasoning often at the end."""
    return text if len(text) <= C.CONS_HEAD + C.CONS_TAIL else text[:C.CONS_HEAD] + "\n[…]\n" + text[-C.CONS_TAIL:]


def items(split):
    return [{"input": {"case_number": r.case_number, "json_file": r.json_file, "split": r.split},
             "expected_output": {"relevant": None if r.y is None else bool(r.y)},
             "metadata": {"quarter": r.quarter, "area": r.area}} for r in D.cases(split).itertuples()]


def make_task():
    lf, client = llm.clients()
    prompts = {}

    async def task(*, item, **kw):
        inp = item["input"]
        d = D.load_decision(inp["split"], inp["json_file"])
        lang = D.prompt_lang(d.get("language"))
        if lang not in prompts:
            prompts[lang] = lf.get_prompt(C.CARD_PROMPTS[lang], label=C.PROMPT_LABEL, type="chat")
        p = prompts[lang]
        messages = p.compile(
            fall=d["case_number"], sachgebiet=d["index"].get("subject_area") or "", titel=d["index"].get("title") or "",
            kopf=(d.get("header") or "")[:C.HEAD_CHARS], sachverhalt=(d.get("facts") or "")[:C.FACTS_CHARS],
            erwaegungen=excerpt(d.get("considerations") or ""), dispositiv=(d.get("dispositive") or "")[:C.DISP_CHARS])
        resp = await client.chat.completions.create(
            model=C.LLM, messages=messages, temperature=0.0, max_tokens=1500, langfuse_prompt=p,
            name=f"kb-card-{lang}", metadata={"case_number": inp["case_number"], "prompt_lang": lang})
        content = resp.choices[0].message.content or ""
        card = llm.parse_last_json(content)
        ok = isinstance(card, dict)
        if ok:  # an off-list enum value (e.g. the outcome "remanded" written into court_action) becomes None
            ca = str(card.get("court_action") or "").strip().lower()
            card["court_action"] = ca if ca in COURT_ACTIONS else None
        return {"parse_ok": ok, "prompt_lang": lang, "language": d.get("language"),
                "card": card if ok else None, "raw": None if ok else content[-1500:]}

    return task


def ev_card(*, output, **kw):
    from langfuse import Evaluation
    out = [Evaluation(name="parse_ok", value=bool(output.get("parse_ok")), data_type="BOOLEAN")]
    if output.get("parse_ok"):
        out.append(Evaluation(name="court_action", value=output["card"]["court_action"] or "invalid", data_type="CATEGORICAL",
                              comment=str(output["card"].get("rule_stated") or "")[:400]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("train", "test"), required=True)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    llm.push_prompts(CARD_PROMPTS, C.CARD_PROMPTS, "kb card v1: structured legal-point card per ruling")
    data = items(a.split)[: a.limit] if a.limit else items(a.split)
    tag = f"{a.split}" + (f"-smoke{a.limit}" if a.limit else "")
    results = llm.run(C.EXPERIMENTS["cards"], f"{C.LLM}-cards-v1-{tag}", data, make_task(), [ev_card],
                      "Legal-point card per gated ruling (relevance pack, step 1).", {"model": C.LLM, "split": a.split})
    path = os.path.join(C.OUTPUT, f"cards_{a.split}" + (f"_smoke{a.limit}" if a.limit else "") + ".jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for r in results:
            it, o = r.item, r.output or {}
            fh.write(json.dumps({**it["input"], **it["metadata"], "y": it["expected_output"]["relevant"], **o,
                                 "trace_id": r.trace_id}, ensure_ascii=False) + "\n")
    print(f"{sum(1 for r in results if (r.output or {}).get('parse_ok'))}/{len(results)} cards parsed → {path}")


if __name__ == "__main__":
    main()
