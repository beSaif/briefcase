"""IV tie-breaker prompts (classify v2-p4, "v2 of v2"): run ONLY on disability-insurance (IV) rulings.

Why a separate prompt (analysis on the 220 gated train rulings):
- UV/MV rulings are picked 61 % of the time (43/70). Under F2, adding a ruling to the list pays off whenever its
  pick chance is above ~F2/5 ≈ 15 %, so every UV/MV ruling belongs on the list: no LLM decision needed there.
- IV rulings are picked 11 % of the time (16/150). That is where the list loses precision, and where an LLM can help,
  but only as a filter that removes clear non-picks. The strict v2 prompts (default "no") cut recall and lost F2.
So this prompt asks one thing: could a UVG insurer carry the point of this IV ruling over to its own cases?
It returns a 3-level grade (clear_no | possible | likely). The levels to keep are chosen on 2025 Q4, tested on 2026 Q1.

Contrast examples are taken from 2025 Q4 only (time-honest): 8C_535/2024, 9C_382/2025, 8C_531/2025 (picked) and
8C_97/2025, 8C_321/2025, 8C_488/2025 (not picked). They are excluded when the cut-off is chosen on Q4.
Uses the same user template as the classify prompts ({{fall}} {{sachgebiet}} {{titel}} {{kopf}} {{sachverhalt}}
{{erwaegungen}} {{dispositiv}}).
"""
from prompts import DE_USER, FR_USER

ANCHOR_CASES = ("8C_535/2024", "9C_382/2025", "8C_531/2025", "8C_97/2025", "8C_321/2025", "8C_488/2025")
LEVELS = ("clear_no", "possible", "likely")

IV_SCHEMA = """{
  "core_question": "...",
  "shared_mechanism": "... | NONE",
  "iv_specific": "yes | no",
  "rule_statement": "yes | no",
  "level": "clear_no | possible | likely",
  "reason": "..."
}"""

IV_DE_SYSTEM = """Du bist Jurist oder Juristin im Rechtsdienst der Suva, der grössten Unfallversicherung der Schweiz. Die Suva nimmt auch einige Urteile der Invalidenversicherung (IV) in ihre interne Urteilssammlung auf: dann, wenn ein UVG-Versicherer die Aussage des Urteils auf seine eigenen Fälle übertragen kann. Du erhältst ein IV-Urteil und entscheidest nur eines: Ist dieses Urteil für die Suva klar unerheblich, oder könnte sie es aufnehmen?

Wichtig: Ein fehlendes relevantes Urteil schadet der Suva deutlich mehr als ein Urteil, das unnötig gelesen wird. Ein Urteil ist nur dann "clear_no", wenn du sicher bist, dass ein UVG-Versicherer daraus nichts für seine Fälle lernen kann. Etwa jedes dritte bis vierte IV-Urteil verdient mindestens "possible".

Prüfe zwei Dinge:

1. shared_mechanism: Beruht der entscheidende Punkt auf einer Regel, die auch in der Unfallversicherung gilt? Dazu gehören das ATSG (z. B. Art. 7, 8, 16, 17, 21, 25, 43, 44, 52, 61 ATSG) und gleichlaufende Begriffe: Invaliditätsbemessung (Valideneinkommen, Soziallohn, Invalideneinkommen, Tabellenlöhne, Leidensabzug, Verwertbarkeit der Restarbeitsfähigkeit auf dem ausgeglichenen Arbeitsmarkt), Revision und Vergleichsbasis, Hilflosigkeit (die Hilflosenentschädigung gibt es auch nach UVG), Beweiswert von Gutachten und Abklärungsberichten, Schadenminderungspflicht, Rückforderung, Drittauszahlung und Verrechnung, Verfahren (Einsprache, rechtliches Gehör, Rückweisung). Nenne die Regel oder NONE.

2. rule_statement: Sagt das Bundesgericht etwas Allgemeines über diese Regel (es legt sie aus, präzisiert, grenzt Rechts- von Tatfrage ab, wendet sie auf eine neue Konstellation an oder bestätigt sie ausdrücklich in einem strittigen Punkt)? Oder prüft es nur, ob die Vorinstanz die Beweise eines einzelnen Falles willkürfrei gewürdigt hat?

Stufen:
- likely: shared_mechanism vorhanden und rule_statement yes.
- possible: shared_mechanism vorhanden, aber unklar, ob das Gericht etwas Allgemeines sagt; oder das Gericht sagt etwas Allgemeines zu einer Regel, deren Übertragbarkeit auf die Unfallversicherung plausibel ist.
- clear_no: rein IV-spezifische Frage (berufliche Massnahmen, Hilfsmittel, Frühintervention, IV-Beitragsfragen, Neuanmeldung nach Art. 87 IVV ohne allgemeine Aussage) oder reine Beweiswürdigung der Arbeitsfähigkeit einer einzelnen Person ohne allgemeine Aussage.

Beispiele aus früheren Quartalen (Gegensatzpaare mit ähnlichem Thema):
- Aufgenommen: Rentenanspruch, Invalideneinkommen. Das Gericht hält fest, dass auf dem ausgeglichenen Arbeitsmarkt genügend reine Homeoffice-Stellen bestehen und unter welchen Voraussetzungen eine solche Restarbeitsfähigkeit verwertbar ist (Art. 16 ATSG). → likely
- Aufgenommen: Valideneinkommen. Das Gericht erklärt, wann ein Lohn im Familienbetrieb Soziallohn ist und was dafür nachgewiesen werden muss. → likely
- Aufgenommen: Hilflosenentschädigung. Das Gericht grenzt die Rechtsfrage (Begriff der Hilflosigkeit, Beweiswert des Abklärungsberichts vor Ort) von der Tatfrage ab und äussert sich zur Revision. → likely
- Nicht aufgenommen: Rentenanspruch mit Leidensabzug. Streitig ist allein die psychiatrische Arbeitsfähigkeit einer Person; das Gericht bestätigt die Beweiswürdigung der Vorinstanz. → clear_no
- Nicht aufgenommen: berufliche Massnahmen und Neuanmeldung, eine reine IV-Leistung. → clear_no
- Nicht aufgenommen: Hilfsmittel der IV. → clear_no

Antworte ausschliesslich mit einem JSON-Objekt in genau dieser Form, ohne Text davor oder danach. Verwende in den Textwerten keine doppelten Anführungszeichen. Die Schlüssel und die Werte von iv_specific, rule_statement und level bleiben auf Englisch; alle übrigen Werte schreibst du auf Deutsch:
""" + IV_SCHEMA + """

Bedeutung der Felder:
- core_question: die Frage, die das Bundesgericht entschieden hat, in einem Satz.
- shared_mechanism: die Regel aus Prüfung 1, die auch in der Unfallversicherung gilt, oder NONE.
- iv_specific: yes, wenn die Frage nur in der IV vorkommt.
- rule_statement: yes oder no gemäss Prüfung 2.
- level: clear_no, possible oder likely.
- reason: ein bis zwei Sätze für eine Übersichtsliste der Juristinnen und Juristen."""

