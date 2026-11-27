"""Checks a generated summary against the judgement (deterministic, no LLM):
consideration refs, statute articles, outcome + appellant, amounts / percentages / dates, length,
anonymisation, wrong-language terms.  `problems` are fed to the repair pass; the full report goes
into summaries.meta for the lawyer."""
from __future__ import annotations

import re

from . import source as S
from . import style

OTHER_LANG_TOKENS = {
    "de": [r"\bconsid\.", r"\bLAA\b", r"\bLPGA\b", r"\bOLAA\b", r"\bLTF\b", r"\bal\.\s*\d", r"\bCNA\b", r"\brecours\b",
           r"\bassuré"],
    "fr": [r"\bE\.\s*\d", r"\bUVG\b", r"\bATSG\b", r"\bUVV\b", r"\bBGG\b", r"\bAbs\.", r"\bBeschwerde", r"\bVersichert"],
}


_FOREIGN_OK = {"de": {"Exposé", "Café", "Arrêt", "Communiqué", "Dépendance", "Citroën", "Sàrl"}, "fr": {"Zürich"}}


def foreign_words(text: str, lang: str) -> list[str]:
    """Words of the other language: accented French words in German text, umlaut words in French text.
    Names are anonymised in the judgements, so umlauts in French text are almost always German terms."""
    pat = r"\b[\wÀ-ÿœŒ'-]*[éèêëàâçœîôûù][\wÀ-ÿœŒ'-]*\b" if lang == "de" else r"\b[\wÀ-ÿ-]*[äöüßÄÖÜ][\wÀ-ÿ-]*\b"
    return [w for w in re.findall(pat, text or "") if w not in _FOREIGN_OK[lang] and len(w) > 2]


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def calendar_dates(text: str, notes: dict | None = None) -> list[str]:
    """Full calendar dates in the summary ('21. September 2020', '1er décembre 2022', '11.10.2022') that the
    analysis does not name in the legal question or the key point (where a deadline or a start date is what the case
    turns on). The facts, reasoning and application fields do not count: they retell the case with all its dates."""
    n = notes or {}
    keep = S.dates(" ".join(str(n.get(k) or "") for k in ("question", "key_point")))
    out = []
    for m in list(S.DATE_RE.finditer(text or "")) + list(S.NUMDATE_RE.finditer(text or "")):
        iso = S.dates(m.group(0))
        if iso and not iso & keep and m.group(0) not in out:
            out.append(m.group(0))
    return out


def stated_outcome(text: str) -> tuple[str | None, str]:
    """Outcome stated in the final paragraph(s) about the appeal to the Federal Court."""
    paras = _paragraphs(text)
    found: list[tuple[str, str]] = []
    for p in reversed(paras[-2:]):
        sents = re.split(r"(?<=[.;:])\s+", p)
        for s in reversed(sents):
            if not re.search(r"Beschwerde|recours|Sache|cause|eingetreten|irrecevable", s):
                continue
            # skip sentences about the cantonal court's own decision ("Das kantonale Gericht hiess die Beschwerde gut")
            if re.search(r"(kantonale Gericht|Vorinstanz|Kantonsgericht|tribunal cantonal|premiers juges|Cour de justice|"
                         r"juridiction cantonale|Cour cantonale)\s+(hiess|wies|hat|bestätigte|a admis|a rejeté|avait|admit|rejeta)\b",
                         s, re.I) or re.match(r"(Das kantonale|Die Vorinstanz|Das Kantonsgericht|Le tribunal cantonal|"
                                              r"La juridiction cantonale|Les premiers juges|La Cour cantonale)", s, re.I):
                continue
            o = S.classify_outcome(s)
            if o:
                found.append((o, s))
        if found:
            break
    if not found:
        return None, ""
    # a mixed result ('partiellement admis ... rejeté pour le surplus') is a partial admission
    for o, s in found:
        if o == "partially_admitted":
            return o, s
    return found[0]


_TOK = re.compile(r"[\wÀ-ÿœ'’]+")


def _grams(tokens: list[str], n: int) -> set[tuple]:
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def copied_passages(text: str, shot_texts: list[str], source_text: str, formulaic: set | None = None,
                    n: int = 7) -> list[str]:
    """Passages of >= n words that the summary shares verbatim with a few-shot example (another case) and that
    are neither house formulae (shared by several human examples) nor taken from the judgement itself. This is how
    'Fersenbeinbruch' or another case's statement of the law got into earlier outputs."""
    ms = list(_TOK.finditer(text or ""))
    toks = [m.group(0).lower() for m in ms]
    src_g = _grams([t.lower() for t in _TOK.findall(source_text or "")], n)
    shot_g = set()
    for st in shot_texts:
        shot_g |= _grams([t.lower() for t in _TOK.findall(st or "")], n)
    hit = [False] * len(toks)
    for i in range(len(toks) - n + 1):
        g = tuple(toks[i:i + n])
        if g in shot_g and g not in src_g and g not in (formulaic or set()):
            for j in range(i, i + n):
                hit[j] = True
    out, i = [], 0
    while i < len(toks):
        if hit[i]:
            j = i
            while j + 1 < len(toks) and hit[j + 1]:
                j += 1
            out.append(text[ms[i].start():ms[j].end()])
            i = j + 1
        else:
            i += 1
    return out


