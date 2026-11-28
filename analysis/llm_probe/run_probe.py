"""Run an Apertus probe over the gated-train dataset as a Langfuse experiment.

Modes:
  score     0–100 relevance score (prompts suva-triage-relevance-de/-fr)            run name <model>-matched-lang-v1
  classify  yes/no decision with reasons (prompts suva-triage-classify-de/-fr)      run name <model>-classify-v1
  classify_v2  calibrated yes/no (default no, UVG hook required, stricter IV bar)   run name <model>-classify-v2-p3 (earlier texts: -classify-v2, -classify-v2-p2)
              (prompts suva-triage-classify-v2-de/-fr). Adds the `correct` score: model decision == Suva's pick.

Usage: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas \
         python analysis/llm_probe/run_probe.py <model> [--mode score|classify|classify_v2] [--limit N] [--concurrency K]
  model: apertus-v1-5-70b | apertus-v1-5-70b-thinking
Writes analysis/output/llm_probe/<run_name>.jsonl (one line per case) next to the Langfuse run.
"""
import argparse
import json
import os
import re

import probe_common as C
from probe_common import auc, best_f2, classification_metrics

C.load_env()

from langfuse import Evaluation, get_client  # noqa: E402
from langfuse.openai import AsyncOpenAI  # noqa: E402

from iv_prompts import IV_PROMPTS, IV_YN_PROMPTS, LEVELS  # noqa: E402
from judge_prompts import VERDICTS  # noqa: E402
from prompts import prompt_lang, to_decision  # noqa: E402

PROMPT_VERSION_TAG = "v1"
FACTS_CHARS, CONS_HEAD, CONS_TAIL, DISP_CHARS, HEAD_CHARS = 3000, 8000, 4000, 1500, 2500
MODES = {
    "score": {"names": C.PROMPT_NAMES, "generation": "triage-relevance", "experiment": "suva-triage-relevance",
              "run_suffix": "matched-lang", "max_tokens": 1500},
    "judge": {"names": C.JUDGE_PROMPT_NAMES, "generation": "triage-judge", "experiment": "suva-triage-judge",
              "run_suffix": "judge", "max_tokens": 1500},
    "iv_filter": {"names": C.IV_PROMPT_NAMES, "generation": "triage-iv-filter", "experiment": "suva-triage-classify",
                  "run_suffix": "classify", "max_tokens": 1500, "version": "v2-p4-iv", "area": "IV"},
    "iv_logprob": {"names": C.IV_YN_PROMPT_NAMES, "generation": "triage-iv-yesno", "experiment": "suva-triage-classify",
                   "run_suffix": "classify", "max_tokens": 1, "version": "v2-p4-logprob", "area": "IV"},
    "classify": {"names": C.CLASSIFY_PROMPT_NAMES, "generation": "triage-classify", "experiment": "suva-triage-classify",
                 "run_suffix": "classify", "max_tokens": 2000},
    "classify_v2": {"names": C.CLASSIFY_V2_PROMPT_NAMES, "generation": "triage-classify-v2", "experiment": "suva-triage-classify",
                    "run_suffix": "classify", "max_tokens": 2000, "version": "v2-p3"},
}
CLASSIFY_MODES = {"classify", "classify_v2"}

lf = get_client()
# Async client: the experiment runner is asyncio-based, and a synchronous task blocks its event loop,
# which silently serialises all calls regardless of max_concurrency.
client = AsyncOpenAI(base_url=os.environ["KEERA_ENDPOINT"].rstrip("/"), api_key=os.environ["CSCS_API_KEY"],
                     max_retries=4, timeout=600)
_prompts = {}


def get_prompt(mode, lang):
    key = (mode, lang)
    if key not in _prompts:
        _prompts[key] = lf.get_prompt(MODES[mode]["names"][lang], label=C.PROMPT_LABEL, type="chat")
    return _prompts[key]


def considerations_excerpt(text):
    """Head and tail of the considerations: admissibility/standard of review sit at the start, the decisive reasoning often at the end."""
    if len(text) <= CONS_HEAD + CONS_TAIL:
        return text
    return text[:CONS_HEAD] + "\n[…]\n" + text[-CONS_TAIL:]