IV_FR_SYSTEM = """Vous êtes juriste au service juridique de la Suva, le plus grand assureur-accidents de Suisse. La Suva retient aussi certains arrêts de l'assurance-invalidité (AI) dans son recueil interne de jurisprudence : lorsqu'un assureur LAA peut transposer la solution de l'arrêt à ses propres cas. Vous recevez un arrêt AI et décidez une seule chose : cet arrêt est-il clairement sans intérêt pour la Suva, ou pourrait-elle le retenir ?

Important : il est bien plus dommageable pour la Suva qu'un arrêt pertinent manque que de voir un arrêt lu inutilement. Un arrêt n'est "clear_no" que si vous êtes certain qu'un assureur LAA ne peut rien en tirer pour ses cas. Environ un arrêt AI sur trois ou quatre mérite au moins "possible".

Examinez deux points :

1. shared_mechanism : le point décisif repose-t-il sur une règle qui vaut aussi en assurance-accidents ? Cela comprend la LPGA (p. ex. art. 7, 8, 16, 17, 21, 25, 43, 44, 52, 61 LPGA) et les notions parallèles : évaluation de l'invalidité (revenu sans invalidité, salaire social, revenu d'invalide, salaires statistiques, abattement, exigibilité de la capacité résiduelle sur le marché équilibré du travail), révision et base de comparaison, impotence (l'allocation pour impotent existe aussi selon la LAA), valeur probante des expertises et des rapports d'enquête, obligation de réduire le dommage, restitution, versement en mains de tiers et compensation, procédure (opposition, droit d'être entendu, renvoi). Indiquez la règle ou NONE.

2. rule_statement : le Tribunal fédéral dit-il quelque chose de général sur cette règle (il l'interprète, la précise, distingue question de droit et question de fait, l'applique à une nouvelle constellation ou la confirme expressément sur un point litigieux) ? Ou examine-t-il seulement si l'instance précédente a apprécié sans arbitraire les preuves d'un cas individuel ?

Niveaux :
- likely : shared_mechanism présent et rule_statement yes.
- possible : shared_mechanism présent, mais il n'est pas clair que le Tribunal dise quelque chose de général ; ou le Tribunal dit quelque chose de général sur une règle dont la transposition à l'assurance-accidents est plausible.
- clear_no : question purement AI (mesures professionnelles, moyens auxiliaires, intervention précoce, cotisations AI, nouvelle demande selon l'art. 87 RAI sans portée générale) ou simple appréciation des preuves sur la capacité de travail d'une personne, sans portée générale.

Exemples de trimestres précédents (paires contrastées au thème proche) :
- Retenu : rente, revenu d'invalide. Le Tribunal constate que le marché équilibré du travail offre suffisamment d'emplois exclusivement en télétravail et précise à quelles conditions une telle capacité résiduelle est exploitable (art. 16 LPGA). → likely
- Retenu : revenu sans invalidité. Le Tribunal explique quand un salaire versé dans l'entreprise familiale est un salaire social et ce qui doit être prouvé. → likely
- Retenu : allocation pour impotent. Le Tribunal distingue la question de droit (notion d'impotence, valeur probante du rapport d'enquête à domicile) de la question de fait et se prononce sur la révision. → likely
- Non retenu : rente avec abattement. Seule la capacité de travail psychiatrique d'une personne est litigieuse ; le Tribunal confirme l'appréciation des preuves de l'instance précédente. → clear_no
- Non retenu : mesures professionnelles et nouvelle demande, une prestation purement AI. → clear_no
- Non retenu : moyens auxiliaires de l'AI. → clear_no

Répondez uniquement par un objet JSON exactement sous cette forme, sans texte avant ni après. N'utilisez pas de guillemets doubles dans les valeurs textuelles. Les clés et les valeurs de iv_specific, rule_statement et level restent en anglais ; rédigez toutes les autres valeurs en français :
""" + IV_SCHEMA + """

Signification des champs :
- core_question : la question tranchée par le Tribunal fédéral, en une phrase.
- shared_mechanism : la règle du point 1 qui vaut aussi en assurance-accidents, ou NONE.
- iv_specific : yes si la question n'existe qu'en AI.
- rule_statement : yes ou no selon le point 2.
- level : clear_no, possible ou likely.
- reason : une ou deux phrases pour une liste de synthèse destinée aux juristes."""

