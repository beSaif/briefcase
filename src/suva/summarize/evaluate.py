"""Leave-one-out evaluation against Suva's 55 human DE/FR summaries.

For every example judgement the pipeline runs with that case excluded from the few-shot pool and
from the attested terminology (exclude_case), and without UI feedback.  Metrics: length ratio,
ROUGE-L, chrF, consideration / article agreement with the human summary, grounding (refs, articles,
numbers found in the judgement — computed for the human summaries too as a reference point),
outcome correctness against the dispositive, terminology recall, wrong-language residue, and an
optional blind pairwise Apertus-as-judge comparison (both orders).

    suva summarize --eval --set dev --tag anchor-v1
    suva summarize --eval --set test --tag final --judge --baseline
    suva summarize --eval --report final         # write results/summary_eval.json + samples md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

from .. import config, llm, store
from . import metrics as M
from . import pipeline
from . import source as S
from . import verify

RUN_DIR = config.VAR_DIR / "summary_eval"
N_DEV = 12


def split(cases: list[str]) -> tuple[list[str], list[str]]:
    order = sorted(cases, key=lambda x: hashlib.md5(x.encode()).hexdigest())
    return sorted(order[:N_DEV]), sorted(order[N_DEV:])


def _examples(c) -> list[dict]:
    return [dict(r) for r in c.execute("SELECT case_number, decision_id, text_de, text_fr, author FROM examples "
                                       "WHERE decision_id IS NOT NULL ORDER BY case_number")]


# ------------------------------------------------------------------ zero-shot baseline ("generic summariser")
def baseline(c, decision_id: str) -> dict:
    src = S.load(c, decision_id)
    out = {}
    for lang, instr in (("de", "Fasse das folgende Urteil des Schweizerischen Bundesgerichts auf Deutsch auf etwa "
                                "einer halben Seite zusammen."),
                        ("fr", "Résumez en français, sur environ une demi-page, l'arrêt suivant du Tribunal fédéral suisse.")):
        t = llm.chat([{"role": "user", "content": instr + "\n\n" + src.text_for_prompt()}], max_tokens=1200)
        out[lang] = {"text": t.strip(), "meta": {}}
    return out


# ------------------------------------------------------------------ scoring
def score_case(c, ex: dict, gen: dict) -> dict:
    src = S.load(c, ex["decision_id"])
    res = {"case_number": ex["case_number"], "author": ex["author"], "source_language": src.language,
           "dispositive_outcome": src.outcome, "appellant": src.appellant}
    for lang in ("de", "fr"):
        human = ex["text_" + lang]
        ours = gen[lang]["text"]
        vo, vh = verify.check(ours, src, lang), verify.check(human, src, lang)
        so, _ = verify.stated_outcome(ours)
        sh, _ = verify.stated_outcome(human)
        r = {
            "words": len(ours.split()), "human_words": len(human.split()),
            "length_ratio": len(ours.split()) / max(1, len(human.split())),
            "rougeL": M.rouge_l(human, ours), "chrF": M.chrf(human, ours),
            "consid": M.prf(set(S.cited_considerations(human)), set(S.cited_considerations(ours))),
            "articles": M.prf(set(S.cited_articles(human)), set(S.cited_articles(ours))),
            "ours_consid_not_in_source": len(vo["considerations"]["not_found"]),
            "ours_consid_cited": len(vo["considerations"]["cited"]),
            "human_consid_not_in_source": len(vh["considerations"]["not_found"]),
            "ours_articles_not_in_source": len(vo["articles"]["not_found"]),
            "ours_articles_cited": len(vo["articles"]["cited"]),
            "human_articles_not_in_source": len(vh["articles"]["not_found"]),
            "ours_numbers_not_in_source": sum(len(v) for v in vo["numbers"].values()),
            "human_numbers_not_in_source": sum(len(v) for v in vh["numbers"].values()),
            "ours_outcome": so, "human_outcome": sh,
            "ours_outcome_correct": (so == src.outcome) if so else None,
            "human_outcome_correct": (sh == src.outcome) if sh else None,
            "terms": M.term_recall(human, ours, lang, exclude_case=ex["case_number"]),
            "ours_residue": len(vo["language_residue"]), "human_residue": len(vh["language_residue"]),
            "ours_problems": len(vo["problems"]), "human_problems": len(vh["problems"]),
            "suva_misnamed": int(any("Suva ist nicht Partei" in p or "La Suva n'est pas partie" in p for p in vo["problems"])),
            "repaired": bool(gen[lang].get("meta", {}).get("repaired")),
            "llm_calls": gen[lang].get("meta", {}).get("llm_calls"),
            "seconds": gen[lang].get("meta", {}).get("seconds"),
            "analysis_seconds": gen[lang].get("meta", {}).get("analysis_seconds"),
            "fewshot_native": sum(1 for f in gen[lang].get("meta", {}).get("fewshot", []) if f.get("native")),
        }
        res[lang] = r
    return res


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 4) if xs else None


def aggregate(scored: list[dict]) -> dict:
    agg = {"n": len(scored)}
    for lang in ("de", "fr"):
        R = [s[lang] for s in scored]
        cons_tp = sum(r["consid"]["tp"] for r in R); cons_h = sum(r["consid"]["n_hyp"] for r in R)
        cons_r = sum(r["consid"]["n_ref"] for r in R)
        art_tp = sum(r["articles"]["tp"] for r in R); art_h = sum(r["articles"]["n_hyp"] for r in R)
        art_r = sum(r["articles"]["n_ref"] for r in R)
        oc = [r["ours_outcome_correct"] for r in R]
        hc = [r["human_outcome_correct"] for r in R]
        tn = sum(r["terms"]["need"] for r in R); th = sum(r["terms"]["hit"] for r in R)
        agg[lang] = {
            "words_mean": _mean([r["words"] for r in R]), "human_words_mean": _mean([r["human_words"] for r in R]),
            "length_ratio_median": round(statistics.median(r["length_ratio"] for r in R), 3),
            "rougeL": _mean([r["rougeL"] for r in R]), "chrF": _mean([r["chrF"] for r in R]),
            "consid_vs_human": {"precision": round(cons_tp / cons_h, 3) if cons_h else None,
                                "recall": round(cons_tp / cons_r, 3) if cons_r else None,
                                "ours_cited": cons_h, "human_cited": cons_r},
            "articles_vs_human": {"precision": round(art_tp / art_h, 3) if art_h else None,
                                  "recall": round(art_tp / art_r, 3) if art_r else None,
                                  "ours_cited": art_h, "human_cited": art_r},
            "grounding": {
                "ours_consid_cited": sum(r["ours_consid_cited"] for r in R),
                "ours_consid_not_in_source": sum(r["ours_consid_not_in_source"] for r in R),
                "human_consid_not_in_source": sum(r["human_consid_not_in_source"] for r in R),
                "ours_articles_cited": sum(r["ours_articles_cited"] for r in R),
                "ours_articles_not_in_source": sum(r["ours_articles_not_in_source"] for r in R),
                "human_articles_not_in_source": sum(r["human_articles_not_in_source"] for r in R),
                "ours_numbers_not_in_source": sum(r["ours_numbers_not_in_source"] for r in R),
                "human_numbers_not_in_source": sum(r["human_numbers_not_in_source"] for r in R),
                "ours_suva_misnamed": sum(r["suva_misnamed"] for r in R),
            },
            "outcome": {"ours_stated": sum(1 for x in oc if x is not None), "ours_correct": sum(1 for x in oc if x),
                        "human_stated": sum(1 for x in hc if x is not None), "human_correct": sum(1 for x in hc if x)},
            "term_recall": round(th / tn, 3) if tn else None,
            "wrong_language_residue": {"ours": sum(r["ours_residue"] for r in R), "human": sum(r["human_residue"] for r in R)},
            "repaired": sum(1 for r in R if r["repaired"]),
        }
    return agg


# ------------------------------------------------------------------ Apertus as blind judge
JUDGE_SYS = {
    "de": ("Du bist eine erfahrene Juristin im Rechtsdienst der Suva und prüfst interne Zusammenfassungen von "
           "Bundesgerichtsurteilen. Beurteile zwei Zusammenfassungen desselben Urteils anhand des Urteilstextes: "
           "(1) juristische Präzision: richtige Rechtsfrage, korrekte Wiedergabe der Begründung, korrekte Erwägungs- und "
           "Artikelangaben, korrektes Ergebnis, nichts Erfundenes; (2) Stil, Ton und Fachsprache einer internen "
           "Suva-Zusammenfassung. Die Länge allein ist kein Kriterium. Antworte nur mit JSON: "
           '{"praezision_A": 1-5, "praezision_B": 1-5, "stil_A": 1-5, "stil_B": 1-5, "besser": "A" | "B" | "gleich", '
           '"begruendung": "ein Satz"}'),
    "fr": ("Vous êtes une juriste expérimentée du service juridique de la Suva et examinez des résumés internes d'arrêts "
           "du Tribunal fédéral. Évaluez deux résumés du même arrêt au regard du texte de l'arrêt : (1) précision "
           "juridique : bonne question juridique, restitution correcte de la motivation, références exactes aux "
           "considérants et aux articles, issue correcte, rien d'inventé ; (2) style, ton et terminologie d'un résumé "
           "interne de la Suva. La longueur seule n'est pas un critère. Répondez uniquement en JSON : "
           '{"precision_A": 1-5, "precision_B": 1-5, "style_A": 1-5, "style_B": 1-5, "meilleur": "A" | "B" | "egal", '
           '"motif": "une phrase"}'),
}


def judge_pair(c, ex: dict, ours: str, lang: str) -> dict:
    src = S.load(c, ex["decision_id"])
    human = ex["text_" + lang]
    votes = []
    for order in ("HO", "OH"):
        a, b = (human, ours) if order == "HO" else (ours, human)
        lbl = ("Urteil", "Zusammenfassung A", "Zusammenfassung B") if lang == "de" else ("Arrêt", "Résumé A", "Résumé B")
        user = (f"{lbl[0]}:\n<<<\n{src.text_for_prompt(60_000)}\n>>>\n\n{lbl[1]}:\n<<<\n{a}\n>>>\n\n"
                f"{lbl[2]}:\n<<<\n{b}\n>>>")
        try:
            j = llm.chat_json([{"role": "system", "content": JUDGE_SYS[lang]}, {"role": "user", "content": user}],
                              max_tokens=300)
        except llm.LLMError as e:
            votes.append({"error": str(e)}); continue
        k = lambda de, fr: j.get(de if lang == "de" else fr)
        best = str(k("besser", "meilleur") or "").strip().upper()
        win = {"A": "human" if order == "HO" else "ours", "B": "ours" if order == "HO" else "human"}.get(best[:1], "tie")
        pa, pb = k("praezision_A", "precision_A"), k("praezision_B", "precision_B")
        sa, sb = k("stil_A", "style_A"), k("stil_B", "style_B")
        ours_p, hum_p = (pb, pa) if order == "HO" else (pa, pb)
        ours_s, hum_s = (sb, sa) if order == "HO" else (sa, sb)
        votes.append({"order": order, "winner": win, "ours_precision": ours_p, "human_precision": hum_p,
                      "ours_style": ours_s, "human_style": hum_s, "why": k("begruendung", "motif")})
    ws = [v.get("winner") for v in votes if "winner" in v]
    final = ws[0] if len(ws) == 2 and ws[0] == ws[1] else "tie"
    return {"votes": votes, "consistent_winner": final}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def judge_aggregate(J: list[dict]) -> dict:
    out = {}
    for lang in ("de", "fr"):
        js = [j[lang] for j in J if lang in j]
        w = [j["consistent_winner"] for j in js]
        votes = [v for j in js for v in j["votes"] if "winner" in v]
        out[lang] = {"n": len(js), "ours_wins": w.count("ours"), "human_wins": w.count("human"), "ties_or_inconsistent": w.count("tie"),
                     "position_bias_first_wins": sum(1 for v in votes if (v["order"] == "HO") == (v["winner"] == "human")
                                                     and v["winner"] != "tie") / max(1, len(votes)),
                     "ours_precision_mean": _mean([_num(v["ours_precision"]) for v in votes]),
                     "human_precision_mean": _mean([_num(v["human_precision"]) for v in votes]),
                     "ours_style_mean": _mean([_num(v["ours_style"]) for v in votes]),
                     "human_style_mean": _mean([_num(v["human_style"]) for v in votes])}
    return out


# ------------------------------------------------------------------ runner
def run(tag: str, which: str = "dev", mode: str = pipeline.DEFAULT_MODE, limit: int | None = None,
        judge: bool = False, base: bool = False) -> dict:
    c = store.connect()
    exs = _examples(c)
    dev, test = split([e["case_number"] for e in exs])
    sel = {"dev": dev, "test": test, "all": dev + test}[which]
    exs = [e for e in exs if e["case_number"] in sel][: limit or None]
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    u0 = dict(llm.usage)

    def gen(ex):
        cc = store.connect()
        t = time.time()
        try:
            g = baseline(cc, ex["decision_id"]) if base else pipeline.generate(
                cc, ex["decision_id"], mode=mode, exclude_case=ex["case_number"], use_feedback=False)
        except Exception as e:  # keep the traceback: pmap would only return the bare exception
            import traceback
            raise RuntimeError(f"{type(e).__name__}: {e}\n{traceback.format_exc()}") from e
        print(f"  {ex['case_number']}: {time.time() - t:.0f}s", flush=True)
        return g

    outs = llm.pmap(gen, exs, workers=config.LLM_CONCURRENCY if mode == "anchor" or base else 4)
    scored, gens = [], {}
    for ex, g in zip(exs, outs):
        if isinstance(g, Exception):
            print(f"FAILED {ex['case_number']}: {g}"); continue
        gens[ex["case_number"]] = {l: {"text": g[l]["text"], "meta": g[l].get("meta", {})} for l in ("de", "fr")}
        scored.append(score_case(c, ex, g))
    res = {"tag": tag, "set": which, "mode": "baseline-zero-shot" if base else mode, "model": config.LLM_NAME,
           "n_cases": len(scored), "seconds": round(time.time() - t0, 1),
           "llm_usage_delta": {k: llm.usage[k] - u0.get(k, 0) for k in llm.usage},
           "aggregate": aggregate(scored), "cases": scored, "outputs": gens}
    if judge:
        exm = {e["case_number"]: e for e in exs}
        keys = [(cn, l) for cn in gens for l in ("de", "fr")]
        jr = llm.pmap(lambda k: judge_pair(c, exm[k[0]], gens[k[0]][k[1]]["text"], k[1]), keys)
        J: dict = {}
        for (cn, l), j in zip(keys, jr):
            if not isinstance(j, Exception):
                J.setdefault(cn, {})[l] = j
        res["judge"] = {"per_case": J, "aggregate": judge_aggregate(list(J.values()))}
    (RUN_DIR / f"{tag}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"tag": tag, "aggregate": res["aggregate"], "judge": res.get("judge", {}).get("aggregate")},
                     ensure_ascii=False, indent=1))
    return res


def leakage_check(c) -> dict:
    """Longest word n-gram that each human summary shares with the mined data the prompts use (style rules,
    outcome templates, terminology). A long shared n-gram would mean a held-out summary leaks into its own
    generation; term-length overlaps (<= 6 words) are the terminology itself."""
    import re
    from . import style
    g = style.guide()
    data = " ".join(g["rules_de"] + g["rules_fr"] + [json.dumps(g["outcome_de"], ensure_ascii=False),
                                                     json.dumps(g["outcome_fr"], ensure_ascii=False)])
    data += " || " + " || ".join(" | ".join(t["de"] + t["fr"]) for t in style.terms())
    tok = lambda s: re.findall(r"\w+", s.lower())
    D = tok(data)
    grams = {n: {tuple(D[i:i + n]) for i in range(len(D) - n + 1)} for n in range(3, 21)}
    per = []
    for e in _examples(c):
        for lang in ("de", "fr"):
            T = tok(e["text_" + lang]); best, bg = 0, ""
            for n in range(3, 21):
                hit = [T[i:i + n] for i in range(len(T) - n + 1) if tuple(T[i:i + n]) in grams[n]]
                if not hit:
                    break
                best, bg = n, " ".join(hit[0])
            per.append({"case_number": e["case_number"], "lang": lang, "longest_shared_ngram": best, "ngram": bg})
    per.sort(key=lambda x: -x["longest_shared_ngram"])
    return {"max_words": per[0]["longest_shared_ngram"] if per else 0, "top": per[:8],
            "summaries_sharing_7plus_words": sum(1 for p in per if p["longest_shared_ngram"] >= 7)}


def rescore(tags: list[str]) -> None:
    """Recompute per-case scores and aggregates of saved runs with the current metric code (so that all
    compared runs are scored identically, e.g. after a verifier fix). LLM outputs are not regenerated."""
    c = store.connect()
    exm = {e["case_number"]: e for e in _examples(c)}
    for tag in tags:
        f = RUN_DIR / f"{tag}.json"
        r = json.loads(f.read_text(encoding="utf-8"))
        r["cases"] = [score_case(c, exm[cn], g) for cn, g in r["outputs"].items()]
        r["aggregate"] = aggregate(r["cases"])
        f.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"rescored {tag}: {r['n_cases']} cases")


# ------------------------------------------------------------------ report
POST_TEST_CHANGES = [
    "Changes made after the single test run, prompted by reading test outputs; NOT re-evaluated on the test set "
    "(that would tune on test). Checked on dev (final-plan-dev) and on the five Q2-2026 summaries only:",
    "remand addressee read from all substantive dispositive items ('renvoyée au recourant', remands in item 2/3); "
    "with several addressees the closing sentence omits the remand (affected test case: 8C_314, whose test output "
    "names the wrong addressee in its closing sentence)",
    "duplicate outcome sentence removed when the model states the outcome and also writes the house closing line "
    "(2 of 86 test texts)",
    "code-mixing detector (French words in German text and vice versa) reported as a problem -> span-edit repair "
    "(3 of 86 test texts, 0 of 110 human texts)",
    "consideration reference moved to the end of its sentence when it opens the sentence or follows the subject",
    "'1 er' -> '1er' in French",
]


def _timing(r: dict) -> dict:
    """Per-case wall time of the generation (analysis + slower language, both languages run in parallel)."""
    secs = []
    for cn, g in r.get("outputs", {}).items():
        m = {l: g[l].get("meta", {}) for l in ("de", "fr")}
        a = m["de"].get("analysis_seconds") or 0
        secs.append(a + max(m["de"].get("seconds") or 0, m["fr"].get("seconds") or 0))
    secs = [x for x in secs if x > 1]     # cached cases report ~0 s
    calls = [sum(g[l].get("meta", {}).get("llm_calls") or 0 for l in ("de", "fr")) - (1 if g["de"].get("meta", {}).get("analysis") else 0)
             for g in r.get("outputs", {}).values()]
    return {"uncached_cases": len(secs),
            "seconds_median": round(statistics.median(secs), 1) if secs else None,
            "seconds_max": round(max(secs), 1) if secs else None,
            "llm_calls_per_judgement_mean": round(statistics.mean(calls), 2) if calls else None,
            "note": "wall time under shared-gateway load with 8 concurrent requests; see llm_usage for tokens"}


def report(final_tag: str, compare: list[str], samples: list[str] | None = None, notes_md: str | None = None) -> None:
    runs = {t: json.loads((RUN_DIR / f"{t}.json").read_text(encoding="utf-8")) for t in [final_tag] + compare
            if (RUN_DIR / f"{t}.json").exists()}
    fin = runs[final_tag]
    c = store.connect()
    exs = {e["case_number"]: e for e in _examples(c)}
    dev, test = split(list(exs))
    out = {
        "description": "Leave-one-out evaluation of the DE/FR summaries against Suva's 55 human summaries "
                       "(judgements/Export_*.html). Generated by `suva summarize --eval` (src/suva/summarize/evaluate.py).",
        "protocol": {
            "leave_one_out": True, "dev_cases": dev, "test_cases": test,
            "notes": [
                "Prompts, few-shot selection and post-editing were iterated on the 12 dev cases only; the test runs "
                "were produced once with the settled pipeline.",
                "For each judgement its own human summary is excluded from the few-shots (exclude_case), terminology "
                "pairs attested only by that case are withheld, and UI feedback is disabled.",
                "The prose style rules (style_guide.json) were written after reading all 55 examples: general "
                "conventions, not case content. leakage_check below measures the longest word sequence any human "
                "summary shares with the mined data the prompts use.",
                "All runs are scored by the same code (`--rescore`).",
                "Reference-based metrics (ROUGE-L, chrF, overlap of cited considerations/articles with the human "
                "summary) reward matching one particular author's choices; the human summaries themselves differ a "
                "lot in style (FRT: abstract Leitsatz, rarely cites considerations; LC4/VIL: facts + principles with "
                "references). Grounding metrics (references that do not exist in the judgement, outcome vs. "
                "dispositive) are the precision measures that do not depend on style.",
                "Apertus-as-judge is the same model family as the generator, blind and in both orders; indicative only.",
            ],
            "metric_definitions": {
                "consid_vs_human": "cited consideration numbers, ours vs. the human summary (micro P/R)",
                "articles_vs_human": "cited statute articles (number + law), ours vs. human (micro P/R)",
                "grounding.*_not_in_source": "cited considerations / articles that do not occur in the judgement",
                "outcome": "outcome stated in the last paragraphs vs. the dispositive (only where a statement is found)",
                "term_recall": "of the attested Suva terms the human summary uses in this language, share also used by ours",
                "wrong_language_residue": "other-language tokens (e.g. 'consid.' or 'LAA' in German text)",
            },
            "leakage_check": leakage_check(c),
        },
        "runs": {t: {"set": r["set"], "mode": r["mode"], "model": r.get("model"), "n_cases": r["n_cases"],
                     "aggregate": r["aggregate"], "judge": r.get("judge", {}).get("aggregate"),
                     "timing": _timing(r), "llm_usage": r.get("llm_usage_delta")} for t, r in runs.items()},
        "final": final_tag,
        "post_test_changes": POST_TEST_CHANGES,
        "timing_single_call": (json.loads((RUN_DIR / "timing_single.json").read_text(encoding="utf-8"))
                               if (RUN_DIR / "timing_single.json").exists() else None),
        "final_per_case": fin["cases"],
    }
    Path(config.RESULTS_DIR).mkdir(parents=True, exist_ok=True)
    (config.RESULTS_DIR / "summary_eval.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    # side-by-side samples
    samples = samples or list(fin["outputs"])[:5]
    md = ["# DE/FR summaries: Suva's human version vs. ours\n",
          f"Leave-one-out: the pipeline (`{fin['mode']}`, `{fin.get('model')}`) never saw the human summary of the "
          f"judgement it summarises. Set `{fin['set']}`. Numbers in `results/summary_eval.json`.\n"]
    if notes_md:
        md.append(Path(notes_md).read_text(encoding="utf-8").strip() + "\n")
    for cn in samples:
        if cn not in fin["outputs"]:
            continue
        e = exs[cn]; g = fin["outputs"][cn]
        sc = next((s for s in fin["cases"] if s["case_number"] == cn), {})
        d = c.execute("SELECT title, decision_date FROM decisions WHERE id=?", (e["decision_id"],)).fetchone()
        md.append(f"\n## {cn} ({d['title']}; judgement in {sc.get('source_language')}; dispositive: "
                  f"{sc.get('dispositive_outcome')}; human author {e['author'].split(',')[0]})\n")
        an = g["de"].get("meta", {}).get("analysis") or {}
        if an:
            md.append(f"*Our case note:* principles at consid. {[p['ref'] for p in an.get('principles', [])]}, "
                      f"application at {[p['ref'] for p in an.get('application', [])]}; reference check {an.get('checks')}\n")
        for lang in ("de", "fr"):
            m = sc.get(lang, {})
            md.append(f"\n### {lang.upper()} ({m.get('words')} words ours vs {m.get('human_words')} human; "
                      f"ROUGE-L {m.get('rougeL', 0):.2f}, chrF {m.get('chrF', 0):.1f})\n")
            md.append("**Suva (human)**\n\n" + e["text_" + lang].strip() + "\n")
            md.append("**Ours**\n\n" + g[lang]["text"].strip() + "\n")
            meta = g[lang].get("meta", {})
            ver = meta.get("verification", {})
            if ver:
                cons = ver.get("considerations", {})
                md.append(f"*Verification:* considerations cited {cons.get('cited')} (not in judgement: "
                          f"{cons.get('not_found')}); articles {ver.get('articles', {}).get('cited')}; outcome stated "
                          f"`{ver.get('outcome', {}).get('stated')}` vs dispositive `{ver.get('outcome', {}).get('dispositive')}`; "
                          f"few-shots {[f['case_number'] for f in meta.get('fewshot', [])]}\n")
    (config.RESULTS_DIR / "summary_eval_samples.md").write_text("\n".join(md), encoding="utf-8")
    print("wrote results/summary_eval.json and results/summary_eval_samples.md")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="suva summarize --eval")
    ap.add_argument("--set", default="dev", choices=("dev", "test", "all"))
    ap.add_argument("--tag", default=None)
    ap.add_argument("--mode", default=pipeline.DEFAULT_MODE, choices=("plan", "anchor", "parallel"))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--baseline", action="store_true", help="zero-shot generic summariser instead of the pipeline")
    ap.add_argument("--report", help="final run tag: write results/summary_eval.json + samples md")
    ap.add_argument("--compare", nargs="*", default=[])
    ap.add_argument("--samples", nargs="*")
    ap.add_argument("--notes-md", help="markdown with reading notes to put at the top of the samples file")
    ap.add_argument("--rescore", nargs="*", help="re-score saved runs with the current metrics")
    a = ap.parse_args(argv)
    if a.rescore:
        rescore(a.rescore); return 0
    if a.report:
        report(a.report, a.compare, a.samples, a.notes_md); return 0
    tag = a.tag or f"{'baseline' if a.baseline else a.mode}-{a.set}"
    run(tag, a.set, a.mode, a.limit, a.judge, a.baseline)
    return 0