def salvage_classify(text):
    """Fallback when the JSON is malformed (e.g. a stray quote inside a text value): pull out the decision fields by regex.

    Returns a dict only if a decision is found, so a genuinely unreadable answer still counts as a parse failure.
    """
    m = re.search(r'"decision"\s*:\s*"([^"]+)"', text or "")
    if not m:
        return None
    out = {"decision": m.group(1), "salvaged": True}
    for key in ("confidence", "issue_type", "clarifies_rule", "uvg_hook"):
        k = re.search(rf'"{key}"\s*:\s*"([^"]*)"', text)
        if k:
            out[key] = k.group(1)
    r = re.search(r'"reason"\s*:\s*"(.*?)"\s*,\s*"confidence"', text, flags=re.S)
    if r:
        out["reason"] = r.group(1)
    return out


def parse_last_json(text):
    """Return the last top-level JSON object in the text (thinking models may write reasoning before it)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    found, depth, start = None, 0, None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                try:
                    found = json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    pass
    return found


YES_TOKENS, NO_TOKENS = {"yes", "ja", "oui"}, {"no", "nein", "non"}


async def yes_probability(model, messages, prompt, cfg, lang, inp):
    """One-token answer; P(yes) = sum of yes-like top tokens / (yes-like + no-like), from the first token's top-20 logprobs."""
    import math
    resp = await client.chat.completions.create(
        model=model, messages=messages, temperature=0.0, max_tokens=1, logprobs=True, top_logprobs=20,
        langfuse_prompt=prompt, name=f"{cfg['generation']}-{lang}",
        metadata={"case_number": inp["case_number"], "prompt_lang": lang, "decision_lang": inp["language"]})
    ch = resp.choices[0]
    top = (ch.logprobs.content[0].top_logprobs if ch.logprobs and ch.logprobs.content else []) or []
    py = sum(math.exp(t.logprob) for t in top if t.token.strip().lower() in YES_TOKENS)
    pn = sum(math.exp(t.logprob) for t in top if t.token.strip().lower() in NO_TOKENS)
    ok = py + pn > 0
    return {"parse_ok": ok, "prompt_lang": lang, "answer": ch.message.content, "p_yes": py / (py + pn) if ok else None,
            "mass_yes_no": round(py + pn, 4), "relevance": round(100 * py / (py + pn), 3) if ok else None,
            "decision_bool": (py >= pn) if ok else None}


def make_task(model, mode):
    cfg = MODES[mode]
    max_tokens = 6000 if "thinking" in model else cfg["max_tokens"]

    judge_inputs = json.load(open(C.JUDGE_INPUTS, encoding="utf-8")) if mode == "judge" else None

    async def task(*, item, **kwargs):
        inp = item.input
        d = C.load_decision(inp["json_file"])
        lang = prompt_lang(inp["language"])
        prompt = get_prompt(mode, lang)  # cached after the first call per language, so this rarely blocks
        if mode == "judge":
            j = judge_inputs[inp["case_number"]]
            messages = prompt.compile(fall=d["case_number"], titel=j["titel"], streitfrage=j["streitfrage"],
                                      referenzen=j["referenzen"])
        else:
            messages = prompt.compile(
                fall=d["case_number"], sachgebiet=d["index"].get("subject_area") or "", titel=d["index"].get("title") or "",
                kopf=(d.get("header") or "")[:HEAD_CHARS], sachverhalt=(d.get("facts") or "")[:FACTS_CHARS],
                erwaegungen=considerations_excerpt(d.get("considerations") or ""), dispositiv=(d.get("dispositive") or "")[:DISP_CHARS])
        if mode == "iv_logprob":
            return await yes_probability(model, messages, prompt, cfg, lang, inp)
        resp = await client.chat.completions.create(
            model=model, messages=messages, temperature=0.0, max_tokens=max_tokens,
            langfuse_prompt=prompt, name=f"{cfg['generation']}-{lang}",
            metadata={"case_number": inp["case_number"], "prompt_lang": lang, "decision_lang": inp["language"],
                      "suva_pick": bool(item.expected_output["relevant"])})  # ground truth, visible on the generation
        content = resp.choices[0].message.content or ""
        parsed = parse_last_json(content)
        out = {"parse_ok": isinstance(parsed, dict), "prompt_lang": lang}
        if isinstance(parsed, dict):
            out.update(parsed)
            if mode in CLASSIFY_MODES:
                out["decision_bool"] = to_decision(parsed.get("decision"))
                out["parse_ok"] = out["decision_bool"] is not None
            if mode == "iv_filter":
                lv = str(parsed.get("level") or "").strip().lower()
                out["level"] = lv if lv in LEVELS else None
                out["decision_bool"] = None if out["level"] is None else out["level"] != "clear_no"
                out["parse_ok"] = out["level"] is not None
            if mode == "judge":
                v = str(parsed.get("verdict") or "").strip().lower()
                out["verdict"] = v if v in VERDICTS else None
                out["own_legal_point_bool"] = to_decision(parsed.get("own_legal_point"))
                out["parse_ok"] = out["verdict"] is not None and out["own_legal_point_bool"] is not None
        else:
            salvaged = salvage_classify(content) if mode in CLASSIFY_MODES else None
            if salvaged:
                out.update(salvaged)
                out["decision_bool"] = to_decision(salvaged.get("decision"))
                out["parse_ok"] = out["decision_bool"] is not None
            out["raw"] = content[-2000:]
        return out

    return task