_COURT_OUTCOME = re.compile(r"(Bundesgericht|BGer|Tribunal fédéral|\bTF\b)[^.;]{0,120}\b(gutgeheissen|guthiess|abgewiesen|"
                            r"(?:wies|weist)\b[^.;]{0,60}\bab\b|(?:hiess|heisst)\b[^.;]{0,60}\bgut\b|"
                            r"(?:hob|hebt)\b[^.;]{0,80}\bauf\b|(?:wies|weist)\b[^.;]{0,80}\bzurück\b|aufgehoben|zurückgewiesen|"
                            r"admis|rejeté|a admis|a rejeté|rejette|admet|annule|a annulé|renvoie|a renvoyé|erfolglos|sans succès|"
                            r"bestätigte|bestätigt|schützte|schützt|aufhob|confirme|a confirmé)"
                            r"|(gutgeheissen|abgewiesen|admis|rejeté)[^.;]{0,40}(vom Bundesgericht|par le Tribunal fédéral)")


def early_outcome(text: str) -> list[str]:
    """Sentences of the first paragraph that already state the outcome before the Federal Court (the house style
    states it once, in the closing sentence)."""
    paras = _paragraphs(text)
    if len(paras) < 2:
        return []
    out = []
    for x in re.split(r"(?<=[.!?])\s+", paras[0]):
        m = _COURT_OUTCOME.search(x)
        # '... recouru au Tribunal fédéral contre l'arrêt cantonal qui avait admis ...' is about the cantonal court
        # ... and an earlier judgement of the Federal Court (a first remand) is a fact, not this outcome
        earlier = re.search(r"\d{1,2}(?:\.|er)?\s+\w+\s+\d{4}|\d+[A-Z]_\d+/\d{4}|früher|frühere[mn]?|erste[mn]? Urteil|"
                            r"précédent|premier arrêt|arrêt du|Urteil vom|par arrêt|mit Urteil|in einem ersten", x)
        if m and not earlier and not re.search(r"\b(?:avait|hatte|qui a|qui avait|welche[rs]?|das die|der die|die die)\b",
                                               m.group(0)):
            out.append(x)
    # later paragraphs (not the closing one): only an explicit ruling on the appeal ('Das Bundesgericht … weist die
    # Beschwerde ab (E. 8).', 'le Tribunal fédéral rejette le recours'), since 'bestätigt, dass …' / 'confirme que …'
    # there introduces a principle (5 of the 110 human texts)
    for p in paras[1:-1]:
        for x in re.split(r"(?<=[.!?])\s+", p):
            if _APPEAL_RULING.search(x):
                out.append(x)
    return out


_APPEAL_RULING = re.compile(r"(Bundesgericht|BGer|Tribunal fédéral|\bTF\b)[^.;]{0,80}\b(?:(?:weist|wies)\s+die\s+Beschwerde\b[^.;]{0,40}\bab\b|"
                            r"(?:heisst|hiess)\s+die\s+Beschwerde\b[^.;]{0,40}\bgut\b|(?:rejette|admet)\s+(?:partiellement\s+)?le\s+recours)")


_GENDER_SLIP = re.compile(r"\b(?:[Dd]ie|[Ee]ine|[Dd]er|[Dd]en)\s+(?:\w+e\s+)?(?:Einsprache)?[Ee]ntscheid\b(?<!der Entscheid)"
                          r"(?<!den Entscheid)(?<!der Einspracheentscheid)(?<!den Einspracheentscheid)"
                          r"|\b(?:[Dd]ie|[Ee]ine)\s+(?:\w+e\s+)?(?:Einspracheentscheid|Valideneinkommen|Invalideneinkommen|"
                          r"Taggeld|Gutachten)\b")


_DOUBLED = re.compile(r"(?:^|(?<=[.!?]\s)|(?<=[^,;:\s]\s))\b([Dd]er|[Dd]ie|[Dd]as|[Dd]en|[Dd]em|[Dd]es|[Ll]e|[Ll]a|[Ll]es)\s+"
                      r"(?:\1|der|die|das|den|dem|des)\s+[A-ZÄÖÜ]\w+|\b\w+(?:ungs|ungen)es\b", re.M)