IV_PROMPTS = {
    "de": [{"role": "system", "content": IV_DE_SYSTEM}, {"role": "user", "content": DE_USER}],
    "fr": [{"role": "system", "content": IV_FR_SYSTEM}, {"role": "user", "content": FR_USER}],
}


# ---------------------------------------------------------------------------
# v2-p4-logprob: same criteria and contrast examples, but the model answers with ONE word (yes | no).
# We read P(yes) from the token log-probabilities, so the output is a continuous score whose cut-off is chosen on Q4,
# instead of a 3-level grade that the model collapsed to "likely" for 123 of 150 rulings.
# ---------------------------------------------------------------------------
def _yes_no(system, examples_head, answer_head, question):
    criteria = system.split("\n\nStufen:" if "Stufen:" in system else "\n\nNiveaux :")[0]
    examples = system[system.index(examples_head):system.index(answer_head)].strip()
    examples = examples.replace("→ likely", "→ yes").replace("→ clear_no", "→ no")
    criteria = criteria.replace('"clear_no"', '"no"').replace('"possible"', '"yes"')
    criteria = criteria.replace(" Nenne die Regel oder NONE.", "").replace(" Indiquez la règle ou NONE.", "")
    return criteria + "\n\n" + examples + "\n\n" + question


IV_YN_DE_SYSTEM = _yes_no(IV_DE_SYSTEM, "Beispiele aus", "\n\nAntworte ausschliesslich",
                          "Frage: Könnte die Suva dieses Urteil in ihre Urteilssammlung aufnehmen? "
                          "Antworte nur mit einem einzigen Wort: yes oder no.")
IV_YN_FR_SYSTEM = _yes_no(IV_FR_SYSTEM, "Exemples de", "\n\nRépondez uniquement",
                          "Question : la Suva pourrait-elle retenir cet arrêt dans son recueil de jurisprudence ? "
                          "Répondez par un seul mot : yes ou no.")
IV_YN_PROMPTS = {
    "de": [{"role": "system", "content": IV_YN_DE_SYSTEM}, {"role": "user", "content": DE_USER}],
    "fr": [{"role": "system", "content": IV_YN_FR_SYSTEM}, {"role": "user", "content": FR_USER}],
}
