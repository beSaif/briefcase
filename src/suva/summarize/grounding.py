"""Sentence-level grounding of a summary in the judgement: Apertus names, for every sentence, the verbatim passage
of the judgement that supports it; code checks that the passage really exists and that the figures of the sentence
occur in the judgement.

  * figures(): deterministic, no LLM. Percentages, amounts, full dates, month + year, years and durations
    ('vier Jahre', 'trois mois') of a sentence that occur nowhere in the judgement (any language form).
  * locate(): one Apertus call per summary. The model returns, per numbered sentence, a quote of at most ~30
    words in the judgement's language and its consideration number, or an empty quote if nothing supports the
    sentence. source.quote_score() then checks the quote against the judgement (verbatim up to punctuation).
  * check(): sentences without a verifiable quote or with figures absent from the judgement -> warnings.

Measured against the labelled errors of the development audit (docs/audit/review_notes.json); see pipeline.GROUNDING
for whether the Apertus part is on.
"""
from __future__ import annotations

import re

from .. import llm
from . import source as S
from . import style

MIN_QUOTE = 0.6
MAX_TOKENS = 1400

_NUMWORDS = {
    "ein": 1, "eine": 1, "einem": 1, "einen": 1, "einer": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6,
    "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "un": 1, "une": 1, "deux": 2, "trois": 3,
    "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "uno": 1,
    "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9, "dieci": 10,
}
_UNITS = {"jahr": "y", "jahre": "y", "jahren": "y", "an": "y", "ans": "y", "année": "y", "années": "y", "anno": "y",
          "anni": "y", "monat": "m", "monate": "m", "monaten": "m", "mois": "m", "mese": "m", "mesi": "m",
          "woche": "w", "wochen": "w", "semaine": "w", "semaines": "w", "settimana": "w", "settimane": "w",
          "tag": "d", "tage": "d", "tagen": "d", "jour": "d", "jours": "d", "giorno": "d", "giorni": "d"}
_NUM = r"(\d{1,3}|" + "|".join(sorted(_NUMWORDS, key=len, reverse=True)) + r")"
_DUR = re.compile(r"\b" + _NUM + r"(?:[ -]|\s+(?:und\s+(?:einem\s+)?halbe?n?\s+|et\s+demi[e]?\s+)?)(" +
                  "|".join(sorted(_UNITS, key=len, reverse=True)) + r")\b", re.I)
_MONTH_ALT = "|".join(sorted(S._MONTH_IX, key=len, reverse=True))
_MONTHYEAR = re.compile(r"\b(" + _MONTH_ALT + r")\s+(\d{4})\b", re.I)
_YEAR = re.compile(r"\b(19[5-9]\d|20[0-3]\d)\b")


def _durations(text: str) -> set[tuple[int, str]]:
    out = set()
    for m in _DUR.finditer(text or ""):
        n = m.group(1).lower()
        v = int(n) if n.isdigit() else _NUMWORDS.get(n)
        if v:
            out.add((v, _UNITS[m.group(2).lower()]))
    return out


def _month_years(text: str) -> set[tuple[str, int]]:
    out = {(y, S._MONTH_IX[m.lower()]) for m, y in _MONTHYEAR.findall(text or "") if m.lower() in S._MONTH_IX}
    out |= {(d[:4], int(d[5:7])) for d in S.dates(text or "")}
    out |= {(m.group(2), int(m.group(1))) for m in re.finditer(r"\b(\d{1,2})\.(\d{4})\b", text or "")
            if 1 <= int(m.group(1)) <= 12}
    return out


class _Facts:
    """Figures of the judgement, computed once per source."""
    def __init__(self, src: "S.Source"):
        b = src.body
        self.amounts, self.percents, self.dates = src._amounts, src._percents, src._dates
        self.month_years = _month_years(b)
        self.years = set(_YEAR.findall(b))
        self.durations = _durations(b)
        if src.decision_date:
            self.dates = self.dates | {src.decision_date[:10]}
            self.years.add(src.decision_date[:4])


def figures(sentence: str, facts: _Facts) -> list[str]:
    """Figures of `sentence` that occur nowhere in the judgement."""
    bad = []
    bad += [f"CHF {a}" for a in S.amounts(sentence) if a not in facts.amounts]
    bad += [f"{p} %" for p in S.percents(sentence) if p not in facts.percents and p not in {"50", "100"}
            and p not in facts.amounts]
    bad += [d for d in S.dates(sentence) if d not in facts.dates]
    full_my = {(d[:4], int(d[5:7])) for d in S.dates(sentence)}
    bad += [f"{m:02d}.{y}" for y, m in _month_years(sentence) - full_my if (y, m) not in facts.month_years]
    bad += [y for y in _YEAR.findall(re.sub(r"\d+[A-Z]_\d+/\d{4}|BGE \d+|ATF \d+|\b\d{1,2}\.\d{1,2}\.\d{4}", "", sentence))
            if y not in facts.years]
    # (durations are not checked: on the human summaries they are mostly computed intervals - 'nach rund fünf
    # Monaten' - that the judgement never states, 10 of 13 false flags)
    return list(dict.fromkeys(bad))