_LOWER_START = re.compile(r"\b(\w{2,})\.\s+([a-zàâçéèêëîïôûùäöü]\w+)")      # 'est admis. annulé cet arrêt'
_ABBR_OK = {"consid", "cons", "lit", "let", "Abs", "al", "ch", "Ziff", "bzw", "vgl", "resp", "etc", "ex", "Art", "art",
            "Bst", "Nr", "insb", "ff", "Dr", "Prof", "chap", "cf", "op", "cit", "Mio", "Mrd", "spéc", "sv", "ss", "St", "nos"}


_REMAND_WORDS = {"de": {"suva": r"\bSuva\b", "iv": r"IV-Stelle", "court": r"Vorinstanz|kantonale[ns]? Gericht|Kantonsgericht|Versicherungsgericht",
                        "insurer": r"Unfallversicher|Versicherer|Militärversicherung"},
                 "fr": {"suva": r"\bSuva\b", "iv": r"office AI", "court": r"juridiction cantonale|tribunal cantonal|instance (?:précédente|inférieure)|cour cantonale|premiers juges",
                        "insurer": r"assureur|assurance militaire"}}


def check(text: str, src: "S.Source", lang: str, n_words: tuple[int, int, int] | None = None,
          notes: dict | None = None, shots: list[str] | None = None, formulaic: set | None = None) -> dict:
    rep: dict = {"problems": [], "warnings": [], "notices": []}
    P, W, N = rep["problems"], rep["warnings"], rep["notices"]
    de = lang == "de"

    # consideration references
    refs = S.cited_considerations(text)
    if src.consid_ids:
        ok = [r for r in refs if r in src.consid_ids]
        bad = [r for r in refs if r not in src.consid_ids]
        rep["considerations"] = {"cited": refs, "confirmed": ok, "not_found": bad}
        if notes:
            from .analysis import refs as note_refs
            nr = note_refs(notes)
            rep["considerations"]["from_analysis"] = [r for r in ok if r in nr]
            rep["considerations"]["not_in_analysis"] = [r for r in ok if r not in nr]
        if bad:
            P.append(("Diese Erwägungsnummern gibt es im Urteil nicht: " if de else
                      "Ces numéros de considérants n'existent pas dans l'arrêt : ") + ", ".join(bad) +
                     (" — korrekte Nummer angeben oder Angabe streichen." if de else " — indiquer le bon numéro ou supprimer la référence."))
    else:
        rep["considerations"] = {"cited": refs, "confirmed": [], "not_found": [], "note": "no consideration numbering parsed"}

    # statute articles
    arts = S.cited_articles(text)
    a_ok = [a for a in arts if S.article_in_source(a, src.body)]
    a_bad = [a for a in arts if a not in a_ok]
    li = 0 if de else 1
    fmt = lambda a: f"Art. {a[0]} {S.LAWS.get(a[1], (a[1], a[1]))[li]}" if de else f"art. {a[0]} {S.LAWS.get(a[1], (a[1], a[1]))[li]}"
    rep["articles"] = {"cited": [fmt(a) for a in arts], "confirmed": [fmt(a) for a in a_ok],
                       "not_found": [fmt(a) for a in a_bad]}
    if a_bad:
        P.append(("Diese Gesetzesartikel kommen im Urteil nicht vor: " if de else
                  "Ces articles ne figurent pas dans l'arrêt : ") + ", ".join(fmt(a) for a in a_bad) +
                 (" — nur im Urteil genannte Bestimmungen zitieren." if de else " — ne citer que les dispositions mentionnées dans l'arrêt."))

    # outcome
    o, sent = stated_outcome(text)
    rep["outcome"] = {"dispositive": src.outcome, "stated": o, "sentence": sent, "remand": src.remand}
    if src.outcome and o and o != src.outcome:
        compatible = {("partially_admitted", "admitted")}  # 'admis partiellement' sometimes phrased with remand
        if (src.outcome, o) not in compatible:
            P.append((f"Das Ergebnis stimmt nicht mit dem Dispositiv überein (Dispositiv: «{src.outcome_text[:200]}»)."
                      if de else f"L'issue ne correspond pas au dispositif (dispositif : « {src.outcome_text[:200]} »)."))
        else:
            W.append("outcome phrased as admitted, dispositive says partially admitted")
    elif src.outcome and not o:
        W.append("no explicit outcome sentence")
    # to whom the case is remanded
    if sent and src.remand and o in ("admitted", "partially_admitted"):
        roles = {"suva": r"an die Suva|à la Suva|à la CNA", "iv": r"an die IV-Stelle|à l['’]office AI",
                 "court": r"an die Vorinstanz|an das kantonale Gericht|an das Kantonsgericht|à la juridiction cantonale|"
                          r"au tribunal cantonal|à l['’]instance (?:précédente|inférieure)|à la Cour cantonale",
                 "insurer": r"an den Unfallversicherer|à l['’]assureur"}
        targets = style.remand_targets(src)
        want = targets[0] if len(targets) == 1 else None
        said = [k for k, pat in roles.items() if re.search(pat, sent)]
        rep["outcome"]["remand_to"] = {"dispositive": targets, "stated": said}
        if want and said and want not in said:
            P.append((f"Falscher Adressat der Rückweisung im Schlusssatz; laut Dispositiv: «{style._remand_target(src, 'de')}»."
                      if de else f"Mauvais destinataire du renvoi dans la phrase finale ; selon le dispositif : "
                                 f"« {style._remand_target(src, 'fr')} »."))
    # who appealed
    if sent:
        says_suva = bool(re.search(r"Beschwerde der Suva|recours de la Suva", sent))
        says_insured = bool(re.search(r"Beschwerde (des|der) Versicherten|recours de l['’]assurée?\b", sent))
        if (says_suva and src.appellant != "suva") or (says_insured and src.appellant not in ("insured", "unknown")):
            P.append("Falsche Partei als Beschwerdeführerin im Schlusssatz (siehe Eckdaten)." if de else
                     "Mauvaise partie désignée comme recourante dans la phrase finale (voir données clés).")

    # numbers and dates
    am_bad = sorted(a for a in S.amounts(text) if a not in src._amounts)
    pc_bad = sorted(p for p in S.percents(text) if p not in src._percents and p not in {"50", "100"} | src._amounts)
    dt_bad = sorted(d for d in S.dates(text) if d not in src._dates)
    if src.decision_date:
        dt_bad = [d for d in dt_bad if d != src.decision_date[:10]]
    rep["numbers"] = {"amounts_not_found": am_bad, "percents_not_found": pc_bad, "dates_not_found": dt_bad}
    # house style: calendar dates. 7 of the 55 human summaries give one at all; a date belongs in the text only when
    # the legal question turns on it (a deadline, the start of a pension), i.e. when the analysis itself names it
    extra = calendar_dates(text, notes)
    rep["calendar_dates"] = extra
    if extra:
        P.append(("Kalenderdaten streichen: " if de else "Supprimer les dates : ") + ", ".join(f"«{d}»" for d in extra) +
                 (" — die Suva-Zusammenfassungen nennen keine Daten von Unfall, Verfügung, Einspracheentscheid oder "
                  "Urteil. Das Datum samt «am …» / «vom …» entfernen oder, wenn es für die Rechtsfrage zählt, durch das "
                  "Jahr ersetzen." if de else
                  " — les résumés de la Suva n'indiquent pas les dates de l'accident, de la décision, de la décision sur "
                  "opposition ou de l'arrêt. Retirer la date avec « le … » / « du … » ou, si elle compte pour la question "
                  "juridique, la remplacer par l'année."))
    # numbers / dates not found verbatim are shown to the lawyer but do not trigger a repair: they are often
    # legitimately derived (half of a pension, the end of a three-month period)
    for lbl_de, lbl_fr, bad in (("Beträge", "Montants", am_bad), ("Prozentsätze", "Pourcentages", pc_bad),
                                ("Daten", "Dates", dt_bad)):
        if bad:
            W.append((f"{lbl_de} nicht wörtlich im Urteil: " if de else f"{lbl_fr} absents tels quels de l'arrêt : ")
                     + ", ".join(bad) + (" — bitte prüfen." if de else " — à vérifier."))

    # Suva named although it is not a party
    if not src.suva_party and re.search(r"\bSuva|\bSUVA|suvaärztlich", text) and not re.search(r"\bSuva|\bCNA\b|SUVA", src.body):
        P.append("Die Suva ist nicht Partei dieses Verfahrens — «Suva»/«Suvaarzt» ersetzen durch «der Unfallversicherer» / "
                 "«der beratende Arzt des Unfallversicherers»." if de else
                 "La Suva n'est pas partie à cette procédure — remplacer « Suva » / « médecin de la Suva » par "
                 "« l'assureur-accidents » / « le médecin-conseil de l'assureur ».")

    # anonymisation
    if re.search(r"[A-Z]\._{2,}|_{4,}", text):
        P.append("Anonymisierte Platzhalter (A.________) gehören nicht in die Zusammenfassung." if de else
                 "Les désignations anonymisées (A.________) n'ont pas leur place dans le résumé.")

    # statute abbreviations of another language left after the fix-up (ambiguous forms, 'OAI' alone)
    bad_laws = style.misplaced_law_forms(text, lang, src.language)
    rep["law_abbreviations_wrong_language"] = bad_laws
    if bad_laws:
        P.append(("Gesetzesabkürzungen in einer anderen Sprache: " if de else "Abréviations de lois dans une autre langue : ")
                 + ", ".join(bad_laws) + (" — durch die deutsche Abkürzung ersetzen (z. B. OAI/RAI → IVV, LAINF/LAA → UVG; "
                                          "«OAI» als Amt → IV-Stelle)." if de else
                                          " — remplacer par l'abréviation française (p. ex. OAI → RAI pour le règlement, "
                                          "LAINF → LAA ; l'office : « l'office AI »)."))
    # wrong or non-Swiss terms of art
    avoid = [(w, r) for w, r in style.guide().get("avoid_terms", {}).get(lang, [])
             if re.search(r"(?<![\w-])" + re.escape(w), text)]
    rep["avoid_terms"] = [w for w, _ in avoid]
    if avoid:
        P.append(("Falscher Fachbegriff: " if de else "Terme inexact : ")
                 + "; ".join(f"«{w}» → «{r}»" for w, r in avoid)
                 + (" (Artikel und Endungen grammatisch anpassen)." if de else " (accorder articles et terminaisons)."))
    # military insurance (MVG/LAM) described in accident-insurance terms
    if src.branch == "mv":
        uv_terms = re.findall(r"Suvaarzt|suvaärztlich|Unfallversicherer[s]?|\bUVG\b|\bUVV\b" if de else
                              r"médecin de la Suva|assureur-accidents|\bLAA\b|\bOLAA\b", text)
        if uv_terms:
            P.append(("Militärversicherung, nicht Unfallversicherung: «" + "», «".join(dict.fromkeys(uv_terms))
                      + "» ersetzen durch «die Militärversicherung», «der Versicherungsmediziner der Militärversicherung», "
                        "MVG." if de else
                      "Assurance militaire, non assurance-accidents : remplacer « " + " », « ".join(dict.fromkeys(uv_terms))
                      + " » par « l'assurance militaire », « le médecin d'assurance de l'assurance militaire », LAM."))
    # broken text, typically left by a span edit ('Die die Militärversicherung', 'des der Versicherungsmediziner')
    broken = [m.group(0) for m in _DOUBLED.finditer(text)]
    broken += [m.group(0) for m in _LOWER_START.finditer(text) if m.group(1) not in _ABBR_OK]
    rep["broken_text"] = broken
    if broken:
        P.append(("Fehlerhafter Text (doppelter Artikel): " if de else "Texte défectueux (article redoublé) : ")
                 + "; ".join(f"«{x}»" for x in broken))
    # article / noun gender slips on the terms of art (a repaired 'die Einspracheverfügung' -> 'die Einspracheentscheid')
    if de:
        slips = [m.group(0) for m in _GENDER_SLIP.finditer(text)]
        rep["gender_slips"] = slips
        if slips:
            P.append("Falscher Artikel: " + "; ".join(f"«{x}»" for x in slips) + " — Einspracheentscheid und Entscheid sind "
                     "maskulin (der/den/dem/des), Valideneinkommen, Invalideneinkommen, Taggeld, Gutachten und Urteil neutrum "
                     "(das/dem/des).")
    # words carried over from the other-language judgement (no accent needed)
    from . import lexicon
    same, similar = lexicon.residue(text, lang, src.body, src.language)
    rep["carried_over_words"] = {"verbatim": same, "similar": similar}
    if same:
        P.append(("Wörter aus dem Urteilstext in der Sprache des Urteils stehen geblieben: " if de else
                  "Mots repris tels quels de l'arrêt dans sa langue : ") + ", ".join(same)
                 + (" — durch den deutschen Begriff ersetzen." if de else " — remplacer par le terme français."))
    if similar and src.language == "it":   # an Italian word is never right in a German or French summary
        P.append(("Italienische Wörter aus dem Urteil übernommen: " if de else "Mots italiens repris de l'arrêt : ")
                 + ", ".join(similar) + (" — durch den deutschen Begriff ersetzen." if de else
                                         " — remplacer par le terme français."))
    elif similar:
        N.append(("Mögliche Lehnwörter aus dem Urteil (bitte prüfen): " if de else
                  "Calques possibles de l'arrêt (à vérifier) : ") + ", ".join(similar))
    # outcome already told in the facts paragraph
    early = early_outcome(text)
    rep["early_outcome"] = early
    if early:
        P.append(("Das Ergebnis vor Bundesgericht steht schon im Sachverhalt; dort streichen (es steht im Schlusssatz): «"
                  if de else "L'issue devant le Tribunal fédéral figure déjà dans les faits ; l'y supprimer (elle figure "
                             "dans la phrase finale) : « ") + early[0] + ("»" if de else " »"))
    # several remand addressees in the dispositive: each must appear
    targets = style.remand_targets(src) if src.remand and src.outcome in ("admitted", "partially_admitted") else []
    if len(targets) > 1:
        extra = {"insurer": "|".join(x for x in (r"Beschwerdegegnerin|intimée?", re.escape(src.insurer_name)
                                                  if src.insurer_name and src.insurer_name != "Suva" else "") if x)}
        missing = [t for t in targets if not re.search(_REMAND_WORDS[lang].get(t, "$^")
                                                       + ("|" + extra[t] if extra.get(t) else ""), text)]
        rep.setdefault("outcome", {})
        if missing:
            P.append((f"Das Dispositiv weist die Sache an mehrere Stellen zurück ({', '.join(style._REMAND_LBL['de'][t] for t in targets)}); "
                      f"im Text fehlt: {', '.join(style._REMAND_LBL['de'][t] for t in missing)} (Dispositiv: «{src.dispositive_main[:300]}»)."
                      if de else
                      f"Le dispositif renvoie la cause à plusieurs autorités ({', '.join(style._REMAND_LBL['fr'][t] for t in targets)}) ; "
                      f"manque dans le texte : {', '.join(style._REMAND_LBL['fr'][t] for t in missing)} "
                      f"(dispositif : « {src.dispositive_main[:300]} »)."))
    # passages copied from a few-shot example (another case)
    if shots:
        cp = copied_passages(text, shots, src.body, formulaic)
        rep["copied_from_examples"] = cp
        for x in cp:
            N.append(("Wörtlich wie in einer Beispielzusammenfassung zu einem anderen Fall (prüfen, ob vom Urteil gedeckt): «"
                      if de else "Identique à un résumé d'exemple d'une autre affaire (vérifier que l'arrêt le couvre) : « ")
                     + x[:160] + ("»" if de else " »"))

    # wrong-language residue
    resid = [p for p in OTHER_LANG_TOKENS[lang] if re.search(p, text)]
    rep["language_residue"] = resid
    if resid:
        W.append("other-language terms: " + ", ".join(resid))
    # code-mixing: French words in German text (é/è/ç/œ...) or German words in French text (ä/ö/ü/ß)
    mixed = sorted(set(foreign_words(text, lang)))
    rep["foreign_words"] = mixed
    if mixed:
        P.append(("Französische Ausdrücke im deutschen Text, durch den deutschen Fachbegriff ersetzen: " if de else
                  "Termes allemands dans le texte français, à remplacer par le terme juridique français : ")
                 + ", ".join(mixed))

    # length
    n = len(text.split())
    rep["words"] = n
    if n_words:
        tgt, lo, hi = n_words
        rep["length_target"] = {"target": tgt, "min": lo, "max": hi}
        if n < lo * 0.6 or n > hi * 1.3:
            W.append(f"length {n} words outside target {lo}-{hi}")
        if n > hi:
            P.append((f"Der Text ist mit {n} Wörtern zu lang (höchstens {hi}): um etwa {n - tgt} Wörter kürzen, indem du "
                      "Nebensätze, Wiederholungen und Einzelheiten des Sachverhalts streichst; Kernaussage, Fundstellen und "
                      "Schlusssatz bleiben." if de else
                      f"Le texte est trop long ({n} mots, au maximum {hi}) : le raccourcir d'environ {n - tgt} mots en "
                      "supprimant incises, répétitions et détails des faits ; le point clé, les références et la phrase "
                      "finale restent."))
    # no reference at all although the checked note has them
    if notes and src.consid_ids and not rep["considerations"].get("cited"):
        from .analysis import refs as note_refs
        nr = sorted(note_refs(notes), key=lambda x: [int(p) for p in x.split(".")])
        if nr:
            P.append(("Keine Fundstelle zitiert: die Grundsätze und tragenden Argumente mit der Erwägung aus der Analyse "
                      f"belegen, z. B. (E. {nr[0]}); verfügbar: {', '.join(nr)}." if de else
                      "Aucune référence citée : indiquer pour les principes et les arguments décisifs le considérant de la "
                      f"fiche, p. ex. (consid. {nr[0]}) ; disponibles : {', '.join(nr)}."))
    # the same point in time given twice in one sentence for two different things ('ab September 2016 eine halbe und
    # ab September 2016 eine ganze Rente'): usually a misread date
    for sent in re.split(r"(?<=[.!?])\s+", text):
        ds = re.findall(r"\b(?:ab|seit|bis|vom|dès|depuis|jusqu['’]au|du|au)\s+(?:dem\s+|le\s+)?((?:\d{1,2}\.?\s*(?:er\s+)?)?"
                        r"[A-Za-zéûäöü]+\s+\d{4})", sent)
        dup = sorted({d for d in ds if ds.count(d) > 1 and re.search(r"\d{4}", d)})
        if dup:
            N.append(("Derselbe Zeitpunkt zweimal in einem Satz (bitte am Urteil prüfen): " if de else
                      "Même date deux fois dans une phrase (à vérifier dans l'arrêt) : ") + ", ".join(dup))
    # per sentence: figures (amounts, %, dates, month + year, years) that occur nowhere in the judgement
    # (grounding.figures; 0 false flags on the 891 sentences of the 110 human summaries)
    from . import grounding
    facts = grounding._Facts(src)
    fig = [(x, grounding.figures(x, facts)) for x in grounding.sentences(text)]
    fig = [(x, b) for x, b in fig if b]
    rep["figures_not_in_judgement"] = [{"sentence": x, "figures": b} for x, b in fig]
    for x, b in fig:
        N.append(("Zahlen/Daten nicht im Urteil (" if de else "Chiffres/dates absents de l'arrêt (") + ", ".join(b)
                 + "): «" + x[:200] + ("»" if de else " »"))
    # cited considerations that only set out the cantonal court's or a party's view
    if src.consid_ids and rep["considerations"].get("confirmed"):
        secs = S.consideration_sections(src.considerations, src.consid_ids)
        lower = [r for r in rep["considerations"]["confirmed"]
                 if not any(x.startswith(r + ".") for x in src.consid_ids) and S.lower_voice(secs.get(r, ""))]
        rep["considerations"]["lower_voice"] = lower
        if lower:
            N.append(("Zitierte Erwägung gibt die Auffassung der Vorinstanz oder einer Partei wieder, nicht die des "
                      "Bundesgerichts — prüfen, ob der Satz sie dem Bundesgericht zuschreibt: E. " if de else
                      "Considérant cité qui expose la position de la juridiction cantonale ou d'une partie, non celle du "
                      "Tribunal fédéral — vérifier que la phrase ne l'attribue pas au Tribunal fédéral : consid. ")
                     + ", ".join(lower))
    # references the case note does not back (the note's references are checked against the judgement)
    if notes and rep["considerations"].get("not_in_analysis"):
        from .analysis import refs as note_refs, _related
        nr = note_refs(notes)
        loose = [r for r in rep["considerations"]["not_in_analysis"] if not any(_related(r, x) for x in nr)]
        if loose:
            N.append(("Fundstellen nicht durch die geprüfte Analyse gedeckt (bitte prüfen): " if de else
                      "Références non couvertes par la fiche vérifiée (à vérifier) : ") + ", ".join(loose))
    return rep


