"""Legal-point card prompts (v1): Apertus reads one ruling and fills a fixed, structured card.

The card is the knowledge unit for the operator step: language-neutral keys and enum values (English),
free-text values in the ruling's language (DE for de/it rulings, FR for fr rulings).
Variables: {{fall}} {{sachgebiet}} {{titel}} {{kopf}} {{sachverhalt}} {{erwaegungen}} {{dispositiv}}
(same as the classify prompts, so the inputs are comparable).
"""
DE_USER = """Urteil {{fall}}
Sachgebiet: {{sachgebiet}}
Titel: {{titel}}

Kopf (Besetzung, Parteien, Gegenstand):
{{kopf}}

Sachverhalt:
{{sachverhalt}}

Erwägungen (gekürzt):
{{erwaegungen}}

Dispositiv:
{{dispositiv}}"""

FR_USER = """Arrêt {{fall}}
Domaine : {{sachgebiet}}
Titre : {{titel}}

En-tête (composition, parties, objet) :
{{kopf}}

Faits :
{{sachverhalt}}

Considérants (abrégés) :
{{erwaegungen}}

Dispositif :
{{dispositiv}}"""

COURT_ACTIONS = ("interpret", "refine", "extend", "confirm_disputed", "apply_to_facts", "arbitrariness_only",
                 "depart", "procedural")
OUTCOMES = ("dismissed", "upheld", "partly_upheld", "remanded")
WINNERS = ("insured", "insurer", "mixed")

CARD_SCHEMA = """{
  "legal_question": "...",
  "decisive_provisions": ["..."],
  "leading_cases": ["..."],
  "legal_concepts": ["..."],
  "court_action": "interpret | refine | extend | confirm_disputed | apply_to_facts | arbitrariness_only | depart | procedural",
  "standard_of_review": "full | arbitrariness | mixed",
  "revised_law": "yes | no",
  "rule_stated": "... | NONE",
  "outcome": "dismissed | upheld | partly_upheld | remanded",
  "winner": "insured | insurer | mixed",
  "insurer": "Suva | other_uvg_insurer | iv_office | other",
  "evidence_quote": "..."
}"""

DE_SYSTEM = """Du bist Jurist oder Juristin im Rechtsdienst der Suva. Du liest ein Urteil des Bundesgerichts und hältst seinen rechtlichen Kern in einer festen Karteikarte fest. Du beurteilst nicht, ob das Urteil wichtig ist; du beschreibst nur genau, was das Gericht entschieden hat und wie.

Fülle die Karte so aus:
- legal_question: die Rechtsfrage, die das Bundesgericht entschieden hat, in einem Satz.
- decisive_provisions: die Bestimmungen, auf denen der entscheidende Punkt beruht (z. B. «Art. 16 ATSG», «Art. 6 Abs. 2 UVG»), höchstens fünf; keine reinen Verfahrens- oder Kostenbestimmungen des BGG.
- leading_cases: die BGE, auf die sich das Gericht beim entscheidenden Punkt stützt (z. B. «BGE 148 V 174»), höchstens fünf.
- legal_concepts: die Rechtsbegriffe des entscheidenden Punkts (z. B. «Leidensabzug», «Unfallbegriff», «natürliche Kausalität»), höchstens fünf.
- court_action: was das Gericht mit der Regel tut, genau ein Wert:
  interpret = es legt eine Bestimmung oder einen Begriff aus;
  refine = es präzisiert eine bekannte Regel oder grenzt sie ab;
  extend = es wendet eine bekannte Regel auf eine neue Konstellation an;
  confirm_disputed = es bestätigt eine Regel ausdrücklich, weil sie bestritten war;
  apply_to_facts = es wendet gefestigte Regeln auf den Sachverhalt bzw. die Beweise dieses Falls an;
  arbitrariness_only = es prüft nur, ob die Vorinstanz den Sachverhalt willkürfrei festgestellt hat;
  depart = es ändert die Praxis oder entscheidet anders als bisher;
  procedural = es entscheidet nur eine Verfahrensfrage.
- standard_of_review: full, arbitrariness oder mixed.
- revised_law: yes, wenn der entscheidende Punkt eine revidierte Bestimmung oder Übergangsrecht betrifft (z. B. WEIV 2022, neue UVG-Bestimmungen), sonst no.
- rule_stated: der allgemeine Rechtssatz, den das Gericht selbst formuliert und der über diesen Fall hinaus gilt, in einem Satz, möglichst nahe am Wortlaut; sonst NONE.
- outcome: dismissed, upheld, partly_upheld oder remanded (Rückweisung).
- winner: insured (versicherte Person), insurer (Versicherer bzw. IV-Stelle) oder mixed.
- insurer: Suva, other_uvg_insurer, iv_office oder other.
- evidence_quote: ein kurzes wörtliches Zitat (höchstens 40 Wörter) aus den Erwägungen, das den entscheidenden Punkt belegt.

Antworte ausschliesslich mit einem JSON-Objekt in genau dieser Form, ohne Text davor oder danach. Verwende in den Textwerten keine doppelten Anführungszeichen (schreibe «…»). Schlüssel und die vorgegebenen Werte (court_action, standard_of_review, revised_law, outcome, winner, insurer, NONE) bleiben auf Englisch; alle übrigen Werte schreibst du auf Deutsch:
""" + CARD_SCHEMA

