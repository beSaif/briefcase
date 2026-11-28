"""Message keys for the review UI, so it can show checks and job steps in its own language.

The pipeline writes its check messages in the summary's language (German or French), because the repair
pass sends them back to Apertus as instructions. The UI, though, runs in English, German or French. This
module turns a stored message into a key plus its variable parts ("items", a quote, numbers), which the
browser translates (i18n.js, keys "chk_*" and "step_*"). It reads the messages already stored in the
database too, so old summaries need no migration. A message with no matching pattern keeps its own text.
"""
from __future__ import annotations

import re


class Step(str):
    """A progress message: its German/French text for logs and the CLI, plus a key for the UI."""

    key: str
    args: dict

    def __new__(cls, text: str, key: str, **args) -> "Step":
        o = super().__new__(cls, text)
        o.key, o.args = key, args
        return o


# key -> (German pattern, French pattern); the named groups become the arguments
_Q = r"«\s?(?P<q>.*?)\s?»"
PATTERNS: list[tuple[str, str, str]] = [
    ("consid_missing", r"Diese Erwägungsnummern gibt es im Urteil nicht: (?P<items>.+?) — ",
     r"Ces numéros de considérants n'existent pas dans l'arrêt : (?P<items>.+?) — "),
    ("articles_missing", r"Diese Gesetzesartikel kommen im Urteil nicht vor: (?P<items>.+?) — ",
     r"Ces articles ne figurent pas dans l'arrêt : (?P<items>.+?) — "),
    ("outcome_mismatch", r"Das Ergebnis stimmt nicht mit dem Dispositiv überein \(Dispositiv: " + _Q + r"\)",
     r"L'issue ne correspond pas au dispositif \(dispositif : " + _Q + r"\)"),
    ("remand_wrong", r"Falscher Adressat der Rückweisung im Schlusssatz; laut Dispositiv: " + _Q,
     r"Mauvais destinataire du renvoi dans la phrase finale ; selon le dispositif : " + _Q),
    ("appellant_wrong", r"Falsche Partei als Beschwerdeführerin im Schlusssatz",
     r"Mauvaise partie désignée comme recourante dans la phrase finale"),
    ("dates_remove", r"Kalenderdaten streichen: (?P<items>.+?) — ", r"Supprimer les dates : (?P<items>.+?) — "),
    ("suva_not_party", r"Die Suva ist nicht Partei dieses Verfahrens", r"La Suva n'est pas partie à cette procédure"),
    ("anonymised", r"Anonymisierte Platzhalter", r"Les désignations anonymisées"),
    ("law_abbr", r"Gesetzesabkürzungen in einer anderen Sprache: (?P<items>.+?) — ",
     r"Abréviations de lois dans une autre langue : (?P<items>.+?) — "),
    ("wrong_term", r"Falscher Fachbegriff: (?P<items>.+?) \(", r"Terme inexact : (?P<items>.+?) \("),
    ("mv_terms", r"Militärversicherung, nicht Unfallversicherung: «(?P<items>.+?)» ersetzen",
     r"Assurance militaire, non assurance-accidents : remplacer « (?P<items>.+?) » par"),
    ("broken_text", r"Fehlerhafter Text \(doppelter Artikel\): (?P<items>.+)$",
     r"Texte défectueux \(article redoublé\) : (?P<items>.+)$"),
    ("gender_slip", r"Falscher Artikel: (?P<items>.+?) — ", r"$^"),
    ("carried_over", r"Wörter aus dem Urteilstext in der Sprache des Urteils stehen geblieben: (?P<items>.+?) — ",
     r"Mots repris tels quels de l'arrêt dans sa langue : (?P<items>.+?) — "),
    ("italian_words", r"Italienische Wörter aus dem Urteil übernommen: (?P<items>.+?) — ",
     r"Mots italiens repris de l'arrêt : (?P<items>.+?) — "),
    ("early_outcome", r"Das Ergebnis vor Bundesgericht steht schon im Sachverhalt; .*?: " + _Q,
     r"L'issue devant le Tribunal fédéral figure déjà dans les faits ; .*? : " + _Q),
    ("remand_several", r"Das Dispositiv weist die Sache an mehrere Stellen zurück \((?P<all>.+?)\); im Text fehlt: "
                       r"(?P<items>.+?) \(Dispositiv",
     r"Le dispositif renvoie la cause à plusieurs autorités \((?P<all>.+?)\) ; manque dans le texte : "
     r"(?P<items>.+?) \(dispositif"),
    ("foreign_words", r"Französische Ausdrücke im deutschen Text, .*?: (?P<items>.+)$",
     r"Termes allemands dans le texte français, .*? : (?P<items>.+)$"),
    ("too_long", r"Der Text ist mit (?P<n>\d+) Wörtern zu lang \(höchstens (?P<max>\d+)\): um etwa (?P<cut>\d+) Wörter",
     r"Le texte est trop long \((?P<n>\d+) mots, au maximum (?P<max>\d+)\) : le raccourcir d'environ (?P<cut>\d+) mots"),
    ("no_refs", r"Keine Fundstelle zitiert: .*?verfügbar: (?P<items>.+?)\.$",
     r"Aucune référence citée : .*?disponibles : (?P<items>.+?)\.$"),
    ("no_passage", r"Apertus fand im Urteil keine Stelle, die diesen Satz belegt – bitte prüfen: " + _Q,
     r"Apertus n'a trouvé dans l'arrêt aucun passage qui étaye cette phrase – à vérifier : " + _Q),
]
_COMPILED = [(k, re.compile(de, re.S), re.compile(fr, re.S)) for k, de, fr in PATTERNS]


def keyed(message: str) -> dict | None:
    """{"key", "args"} for a check message the pipeline wrote, or None for one this module doesn't know."""
    if not isinstance(message, str):
        return None
    for key, de, fr in _COMPILED:
        m = de.match(message) or fr.match(message)
        if m:
            return {"key": key, "args": {k: v for k, v in m.groupdict().items() if v is not None}}
    return None


def annotate(meta: dict) -> dict:
    """Add verification.problem_keys (same order as problems, None where unknown) to a summary's meta."""
    v = meta.get("verification") if isinstance(meta, dict) else None
    if isinstance(v, dict) and isinstance(v.get("problems"), list):
        v["problem_keys"] = [keyed(p) for p in v["problems"]]
    return meta