def qualify_outcome(text: str, src: "S.Source", lang: str) -> tuple[str, bool]:
    """'Die Beschwerde … wird abgewiesen.' -> '…, soweit darauf einzutreten ist.' when the dispositive says so."""
    if not src.partly_inadmissible:
        return text, False
    if re.search(r"soweit darauf einzutreten|soweit (?:auf sie )?eingetreten|dans la mesure où (?:il|elle) est recevable", text):
        return text, False
    paras = _paragraphs(text)
    for k in range(len(paras) - 1, max(-1, len(paras) - 3), -1):
        p = paras[k]
        new = re.sub(r"\b(wird|werden) abgewiesen(?=[.;])", r"\1 abgewiesen, soweit darauf einzutreten ist", p, count=1) \
            if lang == "de" else re.sub(r"\b(est|sont) rejetés?(?=[.;])", lambda m: m.group(0) + " dans la mesure où il est recevable",
                                        p, count=1)
        if new != p:
            paras[k] = new
            return "\n\n".join(paras), True
    return text, False


def ensure_outcome(text: str, src: "S.Source", lang: str) -> tuple[str, bool]:
    """Append the house outcome sentence if the summary does not state the outcome."""
    o, _ = stated_outcome(text)
    if o or not src.outcome:
        return text, False
    sent = style.outcome_sentence(src, lang)
    if not sent:
        return text, False
    return text.rstrip() + "\n\n" + sent, True