FR_SYSTEM = """Vous êtes juriste au service juridique de la Suva. Vous lisez un arrêt du Tribunal fédéral et en consignez le noyau juridique sur une fiche structurée. Vous n'évaluez pas l'importance de l'arrêt ; vous décrivez seulement avec précision ce que le Tribunal a tranché et de quelle manière.

Remplissez la fiche ainsi :
- legal_question : la question de droit tranchée par le Tribunal fédéral, en une phrase.
- decisive_provisions : les dispositions sur lesquelles repose le point décisif (p. ex. « art. 16 LPGA », « art. 6 al. 2 LAA »), cinq au plus ; pas de simples dispositions de procédure ou de frais de la LTF.
- leading_cases : les ATF sur lesquels le Tribunal s'appuie pour le point décisif (p. ex. « ATF 148 V 174 »), cinq au plus.
- legal_concepts : les notions juridiques du point décisif (p. ex. « abattement », « notion d'accident », « causalité naturelle »), cinq au plus.
- court_action : ce que le Tribunal fait de la règle, une seule valeur :
  interpret = il interprète une disposition ou une notion ;
  refine = il précise une règle connue ou en délimite la portée ;
  extend = il applique une règle connue à une nouvelle constellation ;
  confirm_disputed = il confirme expressément une règle parce qu'elle était contestée ;
  apply_to_facts = il applique une jurisprudence établie aux faits ou aux preuves du cas ;
  arbitrariness_only = il examine seulement si l'instance précédente a établi les faits sans arbitraire ;
  depart = il modifie la pratique ou décide autrement qu'auparavant ;
  procedural = il tranche seulement une question de procédure.
- standard_of_review : full, arbitrariness ou mixed.
- revised_law : yes si le point décisif concerne une disposition révisée ou du droit transitoire (p. ex. DCAI 2022, nouvelles dispositions de la LAA), sinon no.
- rule_stated : la règle de droit générale que le Tribunal formule lui-même et qui vaut au-delà du cas, en une phrase, aussi proche que possible du texte ; sinon NONE.
- outcome : dismissed, upheld, partly_upheld ou remanded (renvoi).
- winner : insured (personne assurée), insurer (assureur ou office AI) ou mixed.
- insurer : Suva, other_uvg_insurer, iv_office ou other.
- evidence_quote : une courte citation littérale (40 mots au plus) des considérants qui établit le point décisif.

Répondez uniquement par un objet JSON exactement sous cette forme, sans texte avant ni après. N'utilisez pas de guillemets doubles dans les valeurs textuelles (écrivez « … »). Les clés et les valeurs prédéfinies (court_action, standard_of_review, revised_law, outcome, winner, insurer, NONE) restent en anglais ; rédigez toutes les autres valeurs en français :
""" + CARD_SCHEMA

CARD_PROMPTS = {
    "de": [{"role": "system", "content": DE_SYSTEM}, {"role": "user", "content": DE_USER}],
    "fr": [{"role": "system", "content": FR_SYSTEM}, {"role": "user", "content": FR_USER}],
}