# ---------- item-level evaluators (scores on each trace) ----------
def _relevance(output):
    try:
        return float(output.get("relevance"))
    except (TypeError, ValueError):
        return None


def ev_parse(*, output, **kw):
    return Evaluation(name="parse_ok", value=bool(output.get("parse_ok")), data_type="BOOLEAN")


def ev_relevance(*, output, **kw):
    r = _relevance(output)
    return [] if r is None else Evaluation(name="relevance", value=r, data_type="NUMERIC")


def ev_correct50(*, output, expected_output, **kw):
    r = _relevance(output)
    if r is None:
        return []
    ok = (r >= 50) == bool(expected_output["relevant"])
    return Evaluation(name="correct_at_50", value=ok, data_type="BOOLEAN",
                      comment=f"relevance {r:.0f}, Suva picked: {expected_output['relevant']}")


def ev_issue_type(*, output, **kw):
    t = output.get("issue_type")
    return [] if not t else Evaluation(name="issue_type", value=str(t), data_type="CATEGORICAL")


def ev_decision(*, output, **kw):
    d = output.get("decision_bool")
    return [] if d is None else Evaluation(name="decision", value=bool(d), data_type="BOOLEAN",
                                           comment=str(output.get("reason") or "")[:500])


def ev_correct(*, output, expected_output, **kw):
    """Is the model's yes/no the same as Suva's pick? Filter `correct = false` in the Langfuse experiment view to see every miss."""
    d = output.get("decision_bool")
    if d is None:
        return []
    y = bool(expected_output["relevant"])
    return Evaluation(name="correct", value=(bool(d) == y), data_type="BOOLEAN",
                      comment=f"Suva picked: {y}. Model said: {bool(d)} ({output.get('confidence')}). "
                              f"{str(output.get('reason') or '')[:350]}")


def ev_outcome_class(*, output, expected_output, **kw):
    """TP/FP/FN/TN against Suva's pick, with the model's reason, so misses can be filtered in the Langfuse UI."""
    d = output.get("decision_bool")
    if d is None:
        return []
    y = bool(expected_output["relevant"])
    cls = {(True, True): "TP", (True, False): "FP", (False, True): "FN", (False, False): "TN"}[(d, y)]
    return Evaluation(name="outcome_class", value=cls, data_type="CATEGORICAL",
                      comment=f"Suva picked: {y}. Model ({output.get('confidence')}): {str(output.get('reason') or '')[:400]}")


# ---------- run-level evaluators ----------
def _pairs(item_results, subset=None):
    rows = []
    for r in item_results:
        rel = _relevance(r.output or {})
        if rel is None:
            continue
        meta = getattr(r.item, "metadata", None) or {}
        if subset and not subset(meta):
            continue
        rows.append((rel, bool(r.item.expected_output["relevant"])))
    return rows


def run_metrics(*, item_results, **kw):
    rows = _pairs(item_results)
    evals = []
    a = auc(rows)
    if a is not None:
        evals.append(Evaluation(name="auc", value=round(a, 4)))
    f2, t, p, r = best_f2(rows)
    evals.append(Evaluation(name="best_f2", value=round(f2, 4), comment=f"threshold {t}, precision {p:.2f}, recall {r:.2f}"))
    n_pos = sum(y for _, y in rows)
    top = sorted(rows, key=lambda x: -x[0])[:n_pos]
    evals.append(Evaluation(name="recall_at_npos", value=round(sum(y for _, y in top) / max(n_pos, 1), 4),
                            comment=f"recall when keeping the top {n_pos}"))
    for name, cond in {"auc_q4_2025": lambda m: m.get("quarter") == "2025 Q4",
                       "auc_q1_2026": lambda m: m.get("quarter") == "2026 Q1",
                       "auc_uv": lambda m: m.get("area") == "UV/MV",
                       "auc_iv": lambda m: m.get("area") == "IV"}.items():
        v = auc(_pairs(item_results, cond))
        if v is not None:
            evals.append(Evaluation(name=name, value=round(v, 4)))
    parsed = sum(1 for r in item_results if (r.output or {}).get("parse_ok"))
    evals.append(Evaluation(name="parse_rate", value=round(parsed / max(len(item_results), 1), 4)))
    return evals


