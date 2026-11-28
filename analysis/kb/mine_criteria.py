"""Step 2 of the knowledge approach: mine yes/no operators that explain Suva's picks, from 2025 Q4 ONLY.

1. Contrast sets from the Q4 cards, per area:
   UV/MV: every Q4 non-pick with its 2 most similar Q4 picks (shared decisive provisions);
   IV   : every Q4 pick with its 3 most similar Q4 non-picks.
   Picks carry Suva's own summary (what Suva found important).
2. Apertus 70B proposes general yes/no questions that separate picked from not-picked rulings (one call per area).
3. A consolidation call merges them with the seed hypotheses from theory.md into 20–30 final operators,
   each with an English id/description and DE + FR question text.
Q1 is never shown here, so the operators can be tested on Q1 honestly (score.py).
Output: analysis/output/kb/operators_v1.json (+ candidates_v1.json with the raw proposals)
Run: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas python analysis/kb/mine_criteria.py
"""
import asyncio
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "llm_probe"), os.path.join(HERE, "..", "nn")]

import run_probe as R  # noqa: E402
import nn_common as N  # noqa: E402
import passages as P  # noqa: E402

MODEL = "apertus-v1-5-70b"
KB_OUT = os.path.join(N.OUT, "kb")
SUMMARY_CHARS = 900

SEEDS = [  # from analysis/output/theory.md (Phase A), phrased as operators
    "Wendet das Gericht nur gefestigte Rechtsprechung auf den medizinischen Sachverhalt einer einzelnen Person an?",
    "Prüft das Gericht den Sachverhalt nur auf Willkür bzw. offensichtliche Unrichtigkeit?",
    "Beruht der entscheidende Punkt auf einem Grundsatz, der über das ATSG oder gleichlaufende Regeln auch in der Unfallversicherung gilt?",
    "Enthält das Urteil eine Lehre für die Praxis (z. B. eine Fristen- oder Verfahrensfalle), die über den Fall hinaus gilt?",
    "Formuliert das Gericht einen allgemeinen Rechtssatz in eigenen Worten?",
]

MINE_SYSTEM = """Du bist Jurist oder Juristin im Rechtsdienst der Suva und analysierst, nach welchen Kriterien eure Urteilssammlung tatsächlich zusammengestellt wird. Du erhältst Karteikarten von Bundesgerichtsurteilen desselben Sachgebiets ({area}), jeweils markiert als AUFGENOMMEN (in die Suva-Sammlung aufgenommen, mit der Zusammenfassung der Suva) oder NICHT AUFGENOMMEN.

Aufgabe: Finde heraus, was die aufgenommenen von den nicht aufgenommenen Urteilen unterscheidet, und formuliere daraus 8 bis 12 Ja/Nein-Fragen.

Anforderungen an jede Frage:
- Sie ist allein aus dem Urteilstext beantwortbar (nicht aus der Suva-Zusammenfassung, die es für neue Urteile noch nicht gibt).
- Sie ist allgemein und nicht auf ein einzelnes Urteil oder Thema zugeschnitten (also nicht «Geht es um Homeoffice?»), sondern beschreibt eine Eigenschaft der Rechtsfrage, der Begründung, der Prüfung oder der Wirkung des Urteils.
- Sie fragt nicht nach dem Sachgebiet (UV oder IV ist bereits bekannt).
- Ein Ja spricht entweder klar für oder klar gegen eine Aufnahme; gib die Richtung an.

Antworte ausschliesslich mit einem JSON-Objekt, ohne Text davor oder danach, ohne doppelte Anführungszeichen in den Textwerten:
{{"observations": "zwei bis vier Sätze: was unterscheidet die Gruppen?", "questions": [{{"de": "Frage auf Deutsch", "direction": "for | against", "why": "kurze Begründung mit Bezug auf die Karten"}}]}}"""

CONSOLIDATE_SYSTEM = """Du bist Jurist oder Juristin im Rechtsdienst der Suva. Du erhältst Kandidatenfragen, mit denen geprüft werden soll, ob ein neues Bundesgerichtsurteil in die Suva-Urteilssammlung gehört. Sie stammen aus einer Analyse von Unfallversicherungs-Urteilen (UV), von Invalidenversicherungs-Urteilen (IV) und aus früheren Hypothesen.

Erstelle daraus die endgültige Liste mit 20 bis 30 Ja/Nein-Fragen:
- Fasse gleichbedeutende Fragen zusammen; behalte unterschiedliche Gesichtspunkte getrennt.
- Jede Frage ist allein aus dem Urteilstext beantwortbar, allgemein formuliert und eindeutig mit Ja oder Nein zu beantworten.
- Gib zu jeder Frage an: eine kurze englische ID in snake_case mit Präfix (z. B. «q01_general_rule»), eine englische Beschreibung in einem Satz, die Frage auf Deutsch, eine sinngleiche französische Übersetzung mit den französischen Fachbegriffen der Schweizer Sozialversicherung (LAA, LPGA, LAI, abattement, impotence …), die Richtung (for | against) und den Geltungsbereich (all | uv | iv).

Antworte ausschliesslich mit einem JSON-Objekt, ohne Text davor oder danach, ohne doppelte Anführungszeichen in den Textwerten:
{"operators": [{"id": "q01_...", "en": "...", "de": "...", "fr": "...", "direction": "for | against", "scope": "all | uv | iv"}]}"""


