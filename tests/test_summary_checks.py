"""Deterministic language / grounding checks of the summariser (no LLM, no database)."""
from __future__ import annotations

from suva.summarize import pipeline, source as S, style, verify
from suva.relevance.explain import clean_llm_text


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


def test_shape_is_narrative_unless_the_court_settles_or_sharpens_a_rule():
    assert style.shape(None, {"novelty": "tranché pour la première fois"}) == "leitsatz"
    assert style.shape(None, {"novelty": "Präzisierung der Rechtsprechung", "form": "regel"}) == "leitsatz"
    assert style.shape(None, {"novelty": "Präzisierung der Rechtsprechung", "form": "einzelfall"}) == "fall"
    # the analysis calls almost every key point a rule: that alone does not switch to the headnote style
    assert style.shape(None, {"novelty": "Bestätigung der Rechtsprechung", "form": "regel"}) == "fall"
    assert style.shape(None, None) == "fall"


def test_length_follows_the_size_of_the_judgement_not_its_weight():
    class Src:
        def __init__(self, n, judges=3):
            self.considerations, self.judges = "x" * n, judges
    short, normal = style.length_target("de", [], Src(5_000)), style.length_target("de", [], Src(20_000))
    assert short[0] < 0.7 * normal[0]
    # five judges are not a reason to write more (human median 168 words vs 180)
    assert style.length_target("de", [], Src(20_000, judges=5)) == normal
    # a headnote-style summary is shorter than a narrative one for the same judgement
    assert style.length_target("de", [], Src(20_000), {"novelty": "erstmals entschieden"})[0] < normal[0]


def test_calendar_dates_are_flagged_unless_the_case_turns_on_them():
    t = "Der Versicherte verunfallte am 21. September 2020. Die Suva entschied am 1. Dezember 2022.\n\nSchluss."
    assert verify.calendar_dates(t) == ["21. September 2020", "1. Dezember 2022"]
    assert verify.calendar_dates("Le recours du 1er décembre 2022 est tardif.") == ["1er décembre 2022"]
    notes = {"question": "Lief die Frist am 1. Dezember 2022 ab?"}
    assert verify.calendar_dates(t, notes) == ["21. September 2020"]
    assert verify.calendar_dates("Im Juni 2018 ersuchte er um Revision.") == []


def test_drop_dates_keeps_month_and_year_where_the_time_point_matters():
    cases = [
        ("fr", "qui ont été rendus les 8 juillet 2022 et 27 août 2023, mais", "qui ont été rendus, mais"),
        ("de", "Stellungnahmen vom 8. Juli 2022 sowie 27. August 2023 verneinte die IV-Stelle am 18. März 2024 einen Anspruch.",
         "Stellungnahmen verneinte die IV-Stelle einen Anspruch."),
        ("fr", "à l'assureur intimé à compter du 1er janvier 2025, après", "à l'assureur intimé à compter de janvier 2025, après"),
        ("fr", "mis fin à ses prestations au 4 août 2015, décision", "mis fin à ses prestations en août 2015, décision"),
        ("de", "war spätestens am 4. August 2015 erreicht", "war spätestens im August 2015 erreicht"),
        ("fr", "qu'à partir du 1er avril 2023, ramenant", "qu'à partir d'avril 2023, ramenant"),
        ("fr", "pour la période du 1er août 2021 au 16 avril 2022.", "pour la période d'août 2021 à avril 2022."),
        ("de", "Am 21. März 2023 riss die Plastik erneut.", "Im März 2023 riss die Plastik erneut."),
        ("de", "Die Suva bestätigte dies mit Einspracheentscheid vom 1. Dezember 2022.", "Die Suva bestätigte dies mit Einspracheentscheid."),
    ]
    for lang, text, want in cases:
        got, done = style.drop_dates(text, lang, verify.calendar_dates(text))
        assert got == want and done


def test_trim_procedure_drops_confirm_only_sentences_but_keeps_changes():
    t = ("Der Versicherte stürzte und verletzte sich am Knie. Das kantonale Gericht bestätigte diesen Einspracheentscheid. "
         "Der Versicherte gelangte ans Bundesgericht.\n\nDas Bundesgericht erinnert daran …\n\nDie Beschwerde wird abgewiesen.")
    got, dropped = style.trim_procedure(t)
    assert got.startswith("Der Versicherte stürzte und verletzte sich am Knie.\n\n") and len(dropped) == 2
    keep = "Er stürzte. Das kantonale Gericht erhöhte die Integritätsentschädigung auf 40 %.\n\nText.\n\nSchluss."
    assert style.trim_procedure(keep) == (keep, [])
    rate = "Il a chuté. La juridiction cantonale a confirmé ce choix, retenant un taux d'invalidité de 64 %.\n\nTexte.\n\nFin."
    assert style.trim_procedure(rate) == (rate, [])


def test_outcome_announced_in_a_middle_paragraph_is_flagged():
    t = ("Er stürzte.\n\nDas Bundesgericht bestätigt den Einspracheentscheid und weist die Beschwerde ab (E. 8). Es hält fest …"
         "\n\nDie Beschwerde des Versicherten wird abgewiesen.")
    assert verify.early_outcome(t)
    # 'bestätigt, dass …' introduces a principle and is not an outcome
    assert not verify.early_outcome("Er stürzte.\n\nDas Bundesgericht bestätigt, dass X gilt.\n\nDie Beschwerde wird abgewiesen.")


def test_close_citations_adds_the_missing_full_stop():
    t, n = style.close_citations("La valeur probante est pleine (consid. 6.2.5) Le Tribunal fédéral rejette (consid. 7)\n\nFin.")
    assert t == "La valeur probante est pleine (consid. 6.2.5). Le Tribunal fédéral rejette (consid. 7).\n\nFin." and n == 2
    assert style.close_citations("Es gilt X (E. 4). Danach Y (E. 5, 6) gemäss Z.")[1] == 0


def test_drop_dates_keeps_preposition():
    from suva.summarize import style
    t, _ = style.drop_dates("Er habe vor dem 10. April 2017 eine Arthroskopie gewünscht. Keine Kausalität über den "
                            "1. September 2023 hinaus.", "de", ["10. April 2017", "1. September 2023"])
    assert t == "Er habe vor April 2017 eine Arthroskopie gewünscht. Keine Kausalität über September 2023 hinaus."
    t, _ = style.drop_dates("Il a consulté avant le 3 mars 2021 un médecin.", "fr", ["3 mars 2021"])
    assert t == "Il a consulté avant mars 2021 un médecin."


def test_early_outcome_does_not_split_at_a_date():
    from suva.summarize import verify
    txt = ("Die Suva stellte die Leistungen per 31. Januar 2023 ein, was das kantonale Gericht bestätigte.\n\n"
           "Das Bundesgericht erinnert daran, dass X gilt (E. 4).\n\nDie Beschwerde des Versicherten wird abgewiesen.")
    assert not any(s.startswith("Januar 2023") for s in verify.early_outcome(txt))