def ev_verdict(*, output, expected_output, **kw):
    """Verdict and own-legal-point as categorical scores; Suva's label and the model's reason in the comment."""
    if not output.get("parse_ok"):
        return []
    note = f"Suva picked: {bool(expected_output['relevant'])}. {str(output.get('reason') or '')[:400]}"
    return [Evaluation(name="verdict", value=output["verdict"], data_type="CATEGORICAL", comment=note),
            Evaluation(name="own_legal_point", value=bool(output["own_legal_point_bool"]), data_type="BOOLEAN",
                       comment=str(output.get("legal_point") or "")[:400])]


def judge_run_metrics(*, item_results, **kw):
    """How often Suva picked a ruling, per verdict and per own_legal_point answer (the judge's usefulness on train)."""
    evals = []
    groups = {}
    for r in item_results:
        o = r.output or {}
        if not o.get("parse_ok"):
            continue
        y = bool(r.item.expected_output["relevant"])
        for key in (f"pick_rate_{o['verdict']}", f"pick_rate_own_point_{'yes' if o['own_legal_point_bool'] else 'no'}"):
            groups.setdefault(key, []).append(y)
    for key, ys in sorted(groups.items()):
        evals.append(Evaluation(name=key, value=round(sum(ys) / len(ys), 4), comment=f"{sum(ys)} picked of {len(ys)}"))
    parsed = sum(1 for r in item_results if (r.output or {}).get("parse_ok"))
    evals.append(Evaluation(name="parse_rate", value=round(parsed / max(len(item_results), 1), 4)))
    return evals


def ev_level(*, output, expected_output, **kw):
    if not output.get("level"):
        return []
    return Evaluation(name="iv_level", value=output["level"], data_type="CATEGORICAL",
                      comment=f"Suva picked: {bool(expected_output['relevant'])}. {str(output.get('reason') or '')[:400]}")


def iv_run_metrics(*, item_results, **kw):
    """Pick rate per level, per quarter: a level is worth keeping on the list when its pick rate is above ~15 %."""
    evals = []
    for q in ("2025 Q4", "2026 Q1"):
        for lv in LEVELS:
            ys = [bool(r.item.expected_output["relevant"]) for r in item_results
                  if (r.output or {}).get("level") == lv and (r.item.metadata or {}).get("quarter") == q]
            if ys:
                evals.append(Evaluation(name=f"pick_rate_{lv}_{q[-2:].lower()}", value=round(sum(ys) / len(ys), 4),
                                        comment=f"{sum(ys)} picked of {len(ys)} ({q})"))
    return evals


def classify_run_metrics(*, item_results, **kw):
    def rows(subset=None):
        out = []
        for r in item_results:
            d = (r.output or {}).get("decision_bool")
            meta = getattr(r.item, "metadata", None) or {}
            if d is None or (subset and not subset(meta)):
                continue
            out.append((bool(d), bool(r.item.expected_output["relevant"])))
        return out

    m = classification_metrics(rows())
    evals = [Evaluation(name=k, value=round(m[k], 4)) for k in ("recall", "precision", "f2", "accuracy")]
    evals.append(Evaluation(name="predicted_yes", value=m["tp"] + m["fp"],
                            comment=f"TP {m['tp']}, FP {m['fp']}, FN {m['fn']}, TN {m['tn']}"))
    for name, cond in {"recall_uv": lambda x: x.get("area") == "UV/MV", "recall_iv": lambda x: x.get("area") == "IV",
                       "recall_q4_2025": lambda x: x.get("quarter") == "2025 Q4",
                       "recall_q1_2026": lambda x: x.get("quarter") == "2026 Q1"}.items():
        sub = classification_metrics(rows(cond))
        if sub["tp"] + sub["fn"]:
            evals.append(Evaluation(name=name, value=round(sub["recall"], 4), comment=f"TP {sub['tp']}, FN {sub['fn']}"))
    parsed = sum(1 for r in item_results if (r.output or {}).get("parse_ok"))
    evals.append(Evaluation(name="parse_rate", value=round(parsed / max(len(item_results), 1), 4)))
    return evals


def _outcome(output, expected):
    d = (output or {}).get("decision_bool")
    if d is None:
        return None
    return {(True, True): "TP", (True, False): "FP", (False, True): "FN", (False, False): "TN"}[(bool(d), bool(expected["relevant"]))]


