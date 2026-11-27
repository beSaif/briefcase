"""Deterministic language / grounding checks of the summariser (no LLM, no database)."""
from __future__ import annotations

from suva.summarize import pipeline, source as S, style, verify
from suva.triage.explain import clean_llm_text


def test_italian_statute_abbreviations_follow_the_summary_language():
    de, ch = style.fix_law_abbreviations("Art. 26 und Art. 26bis Abs. 3 OAI; Art. 18 Abs. 1 LAINF; die UVG-OAINF", "de")
    assert de == "Art. 26 und Art. 26bis Abs. 3 IVV; Art. 18 Abs. 1 UVG; die UVG-UVV" and "OAI → IVV" in ch
    fr, _ = style.fix_law_abbreviations("les art. 26 et 26bis al. 3 OAI et l'art. 18 al. 1 LAINF", "fr")
    assert fr == "les art. 26 et 26bis al. 3 RAI et l'art. 18 al. 1 LAA"
    # French 'l'OAI' may be the cantonal office: not swapped, but flagged when the judgement is Italian
    t, _ = style.fix_law_abbreviations("régler ces questions dans l'OAI", "fr")
    assert "OAI" in t and style.misplaced_law_forms(t, "fr", "it") == ["OAI"]
    assert style.misplaced_law_forms(t, "fr", "fr") == []
    # forms valid in the target language are left alone
    assert style.fix_law_abbreviations("art. 16 LPGA, art. 28 LAI", "fr")[1] == []


def test_triage_explanation_cleanup():
    t = clean_llm_text("Art. 26 OAI ist nicht anwendbar; der von der Suva ermittelte Valideneinkommen bleibt.", "de")
    assert t == "Art. 26 IVV ist nicht anwendbar; das von der Suva ermittelte Valideneinkommen bleibt."
    assert clean_llm_text("die Höhe der beiden Vergleichseinkommen", "de") == "die Höhe der beiden Vergleichseinkommen"
    assert clean_llm_text("L'art. 26 OAI ne s'applique pas", "fr") == "L'art. 26 RAI ne s'applique pas"


def test_italian_gender_from_facts_not_from_epicene_role_nouns():
    app = "INSAI,\nricorrente,"
    resp = "A.________,\npatrocinato dall'avv. X,\nopponente."
    _, g = S._insurer_and_gender(app, resp, "Il 25 marzo 2022, A.________, nato nel 1985, ... l'assicurato", "")
    assert g == "m"


def test_procedural_history_takes_the_courts_lettering():
    facts = ("A.\nA.a. Accident.\nA.b. Par décision sur opposition, l'assureur a refusé la rente.\n"
             "B.\nPar arrêt du 1er mars 2025, le tribunal cantonal a rejeté le recours.\n"
             "C.\nL'assuré interjette un recours en matière de droit public.")
    ph = S.procedural_history(facts)
    assert "refusé la rente" in ph["insurer"] and "rejeté le recours" in ph["cantonal"] and ph["appeal"].startswith("C.")


def test_quote_location_picks_the_deepest_consideration():
    secs = {"5": "5. Intro. 5.1 Il est notoire que la rente ne peut être allouée que si le taux atteint 10 %. 5.2 Autre.",
            "5.1": "5.1 Il est notoire que la rente ne peut être allouée que si le taux atteint 10 %.",
            "5.2": "5.2 Autre chose sans rapport."}
    at, sc = S.locate_quote("la rente ne peut être allouée que si le taux atteint 10 %", secs)
    assert at == "5.1" and sc == 1.0
    assert S.locate_quote("une phrase que le tribunal n'a jamais écrite du tout", secs)[0] is None


def test_apply_edits_tolerates_a_small_slip_in_the_quoted_span():
    t = "A. Helsana a alors octroyé une rente complémentaire de CHF 0.- puis de CHF 271.- par mois dès 2022. Fin."
    out, applied = pipeline.apply_edits(t, [{"alt": "Helsana a octroyé une rente complémentaire de CHF 0.- puis de "
                                                    "CHF 271.- par mois dès 2022.", "neu": "Kurz."}])
    assert applied and out == "A. Kurz. Fin."


def test_outcome_qualified_when_partly_inadmissible():
    class Src:
        partly_inadmissible = True
    t, ok = verify.qualify_outcome("Text.\n\nDie Beschwerde des Versicherten wird abgewiesen.", Src(), "de")
    assert ok and t.endswith("wird abgewiesen, soweit darauf einzutreten ist.")
    t, ok = verify.qualify_outcome("Texte.\n\nLe recours de l'assuré est rejeté.", Src(), "fr")
    assert ok and t.endswith("est rejeté dans la mesure où il est recevable.")


def test_early_outcome_and_copied_passages():
    t = ("Die Suva verneinte den Anspruch, und das Bundesgericht wies die Beschwerde ab. Mehr.\n\n"
         "Das Bundesgericht erinnert daran ...\n\nDie Beschwerde wird abgewiesen.")
    assert verify.early_outcome(t)
    shot = "Die Versicherte erlitt nach einem Sturz mit Fersenbeinbruch eine Arthrose am rechten Fuss."
    got = verify.copied_passages("Er erlitt nach einem Sturz mit Fersenbeinbruch eine Arthrose am Knie.", [shot],
                                 "Kniegelenk, Tibiakopffraktur.")
    assert got and "Fersenbeinbruch" in got[0]
