"""Style guide + DE<->FR terminology as data (style_guide.json, terminology.json) and the helpers the
writers / verifier use: relevant-term selection (leave-one-out aware), outcome sentence, fix-ups,
and `mine()` which re-derives the evidence (sources, law-abbreviation alignment, length stats) from
the 55 parallel human examples.

    python -m suva.summarize.style mine     # refresh sources/length stats from var/suva.db
"""
from __future__ import annotations

import collections
import functools
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Iterable

from . import source as S

HERE = Path(__file__).resolve().parent
GUIDE_PATH = HERE / "style_guide.json"
TERMS_PATH = HERE / "terminology.json"

# Abbreviations that are safe to swap mechanically when they appear in the wrong language.
SAFE_ABBR = [("UVG", "LAA"), ("UVV", "OLAA"), ("ATSG", "LPGA"), ("ATSV", "OPGA"), ("IVG", "LAI"), ("IVV", "RAI"),
             ("BGG", "LTF"), ("EMRK", "CEDH"), ("VVG", "LCA"), ("KVG", "LAMal"), ("KLV", "OPAS"),
             ("AHVG", "LAVS"), ("BVG", "LPP"), ("LSE", "ESS"), ("GAV", "CCT"), ("EFZ", "CFC")]


@functools.lru_cache(maxsize=1)
def guide() -> dict:
    return json.loads(GUIDE_PATH.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def terms() -> list[dict]:
    return json.loads(TERMS_PATH.read_text(encoding="utf-8"))["terms"]


def reload() -> None:
    guide.cache_clear(); terms.cache_clear()


def _has(text: str, variant: str) -> bool:
    if re.fullmatch(r"[A-Z][A-Za-z]{0,5}\.?", variant):          # abbreviation: case-sensitive, whole word
        return re.search(r"(?<![\w])" + re.escape(variant) + (r"(?![\w])" if not variant.endswith(".") else ""),
                         text) is not None
    return variant.lower() in text.lower()


def relevant_terms(source_text: str, src_lang: str, tgt_lang: str, exclude_case: str | None = None,
                   limit: int = 70, suva_party: bool = True) -> list[dict]:
    """Terminology entries worth showing a writer: those whose source-language form occurs in the
    judgement (or core court/procedure terms), restricted to entries attested by at least one example
    other than `exclude_case` (leave-one-out) unless the judgement itself contains the term."""
    out = []
    sl = src_lang if src_lang in ("de", "fr") else None
    for t in terms():
        if not suva_party and any("Suva" in v for v in t["de"] + t["fr"]):
            continue
        srcs = [s for s in t.get("sources", []) if s != exclude_case]
        if not srcs:   # attested only by the held-out case (or not at all): its pairing would leak
            continue
        in_src = sl is not None and any(_has(source_text, v) for v in t[sl])
        core = t["cat"] in ("court", "party", "procedure") and len(srcs) >= 3
        if not (in_src or core):
            continue
        out.append({**t, "support": len(srcs), "in_source": in_src})
    out.sort(key=lambda x: (not x["in_source"], -x["support"]))
    return out[:limit]


def term_table(entries: list[dict], src_lang: str, tgt_lang: str) -> str:
    """'consid. -> E.' lines for the prompt (source-language form -> preferred target form)."""
    sl = src_lang if src_lang in ("de", "fr") else ("fr" if tgt_lang == "de" else "de")
    lines = []
    for t in entries:
        a = " / ".join(t[sl][:3]); b = t[tgt_lang][0]
        alt = [x for x in t[tgt_lang][1:3]]
        lines.append(f"- {a} → {b}" + (f" (auch: {', '.join(alt)})" if alt and tgt_lang == 'de' else
                                       f" (aussi : {', '.join(alt)})" if alt else ""))
    return "\n".join(lines)


CORE_LAWS = ("UVG", "UVV", "ATSG", "ATSV", "BGG")


def law_table(src_lang: str, tgt_lang: str, cited: Iterable[str] = ()) -> str:
    """Statute abbreviations source -> target language for the laws the judgement cites (plus the core
    accident-insurance statutes). UVG/LAA, UVV/OLAA, ATSG/LPGA, ATSV/OPGA, BGG/LTF, EMRK/CEDH, VG/LRCF,
    KLV/OPAS and IVV/RAI are attested in the parallel examples (style_guide.json 'mined'); the others are
    the official SR abbreviations."""
    li = {"de": 0, "fr": 1, "it": 2}
    s, t = li.get(src_lang, 0), li[tgt_lang]
    keys = list(dict.fromkeys(list(CORE_LAWS) + [k for k in cited if k in S.LAWS]))
    pairs = [f"{S.LAWS[k][s]} → {S.LAWS[k][t]}" for k in keys if S.LAWS[k][s] != S.LAWS[k][t]]
    return ", ".join(pairs)


_AMT = r"(\d{1,3}(?:['’]\d{3})+|\d+)([.,]\d{2})?"


def normalise_amounts(t: str) -> str:
    """'78'000 fr.' / 'Fr. 78'000.-' / '78 000 francs' -> 'CHF 78'000.-' (all 55 examples write CHF)."""
    def fmt(num: str, dec: str | None) -> str:
        num = num.replace("’", "'")
        return f"CHF {num}{dec.replace(',', '.') if dec else '.-'}"
    # '41'766 fr. 40' (French judgements: francs and centimes) -> 'CHF 41'766.40'
    t = re.sub(_AMT + r"\s*fr\.\s*(\d{2})\b(?![.,']\d)", lambda m: f"CHF {m.group(1).replace('’', chr(39))}.{m.group(3)}", t)
    t = re.sub(r"\bFr\.\s*" + _AMT + r"(?:\.[-–]+|\.–)?", lambda m: fmt(m.group(1), m.group(2)), t)
    # 'fr.' doubles as the full stop when a new sentence follows
    t = re.sub(_AMT + r"\s*fr\.(?=\s+[A-ZÄÖÜÉÈÀ]|\s*$)", lambda m: fmt(m.group(1), m.group(2)) + ".", t)
    t = re.sub(_AMT + r"\s*(?:fr\.|francs|Franken)(?![\w])", lambda m: fmt(m.group(1), m.group(2)), t)
    t = re.sub(r"\bCHF(?=\d)", "CHF ", t)
    return t


_OPENERS = {
    "de": r"(Das Bundesgericht|Die Bundesrichter|Das BGer|Im vorliegenden Fall|Im konkreten Fall|In casu|Vorliegend|"
          r"Anmerkung:|Fünfer-Entscheid|Zur Publikation)",
    "fr": r"(Le Tribunal fédéral|Les juges fédéraux|Le TF|En l['’]espèce|Dans le cas particulier|Dans le cas d['’]espèce|"
          r"En l['’]occurrence|Remarque ?:|Décision à cinq|Prévu pour publication|Destiné à la publication)",
}
_OUTCOME_SENT = {"de": r"^(Die Beschwerde|Auf die Beschwerde|Das Verfahren|Schliesslich|Letztlich|Im Ergebnis)",
                 "fr": r"^(Le recours|La cause|En définitive|Partant, le recours|Finalement)"}
# sentence boundary: not after an ordinal / number ('13. Monatslohn', '1. Januar') or a common abbreviation
_NO_END = r"(?<!\d\.)(?<!\bDr\.)(?<!\bProf\.)(?<!\bArt\.)(?<!\bAbs\.)(?<!\blit\.)(?<!\bBst\.)(?<!\bNr\.)" \
          r"(?<!\bZiff\.)(?<!\bbzw\.)(?<!\bvgl\.)(?<!\bal\.)(?<!\blet\.)(?<!\bch\.)(?<!\bMe\.)(?<!\bM\.)(?<!\b[A-Z]\.)"
_SENT_SPLIT = re.compile(r"(?<=[.!?»])" + _NO_END + r"\s+(?=[(A-ZÄÖÜÉÈÀÂÎ«\"])")


def paragraphize(t: str, lang: str) -> tuple[str, bool]:
    """A single block of > 110 words is split into house paragraphs: facts | court's principles |
    application | outcome sentence (the examples always use 2-5 paragraphs)."""
    if "\n\n" in t.strip() or len(t.split()) <= 110:
        return t, False
    sents = _SENT_SPLIT.split(t.strip())
    paras: list[list[str]] = [[]]
    for i, s in enumerate(sents):
        last = i == len(sents) - 1
        new = (re.match(_OPENERS[lang], s) and len(paras[-1]) >= 2) or \
              (last and re.match(_OUTCOME_SENT[lang], s) and paras[-1])
        if new:
            paras.append([])
        paras[-1].append(s)
    paras = [p for p in paras if p]
    return ("\n\n".join(" ".join(p) for p in paras), len(paras) > 1)


def outcome_sentence(src: "S.Source", lang: str) -> str:
    g = guide()["outcome_de" if lang == "de" else "outcome_fr"]
    who = src.appellant
    if who == "insured":
        fem = bool(re.search(r"Beschwerdeführerin|recourante|ricorrente", _appellant_block(src)))
        who = "insured_f" if fem else "insured_m"
    gen = g["gen"].get(who, "")
    remand = ""
    if src.remand and src.outcome in ("admitted", "partially_admitted"):
        target = _remand_target(src, lang)
        remand = g["remand"].format(target=target) if target else ""
    tmpl = g.get(src.outcome or "", "")
    if not tmpl:
        return ""
    sent = re.sub(r"\s+", " ", tmpl.format(gen=gen, remand=remand)).replace(" .", ".").strip()
    if getattr(src, "partly_inadmissible", False) and src.outcome == "rejected":
        sent = sent[:-1] + (", soweit darauf einzutreten ist." if lang == "de" else " dans la mesure où il est recevable.")
    return sent


def _appellant_block(src) -> str:
    return S._party_block(src.header)[0]


def remand_targets(src) -> list[str]:
    """Roles the case is remanded to, one per remand sentence of the dispositive ('suva', 'iv', 'court', ...)."""
    t = re.sub(r"\s+", " ", getattr(src, "dispositive_main", "") or src.outcome_text or "")
    roles = []
    for sent in re.split(r"(?<=\.)\s+(?=[A-ZÀ-Ý])", t):
        if not re.search(r"zurückgewiesen|renvoy|rinviat", sent):
            continue
        k = re.search(r"\b(Sache|Angelegenheit|cause|causa)\b", sent)
        clause = sent[k.end():] if k else sent          # skip the annulled lower-court decision named before
        m2 = re.search(r"(?:\b(?:an|al|alla|au|aux)\b|\bà(?=\s)|\ball['’])\s*(die|den|das|la|le|l['’]|il|lo)?\s*(.{0,120})", clause)
        tail = m2.group(2) if m2 else clause
        if S.SUVA_RE.search(tail):
            role = "suva"
        elif S.IV_RE.search(tail) or re.search(r"\bIV-Stelle|office AI", tail):
            role = "iv"
        elif re.search(r"^(Beschwerdegegnerin|Beschwerdegegner|intimée?|opponente)", tail):
            role = src.respondent
        elif re.search(r"^(Beschwerdeführerin|Beschwerdeführer|recourante?|ricorrente)", tail):
            role = src.appellant
        elif re.search(r"Unfallversicher|assureur|Versicherung|Assurance|Accidents", tail):
            role = "insurer"
        else:
            role = "court"     # 'an die Vorinstanz', 'à la cour cantonale', 'la cause lui est renvoyée', ...
        roles.append({"insured": "court", "company": "court", "other": "court", "unknown": "court"}.get(role, role))
    return list(dict.fromkeys(roles))


_REMAND_LBL = {"de": {"suva": "die Suva", "iv": "die IV-Stelle", "court": "die Vorinstanz", "insurer": "den Unfallversicherer"},
               "fr": {"suva": "la Suva", "iv": "l'office AI", "court": "la juridiction cantonale",
                      "insurer": "l'assureur-accidents"}}


def _remand_target(src, lang: str) -> str | None:
    """Label of the single remand addressee, or None when there is none or several (then the closing
    sentence leaves the remand out rather than stating half of it)."""
    roles = remand_targets(src)
    return _REMAND_LBL[lang].get(roles[0]) if len(roles) == 1 else None


_REF = r"\((?:E\.|consid\.)\s*[\d.]+(?:\s*(?:und|et|bis|à|,)\s*[\d.]+)*\)"


def move_refs(t: str) -> str:
    """'(E. 3.2) Das Valideneinkommen ist …' and 'Das Bundesgericht (E. 4.4.2) erinnert …' -> the reference goes
    to the end of its sentence, where the examples put it."""
    def fix_sentence(s: str) -> str:
        m = re.match(r"(" + _REF + r")\s+(.+?)([.!?])$", s)
        if m and not re.search(_REF, m.group(2)):
            return f"{m.group(2)} {m.group(1)}{m.group(3)}"
        m = re.match(r"((?:Das Bundesgericht|Das BGer|Die Bundesrichter|Le Tribunal fédéral|Le TF|Les juges fédéraux))\s+("
                     + _REF + r")\s+(.+?)([.!?])$", s)
        if m and not re.search(_REF, m.group(3)):
            return f"{m.group(1)} {m.group(3)} {m.group(2)}{m.group(4)}"
        return s
    paras = []
    for p in t.split("\n\n"):
        sents = _SENT_SPLIT.split(p)
        paras.append(" ".join(fix_sentence(s) for s in sents))
    return "\n\n".join(paras)


# ------------------------------------------------------------------ statute abbreviations in the right language
_NEVER_SWAP = {"PC", "LL", "PA", "VG", "BV", "CC", "CO", "CP", "OR"}   # ambiguous short forms: only flagged, never swapped
_NO_STANDALONE = {"fr": {"OAI"}, "de": set()}   # French 'l'OAI' is also the cantonal office AI: swap only inside a citation


@functools.lru_cache(maxsize=4)
def wrong_law_forms(lang: str) -> dict[str, str]:
    """{abbreviation of another language: abbreviation in `lang`} for every statute in source.LAWS, e.g. for 'de'
    OAI→IVV, RAI→IVV, LAINF→UVG, LAA→UVG; forms that are also valid in `lang` (LPGA, LAI in French) are left out."""
    li = {"de": 0, "fr": 1, "it": 2}[lang]
    right = {v[li] for v in S.LAWS.values()}
    out: dict[str, str] = {}
    for v in S.LAWS.values():
        for i, a in enumerate(v):
            if i != li and a != v[li] and a not in right and a not in _NEVER_SWAP:
                out.setdefault(a, v[li])
    return out


def fix_law_abbreviations(text: str, lang: str, src_lang: str | None = None) -> tuple[str, list[str]]:
    """Statute abbreviations into the language of the text: 'Art. 26 und 26bis Abs. 3 OAI' -> '... IVV' (German),
    'art. 18 al. 1 LAINF' -> '... LAA' (French). Inside an article citation every wrong-language form is swapped;
    outside one, only unambiguous forms of three or more letters. Also used for the triage explanations."""
    if lang not in ("de", "fr") or not text:
        return text, []
    wrong = wrong_law_forms(lang)
    changes: list[str] = []
    out, last = [], 0
    for m in S.ART_RE.finditer(text):
        a = m.group(3)
        if a in wrong:
            out.append(text[last:m.start(3)] + wrong[a]); last = m.end(3)
            changes.append(f"{a} → {wrong[a]}")
    t = "".join(out) + text[last:]
    # (in an Italian judgement 'OAI' is always the ordinance - the office is 'UAI' - so it is swapped standing alone too)
    keep = set() if src_lang == "it" else _NO_STANDALONE[lang]
    alt = "|".join(re.escape(a) for a in sorted(wrong, key=len, reverse=True)
                   if len(a.rstrip(".")) >= 3 and a not in keep)
    if alt:
        def sub(m):
            changes.append(f"{m.group(1)} → {wrong[m.group(1)]}")
            return wrong[m.group(1)]
        t = re.sub(r"(?<![\w])(" + alt + r")(?![\w])", sub, t)      # also 'UVG-OAINF' -> 'UVG-UVV' 
    if lang == "fr" and changes:
        # French elision after a swap: "l'OAI" -> "le RAI" (règlement), "l'LAINF" -> "la LAA" (loi)
        def art(m):
            pre, ab = (m.group(1) or "").lower().strip(), m.group(2)
            masc = ab in ("RAI", "RAVS", "RPC")
            if pre == "de":
                return ("du " if masc else "de la ") + ab
            if pre == "à":
                return ("au " if masc else "à la ") + ab
            return ("le " if masc else "la ") + ab
        t = re.sub(r"\b(de |à )?l['’](RAI|RAVS|RPC|LAA|LPGA|LAI|LTF|LPP|LCA|LAMal|LAVS|LPC|LACI|LAM|LCR|CEDH)\b", art, t)
    return t, list(dict.fromkeys(changes))


def misplaced_law_forms(text: str, lang: str, src_lang: str = "") -> list[str]:
    """Wrong-language statute abbreviations still in `text` after fix_law_abbreviations (ambiguous short forms in a
    citation; 'OAI' standing alone in French text of an Italian judgement)."""
    wrong = wrong_law_forms(lang)
    found = [m.group(3) for m in S.ART_RE.finditer(re.sub(r"\s+", " ", text or "")) if m.group(3) in wrong
             or (m.group(3) in _NEVER_SWAP and m.group(3) not in {v[0 if lang == 'de' else 1] for v in S.LAWS.values()})]
    if src_lang == "it":
        found += [a for a in _NO_STANDALONE.get(lang, ()) if re.search(r"(?<![\w-])" + re.escape(a) + r"(?![\w-])", text or "")]
    return sorted(set(found))


def fixup(text: str, lang: str, src_lang: str | None = None) -> tuple[str, list[str]]:
    """Deterministic post-editing: wrong-language abbreviations, citation format, Swiss spelling.
    Returns the new text and a list of the changes applied (shown to the lawyer in meta)."""
    changes = []
    t = text
    for pat, rep in guide()["fixups"].get(lang, []):
        new = re.sub(pat, rep, t)
        if new != t:
            changes.append(f"{pat} → {rep}")
            t = new
    t, law_changes = fix_law_abbreviations(t, lang, src_lang)
    changes += law_changes
    for de, fr in SAFE_ABBR:
        wrong, right = (fr, de) if lang == "de" else (de, fr)
        new = re.sub(r"(?<![\w-])" + re.escape(wrong) + r"(?![\w-])", right, t)
        if new != t:
            changes.append(f"{wrong} → {right}")
            t = new
    # markdown / headings the model sometimes adds
    new = re.sub(r"(?m)^\s*#+\s*", "", t)
    new = re.sub(r"\*\*(.+?)\*\*", r"\1", new)
    new = re.sub(r"(?m)^\s*[-*•]\s+", "", new)
    if new != t:
        changes.append("markdown removed"); t = new
    # typography inherited from the judgement text: '( art. 90 LTF )', 'UVG , Art.'
    new = re.sub(r"\(\s+", "(", re.sub(r"\s+([,.)])", r"\1", t))
    if new != t:
        changes.append("spacing"); t = new
    # anonymised names -> initials, as the human summaries do ('erstellt durch Dr. C.', 'la Dresse D.')
    new = re.sub(r"\b((?:[A-Z]\.){1,3})_{3,}(\.(?!\.))?", r"\1", t)
    if new != t:
        changes.append("anonymised names → initials"); t = new
    new = normalise_amounts(t)
    if new != t:
        changes.append("amounts → CHF"); t = new
    new = move_refs(t)
    if new != t:
        changes.append("references moved to sentence end"); t = new
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    t, split = paragraphize(t, lang)
    if split:
        changes.append("split into paragraphs")
    return t, changes


def length_target(lang: str, neighbour_lengths: list[int], src=None) -> tuple[int, int, int]:
    """Target words: the median length of the human examples (DE ~180, FR ~225), nudged towards the chosen
    few-shots and up for long or five-judge judgements, clamped to the examples' inter-quartile range.
    (The first version used the few-shot median alone; outputs then ran ~60 % longer than the humans'.)"""
    L = guide().get("length", {}).get(lang) or {"p25": 100, "p50": 180, "p75": 240}
    base = L["p50"]
    if neighbour_lengths:
        base = 0.5 * base + 0.5 * statistics.median(neighbour_lengths)
    if src is not None and (len(src.considerations or "") > 25_000 or src.judges == 5):
        base *= 1.15
    tgt = int(max(L["p25"], min(base, L["p50"] * 1.15)))
    return tgt, int(tgt * 0.75), int(tgt * 1.25)


def closing_line(text: str, src, lang: str) -> tuple[str, str]:
    """House closing for five-judge / to-be-published judgements ('Fünfer-Entscheid, zur Publikation
    vorgesehen.' / 'Décision à cinq, prévue pour publication.'), replacing any variant the model wrote."""
    five, pub = src.judges == 5, bool(src.starred)
    if not (five or pub):
        return text, ""
    if lang == "de":
        line = ("Fünfer-Entscheid, zur Publikation vorgesehen." if five and pub else
                "Fünfer-Entscheid." if five else "Zur Publikation vorgesehen.")
        pat = r"(?im)^\s*(Fünfer-?Entscheid|Zur Publikation)[^\n]*$"
    else:
        line = ("Décision à cinq, prévue pour publication." if five and pub else
                "Décision à cinq." if five else "Prévu pour publication.")
        pat = r"(?im)^\s*(Décision à cinq|Prévue? pour publication|Destiné à la publication)[^\n]*$"
    t = re.sub(pat, "", text).strip()
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t + "\n\n" + line, line


# ------------------------------------------------------------------ mining (evidence from the examples)
def mine(c) -> dict:
    ex = [dict(r) for r in c.execute("SELECT case_number, text_de, text_fr FROM examples")]
    data = json.loads(TERMS_PATH.read_text(encoding="utf-8"))
    for t in data["terms"]:
        t["sources"] = sorted(e["case_number"] for e in ex
                              if any(_has(e["text_de"], v) for v in t["de"]) and any(_has(e["text_fr"], v) for v in t["fr"]))
    TERMS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    # statute abbreviation alignment: same article number cited in DE and FR text of one example
    law_pairs = collections.Counter()
    for e in ex:
        de_arts = [(m.group(1), m.group(3)) for m in S.ART_RE.finditer(re.sub(r"\s+", " ", e["text_de"]))]
        fr_arts = [(m.group(1), m.group(3)) for m in S.ART_RE.finditer(re.sub(r"\s+", " ", e["text_fr"]))]
        fr_map = collections.defaultdict(set)
        for n, a in fr_arts:
            fr_map[n].add(a)
        for n, a in de_arts:
            for b in fr_map.get(n, ()):
                law_pairs[(a, b)] += 1
    cite = collections.Counter()
    for e in ex:
        for k, pat in (("de:E.", r"\(E\.\s*\d"), ("de:Erw.", r"\(Erw\.\s*\d"), ("de:Erwägung", r"\(Erwägung"),
                       ("fr:consid.", r"consid\.\s*\d"), ("de:Suva", r"\bSuva\b"), ("de:SUVA", r"\bSUVA\b"),
                       ("fr:Suva", r"\bSuva\b"), ("fr:SUVA", r"\bSUVA\b"), ("fr:CNA", r"\bCNA\b"),
                       ("de:BGer", r"\bBGer\b"), ("de:Bundesgericht", r"Bundesgericht"),
                       ("fr:TF", r"\bTF\b"), ("fr:Tribunal fédéral", r"Tribunal fédéral")):
            lang = k.split(":")[0]
            if re.search(pat, e["text_" + lang]):
                cite[k] += 1
    g = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    lens = {l: sorted(len(e["text_" + l].split()) for e in ex) for l in ("de", "fr")}
    q = lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))]
    g["length"] = {l: {"p10": q(v, .1), "p25": q(v, .25), "p50": q(v, .5), "p75": q(v, .75), "p90": q(v, .9),
                       "min": v[0], "max": v[-1]} for l, v in lens.items()}
    g["mined"] = {"law_abbreviation_pairs": {f"{a} ↔ {b}": n for (a, b), n in law_pairs.most_common() if n >= 1},
                  "examples_using": dict(cite), "n_examples": len(ex)}
    GUIDE_PATH.write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
    reload()
    attested = sum(1 for t in data["terms"] if t["sources"])
    return {"terms": len(data["terms"]), "attested": attested, "length": g["length"], "mined": g["mined"]}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["mine"]:
        from .. import store
        print(json.dumps(mine(store.connect()), ensure_ascii=False, indent=1))
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