def _correct(output, expected):
    d = (output or {}).get("decision_bool")
    return None if d is None else bool(d) == bool(expected["relevant"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--mode", choices=sorted(MODES), default="score")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--concurrency", type=int, default=6)
    a = ap.parse_args()
    cfg = MODES[a.mode]

    dataset = lf.get_dataset(C.DATASET)
    version = cfg.get("version", PROMPT_VERSION_TAG)
    run_name = f"{a.model}-{cfg['run_suffix']}-{version}" + (f"-smoke{a.limit}" if a.limit else "")
    items = [i for i in dataset.items if not cfg.get("area") or (i.metadata or {}).get("area") == cfg["area"]]
    items = items[: a.limit] if a.limit else items
    if a.mode in ("iv_filter", "iv_logprob"):  # push only this prompt set (push_assets.py would also overwrite other sets' "latest")
        from push_assets import push_one
        texts, names, commit = ((IV_PROMPTS, C.IV_PROMPT_NAMES, "classify v2-p4: IV-only filter, 3 levels, Q4 contrast examples")
                                if a.mode == "iv_filter" else
                                (IV_YN_PROMPTS, C.IV_YN_PROMPT_NAMES, "classify v2-p4-logprob: IV-only, one-word yes/no, P(yes) from logprobs"))
        for lang, messages in texts.items():
            push_one(lf, names[lang], lang, messages, commit)
    if a.mode == "score":
        evaluators, run_evaluators = [ev_parse, ev_relevance, ev_correct50, ev_issue_type], [run_metrics]
        description = "Apertus relevance probe on the H2-gated train set, prompt language matched to the ruling."
    elif a.mode == "iv_logprob":
        evaluators, run_evaluators = [ev_parse, ev_relevance, ev_decision], [run_metrics]
        description = ("Classify v2-p4-logprob: IV rulings only, one-word yes/no; relevance = 100 × P(yes) from token "
                       "logprobs. Cut-off chosen on 2025 Q4, tested on 2026 Q1 (iv_eval.py).")
    elif a.mode == "iv_filter":
        evaluators, run_evaluators = [ev_parse, ev_decision, ev_outcome_class, ev_level], [classify_run_metrics, iv_run_metrics]
        description = ("Classify v2-p4: IV rulings only. Filter that drops clear non-picks (clear_no | possible | likely); "
                       "UV/MV rulings are all kept by rule. Contrast examples from 2025 Q4.")
    elif a.mode == "judge":
        evaluators, run_evaluators = [ev_parse, ev_verdict], [judge_run_metrics]
        description = ("Grounded judge: each gated train ruling vs its 2 best-matching rulings Suva picked before it "
                       "(passage matching, bge-m3), with Suva's summaries; verdict + own legal point.")
    else:
        evaluators, run_evaluators = [ev_parse, ev_decision, ev_correct, ev_outcome_class, ev_issue_type], [classify_run_metrics]
        description = "Apertus yes/no classification with reasons on the H2-gated train set, prompt language matched to the ruling."
    result = lf.run_experiment(
        name=cfg["experiment"], run_name=run_name, description=description,
        data=items, task=make_task(a.model, a.mode), evaluators=evaluators, run_evaluators=run_evaluators,
        max_concurrency=a.concurrency,
        metadata={"model": a.model, "mode": a.mode, "prompt_version": version, "prompt_lang": "matched"})
    lf.flush()

    path = os.path.join(C.PROBE_OUT, f"{run_name}.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for r in result.item_results:
            fh.write(json.dumps({"case_number": r.item.input["case_number"], "relevant": r.item.expected_output["relevant"],
                                 "metadata": r.item.metadata, "output": r.output, "trace_id": r.trace_id, "mode": "classify" if a.mode in CLASSIFY_MODES else a.mode,
                                 "outcome_class": _outcome(r.output, r.item.expected_output),
                                 "correct": _correct(r.output, r.item.expected_output)},
                                ensure_ascii=False) + "\n")
    print(result.format())
    for e in result.run_evaluations:
        print(f"  {e.name}: {e.value}" + (f"  ({e.comment})" if e.comment else ""))
    print(f"→ {path}")
    if not os.environ.get("SKIP_ANNOTATE"):
        import annotate_generations  # scores suva_pick / gen_correct / gen_outcome_class onto each generation
        annotate_generations.annotate(path)
    if result.experiment_url:
        print(f"→ {result.experiment_url}")


if __name__ == "__main__":
    main()