def sentences(text: str) -> list[str]:
    """Checkable sentences: not the closing outcome paragraph, not 'Fünfer-Entscheid.' lines."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    out = []
    for i, p in enumerate(paras):
        if re.match(r"(Fünfer|Zur Publikation|Décision à cinq|Prévu|Destiné)", p):
            continue
        for s in style._SENT_SPLIT.split(p):
            s = s.strip()
            if len(s.split()) < 5:
                continue
            if i == len(paras) - 1 and re.match(r"(Die Beschwerde|Auf die Beschwerde|Le recours|La cause|Das Verfahren)", s):
                continue
            out.append(s)
    return out


def prompt(lang: str, src: "S.Source", sents: list[str]) -> list[dict]:
    ln = {"de": "deutsch", "fr": "französisch", "it": "italienisch"}.get(src.language, src.language)
    num = "\n".join(f"[{i}] {s}" for i, s in enumerate(sents, 1))
    if lang == "de":
        sys_ = ("Du ordnest jedem nummerierten Satz einer Urteilszusammenfassung die Stelle im Urteil zu, die ihn belegt. "
                "Gib für jeden Satz ein wörtliches Zitat aus dem Urteil an (höchstens 30 Wörter, exakt abgeschrieben, in "
                f"der Sprache des Urteils: {ln}) und die Nummer der Erwägung bzw. den Buchstaben des Sachverhalts. "
                "Steht die Aussage so nicht im Urteil, gib ein leeres Zitat an. Nichts umformulieren, nichts übersetzen.\n"
                'Antworte nur mit JSON: {"belege": [{"nr": 1, "zitat": "...", "stelle": "4.2"}]}')
        user = "Urteil:\n<<<\n" + src.text_for_prompt(60_000) + "\n>>>\n\nSätze:\n" + num
    else:
        sys_ = ("Pour chaque phrase numérotée d'un résumé d'arrêt, indiquez le passage de l'arrêt qui l'établit : une "
                "citation littérale de l'arrêt (30 mots au plus, recopiée exactement, dans la langue de l'arrêt : "
                f"{ {'de': 'allemand', 'fr': 'français', 'it': 'italien'}.get(src.language, src.language)}) et le numéro "
                "du considérant ou la lettre des faits. Si l'affirmation ne figure pas ainsi dans l'arrêt, laissez la "
                "citation vide. Ne reformulez rien, ne traduisez rien.\n"
                'Répondez uniquement en JSON : {"belege": [{"nr": 1, "zitat": "...", "stelle": "4.2"}]}')
        user = "Arrêt :\n<<<\n" + src.text_for_prompt(60_000) + "\n>>>\n\nPhrases :\n" + num
    return [{"role": "system", "content": sys_}, {"role": "user", "content": user}]


def locate(text: str, src: "S.Source", lang: str, model: str | None = None,
           sents: list[str] | None = None) -> list[dict]:
    """[{"sentence", "quote", "where", "quote_score"}] for every checkable sentence (one Apertus call).
    `sents` = only these sentences (e.g. the ones a lawyer changed) instead of all of `text`."""
    sents = sentences(text) if sents is None else sents
    if not sents:
        return []
    obj = llm.chat_json(prompt(lang, src, sents), model=model, max_tokens=MAX_TOKENS)
    got = {}
    for e in (obj.get("belege") or obj.get("preuves") or []) if isinstance(obj, dict) else []:
        try:
            got[int(e.get("nr"))] = e
        except (TypeError, ValueError, AttributeError):
            continue
    out = []
    for i, s in enumerate(sents, 1):
        e = got.get(i) or {}
        q = str(e.get("zitat") or e.get("citation") or "").strip().strip("«»\"„“ ")
        out.append({"sentence": s, "quote": q, "where": str(e.get("stelle") or ""),
                    "quote_score": round(S.quote_score(q, src.body), 2) if q else 0.0})
    return out


def check(text: str, src: "S.Source", lang: str, use_llm: bool = True, model: str | None = None) -> dict:
    """{"sentences": [...], "flags": [{"sentence", "reasons": [...]}]}."""
    facts = _Facts(src)
    rows = locate(text, src, lang, model=model) if use_llm else [{"sentence": s} for s in sentences(text)]
    flags = []
    for r in rows:
        reasons = []
        if use_llm and r.get("quote_score", 0) < MIN_QUOTE:
            reasons.append("no_quote" if not r.get("quote") else "quote_not_in_judgement")
        bad = figures(r["sentence"], facts)
        if bad:
            r["figures_not_in_judgement"] = bad
            reasons.append("figures")
        if reasons:
            flags.append({"sentence": r["sentence"], "reasons": reasons, "quote": r.get("quote", ""),
                          "figures": bad})
    return {"sentences": rows, "flags": flags}


def warnings(rep: dict, lang: str) -> list[str]:
    de = lang == "de"
    out = []
    for f in rep.get("flags", []):
        why = []
        if "figures" in f["reasons"]:
            why.append(("Zahlen/Daten nicht im Urteil: " if de else "chiffres/dates absents de l'arrêt : ") + ", ".join(f["figures"]))
        if "no_quote" in f["reasons"] or "quote_not_in_judgement" in f["reasons"]:
            why.append("keine belegende Urteilsstelle gefunden" if de else "aucun passage de l'arrêt trouvé à l'appui")
        out.append(("Satz am Urteil prüfen (" if de else "Phrase à vérifier dans l'arrêt (") + "; ".join(why)
                   + "): «" + f["sentence"][:220] + "»")
    return out