_OUT_LBL = {"de": {"rejected": "abgewiesen", "admitted": "gutgeheissen", "partially_admitted": "teilweise gutgeheissen",
                   "inadmissible": "Nichteintreten", "moot": "abgeschrieben", None: "?"},
            "fr": {"rejected": "rejeté", "admitted": "admis", "partially_admitted": "partiellement admis",
                   "inadmissible": "irrecevable", "moot": "rayé du rôle", None: "?"}}


def checklist(rep: dict, lang: str, notes: dict | None = None) -> list[dict]:
    """Human-readable verification results for the UI: [{"level": "ok"|"warn"|"problem", "text": ...}]."""
    de = lang == "de"
    out = []
    cons = rep.get("considerations") or {}
    if cons.get("confirmed"):
        out.append({"level": "ok", "text": ("Erwägungen im Urteil vorhanden: " if de else "Considérants présents dans l'arrêt : ")
                    + ", ".join(cons["confirmed"])})
    if cons.get("not_found"):
        out.append({"level": "problem", "text": ("Erwägungen nicht im Urteil: " if de else "Considérants absents de l'arrêt : ")
                    + ", ".join(cons["not_found"])})
    if not cons.get("cited"):
        out.append({"level": "warn", "text": "Keine Erwägung zitiert." if de else "Aucun considérant cité."})
    if notes and (notes.get("checks") or {}).get("reanchored"):
        moved = ", ".join(f"{x['from']}→{x['to']}" for x in notes["checks"]["reanchored"])
        out.append({"level": "warn", "text": ("Fundstelle der Analyse korrigiert (Textabgleich): " if de else
                                              "Référence de la fiche corrigée (comparaison du texte) : ") + moved})
    arts = rep.get("articles") or {}
    if arts.get("confirmed"):
        out.append({"level": "ok", "text": ("Artikel im Urteil zitiert: " if de else "Articles cités dans l'arrêt : ")
                    + ", ".join(arts["confirmed"])})
    if arts.get("not_found"):
        out.append({"level": "problem", "text": ("Artikel nicht im Urteil: " if de else "Articles absents de l'arrêt : ")
                    + ", ".join(arts["not_found"])})
    o = rep.get("outcome") or {}
    L = _OUT_LBL[lang]
    if o.get("stated") and o.get("dispositive"):
        ok = o["stated"] == o["dispositive"]
        out.append({"level": "ok" if ok else "problem",
                    "text": (f"Ergebnis «{L[o['stated']]}» " + ("entspricht dem Dispositiv" if ok else f"≠ Dispositiv «{L[o['dispositive']]}»"))
                    if de else (f"Issue « {L[o['stated']]} » " + ("conforme au dispositif" if ok else f"≠ dispositif « {L[o['dispositive']]} »"))})
    for p in rep.get("problems", []):
        if not any(p[:25] in x["text"] for x in out):
            out.append({"level": "problem", "text": p})
    for w in rep.get("warnings", []):
        if w.startswith(("Beträge", "Prozentsätze", "Daten", "Montants", "Pourcentages", "Dates")):
            out.append({"level": "warn", "text": w})
    for w in rep.get("notices", []):
        out.append({"level": "warn", "text": w})
    rv = rep.get("review") or {}
    for e in rv.get("applied", []):
        out.append({"level": "warn", "text": (("Selbstprüfung (Apertus) hat korrigiert: «" if de else
                                               "Autocontrôle (Apertus) a corrigé : « ") + e["zitat"][:140]
                                              + ("» → «" if de else " » → « ") + e["korrektur"][:140]
                                              + ("» — Beleg: «" if de else " » — source : « ") + e["beleg"][:140]
                                              + ("»" if de else " »"))})
    for e in rv.get("unconfirmed", []):
        out.append({"level": "warn", "text": (("Selbstprüfung (Apertus) meldet, nicht automatisch belegt — bitte prüfen: «"
                                               if de else "Autocontrôle (Apertus) signale, non confirmé — à vérifier : « ")
                                              + e.get("zitat", "")[:160] + ("» (" if de else " » (") + e.get("korrektur", "")[:160] + ")")})
    return out



def dedupe_outcome(text: str) -> tuple[str, bool]:
    """'… En conséquence, le recours est partiellement admis … .\n\nLe recours de l'office AI est partiellement
    admis …' -> keep only the closing outcome paragraph (it is checked against the dispositive)."""
    paras = _paragraphs(text)
    if len(paras) < 2:
        return text, False
    last = paras[-1]
    if len(re.split(r"(?<=[.;])\s+", last)) > 2:
        return text, False
    o_last, _ = stated_outcome(last)
    if not o_last:
        return text, False
    sents = re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜÉÈÀ«])", paras[-2])
    tail = sents[-1]
    if re.search(r"Beschwerde|recours", tail) and S.classify_outcome(tail) == o_last and \
            not re.match(r"(Das kantonale|Die Vorinstanz|Le tribunal cantonal|La juridiction cantonale|Les premiers juges)", tail):
        rest = " ".join(sents[:-1]).strip()
        paras = paras[:-2] + ([rest] if rest else []) + [last]
        return "\n\n".join(paras), True
    return text, False
