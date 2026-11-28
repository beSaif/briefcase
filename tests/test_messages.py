"""Check messages and job steps carry keys, so the UI can show them in English, German or French."""
from suva.messages import Step, annotate, keyed
from suva.summarize.pipeline import _passage_problem


def test_passage_problem_in_both_languages_has_one_key():
    for lang in ("de", "fr"):
        k = keyed(_passage_problem("Die Beschwerde wird gutgeheissen.", lang))
        assert k == {"key": "no_passage", "args": {"q": "Die Beschwerde wird gutgeheissen."}}


def test_common_check_messages():
    assert keyed("Der Text ist mit 270 Wörtern zu lang (höchstens 220): um etwa 70 Wörter kürzen, indem du …") == \
        {"key": "too_long", "args": {"n": "270", "max": "220", "cut": "70"}}
    assert keyed("Le texte est trop long (354 mots, au maximum 260) : le raccourcir d'environ 120 mots en …")["args"] == \
        {"n": "354", "max": "260", "cut": "120"}
    assert keyed("Ces articles ne figurent pas dans l'arrêt : art. 6 LAA — ne citer que …") == \
        {"key": "articles_missing", "args": {"items": "art. 6 LAA"}}
    assert keyed("L'issue devant le Tribunal fédéral figure déjà dans les faits ; l'y supprimer (elle figure dans la "
                 "phrase finale) : « Le recours est admis. »") == {"key": "early_outcome", "args": {"q": "Le recours est admis."}}
    assert keyed("something new") is None


def test_annotate_keeps_order_and_unknowns():
    meta = {"verification": {"problems": ["something new", _passage_problem("Satz.", "de")]}}
    assert [k and k["key"] for k in annotate(meta)["verification"]["problem_keys"]] == [None, "no_passage"]


def test_step_is_a_string_with_a_key():
    s = Step("DE: Entwurf wird geschrieben", "step_draft", lang="DE")
    assert s == "DE: Entwurf wird geschrieben" and s.key == "step_draft" and s.args == {"lang": "DE"}