def ascii_id(s):
    import re
    import unicodedata
    s = s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    return re.sub(r"[^a-z0-9_]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def load_cards():
    rows = [json.loads(l) for l in open(os.path.join(KB_OUT, "cards_train.jsonl"), encoding="utf-8")]
    return [r for r in rows if r.get("parse_ok")]


def provisions(card):
    return P.articles(" ".join(card.get("decisive_provisions") or []))


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def render(r, summaries):
    c = r["card"]
    tag = "AUFGENOMMEN" if r["y"] else "NICHT AUFGENOMMEN"
    lines = [f"### {r['case_number']}: {tag}",
             f"Rechtsfrage: {c.get('legal_question')}",
             f"Bestimmungen: {', '.join(c.get('decisive_provisions') or [])} · BGE: {', '.join(c.get('leading_cases') or [])}",
             f"Begriffe: {', '.join(c.get('legal_concepts') or [])}",
             f"Vorgehen des Gerichts: {c.get('court_action')} · Kognition: {c.get('standard_of_review')} · revidiertes Recht: {c.get('revised_law')}",
             f"Rechtssatz: {c.get('rule_stated')}",
             f"Ergebnis: {c.get('outcome')} · obsiegt: {c.get('winner')} · Versicherer: {c.get('insurer')}",
             f"Zitat: {c.get('evidence_quote')}"]
    s = summaries.get(r["case_number"])
    if r["y"] and s:
        lines.append(f"Zusammenfassung der Suva: {s[:SUMMARY_CHARS]}")
    return "\n".join(lines)


def contrast_sets(cards):
    q4 = [r for r in cards if r["quarter"] == "2025 Q4"]
    for r in q4:
        r["_prov"] = provisions(r["card"])
    sets = {}
    for area, anchor_is_pick, k in (("UV/MV", False, 2), ("IV", True, 3)):
        pool = [r for r in q4 if r["area"] == area]
        anchors = [r for r in pool if bool(r["y"]) == anchor_is_pick]
        others = [r for r in pool if bool(r["y"]) != anchor_is_pick]
        chosen = {}
        for a in anchors:
            chosen[a["case_number"]] = a
            for o in sorted(others, key=lambda o: -jaccard(a["_prov"], o["_prov"]))[:k]:
                chosen[o["case_number"]] = o
        sets[area] = list(chosen.values())
    return sets


async def ask(system, user, name, max_tokens=3000):
    resp = await R.client.chat.completions.create(
        model=MODEL, messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.0, max_tokens=max_tokens, name=name)
    return R.parse_last_json(resp.choices[0].message.content or "")


async def main():
    cards = load_cards()
    summaries = {}
    for s in N.summary_anchors():  # prefer the German summary; fall back to French
        if s["lang"] == "de" or s["case_number"] not in summaries:
            summaries[s["case_number"]] = s["text"]
    sets = contrast_sets(cards)
    for area, rows in sets.items():
        print(f"{area}: {len(rows)} Q4 cards in contrast sets ({sum(bool(r['y']) for r in rows)} picks)")
    mined = await asyncio.gather(*[
        ask(MINE_SYSTEM.format(area=area), "\n\n".join(render(r, summaries) for r in rows), f"kb-mine-{area}")
        for area, rows in sets.items()])
    candidates = {"seeds": SEEDS}
    for (area, _), m in zip(sets.items(), mined):
        candidates[area] = m
        print(f"\n== {area}: {(m or {}).get('observations')}")
        for q in (m or {}).get("questions", []):
            print(f"  [{q.get('direction')}] {q.get('de')}")
    json.dump(candidates, open(os.path.join(KB_OUT, "candidates_v1.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lines = ["Hypothesen aus früheren Analysen:"] + [f"- {s}" for s in SEEDS]
    for area in sets:
        lines += [f"\nKandidaten aus den {area}-Urteilen:"] + [
            f"- [{q.get('direction')}] {q.get('de')} ({q.get('why')})" for q in (candidates[area] or {}).get("questions", [])]
    final = await ask(CONSOLIDATE_SYSTEM, "\n".join(lines), "kb-consolidate", max_tokens=6000)
    ops = (final or {}).get("operators", [])
    ops = [o for o in ops if o.get("id") and o.get("de") and o.get("fr")]
    for o in ops:  # ASCII ids: the answer parser in run_operators.py matches [a-z0-9_]
        o["id"] = ascii_id(o["id"])
    json.dump(ops, open(os.path.join(KB_OUT, "operators_v1.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n{len(ops)} operators:")
    for o in ops:
        print(f"  {o['id']:32s} [{o.get('direction')}/{o.get('scope')}] {o['en']}")
    R.lf.flush()


if __name__ == "__main__":
    asyncio.run(main())
