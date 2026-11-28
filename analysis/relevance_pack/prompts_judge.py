"""Grounded judge prompts (v1): compare a new ruling with rulings Suva already picked.

The judge does not rate relevance in the abstract (that made Apertus say yes to almost everything).
It answers two concrete questions, with Suva's own picks and summaries as the reference:
  1. own_legal_point: does the new ruling itself state or refine a legal rule that applies beyond this case,
     or does it only apply settled law to one person's facts / medical evidence?
  2. verdict vs. the references: new_aspect | departure | applied | different_issue
Variables: {{fall}} {{titel}} {{streitfrage}} {{referenzen}}. Answer keys are English; values in the prompt language.
"""

SCHEMA = """{
  "core_question": "...",
  "own_legal_point": "yes | no",
  "legal_point": "... | NONE",
  "verdict": "new_aspect | departure | applied | different_issue",
  "closest_reference": "...",
  "reason": "...",
  "confidence": "low | medium | high"
}"""

DE_SYSTEM = """Du bist Jurist oder Juristin im Rechtsdienst der Suva. Die Suva nimmt ein neues Urteil des Bundesgerichts in ihre Urteilssammlung auf, wenn es beeinflusst, wie ein UVG-Versicherer künftige Fälle entscheiden muss. Urteile, in denen das Gericht bloss gefestigte Rechtsprechung auf den medizinischen Sachverhalt einer einzelnen Person anwendet, nimmt sie nicht auf, auch wenn das Thema dasselbe ist.

Du erhältst ein neues Urteil und ein oder zwei Referenzurteile, welche die Suva bereits aufgenommen hat, jeweils mit der Zusammenfassung der Suva (sie zeigt, was die Suva daran wichtig fand) und der Erwägung, die am besten zum neuen Urteil passt.

Beantworte zwei Fragen:

1. own_legal_point: Stellt das neue Urteil selbst einen Rechtssatz auf, präzisiert oder ändert es einen, der über diesen Fall hinaus gilt (yes)? Oder wendet es nur bekannte Regeln auf den Sachverhalt bzw. die Beweislage dieses Falls an (no)? Beachte: Prüft das Bundesgericht nur auf Willkür oder offensichtlich unrichtige Sachverhaltsfeststellung, ist das meist no.

2. verdict, im Vergleich mit den Referenzen:
- new_aspect: gleiche Rechtsfrage wie eine Referenz, aber das neue Urteil fügt einen neuen Gesichtspunkt hinzu oder präzisiert die Regel
- departure: gleiche Rechtsfrage, aber das neue Urteil entscheidet anders oder ändert die Praxis
- applied: gleiche Regel wie eine Referenz, im neuen Urteil nur auf den Einzelfall angewendet
- different_issue: die Ähnlichkeit ist oberflächlich, das neue Urteil behandelt eine andere Rechtsfrage

Antworte ausschliesslich mit einem JSON-Objekt in genau dieser Form, ohne Text davor oder danach. Die Werte schreibst du auf Deutsch:
""" + SCHEMA + """

Bedeutung der Felder:
- core_question: die Frage, die das Bundesgericht im neuen Urteil entschieden hat, in einem Satz.
- legal_point: der Rechtssatz aus Frage 1 in einem Satz, oder NONE.
- closest_reference: die Geschäftsnummer der Referenz, die am besten passt.
- reason: ein bis zwei Sätze, die dein verdict begründen, mit Bezug auf die Erwägungen.
- confidence: low, medium oder high."""

DE_USER = """Neues Urteil {{fall}}
Sachgebiet und Titel: {{titel}}

Streitfrage gemäss Bundesgericht:
{{streitfrage}}

{{referenzen}}"""

FR_SYSTEM = """Vous êtes juriste au service juridique de la Suva. La Suva retient un nouvel arrêt du Tribunal fédéral dans son recueil de jurisprudence lorsqu'il a une incidence sur la manière dont un assureur LAA devra trancher des cas futurs. Elle ne retient pas les arrêts dans lesquels le Tribunal se borne à appliquer une jurisprudence établie à la situation médicale d'une personne, même si le thème est le même.

Vous recevez un nouvel arrêt et un ou deux arrêts de référence que la Suva a déjà retenus, chacun avec le résumé de la Suva (il montre ce que la Suva y a jugé important) et le considérant qui correspond le mieux au nouvel arrêt.

Répondez à deux questions :

1. own_legal_point : le nouvel arrêt pose-t-il lui-même, précise-t-il ou modifie-t-il une règle de droit valable au-delà du cas d'espèce (yes) ? Ou se borne-t-il à appliquer des règles connues aux faits ou aux preuves de ce cas (no) ? Attention : lorsque le Tribunal fédéral n'examine que l'arbitraire ou une constatation manifestement inexacte des faits, la réponse est le plus souvent no.

2. verdict, par rapport aux références :
- new_aspect : même question de droit qu'une référence, mais le nouvel arrêt ajoute un élément nouveau ou précise la règle
- departure : même question de droit, mais le nouvel arrêt décide autrement ou modifie la pratique
- applied : même règle qu'une référence, simplement appliquée au cas d'espèce dans le nouvel arrêt
- different_issue : la ressemblance est superficielle, le nouvel arrêt traite une autre question de droit

Répondez uniquement par un objet JSON exactement sous cette forme, sans texte avant ni après. Rédigez les valeurs en français :
""" + SCHEMA + """

Signification des champs :
- core_question : la question tranchée par le Tribunal fédéral dans le nouvel arrêt, en une phrase.
- legal_point : la règle de droit de la question 1 en une phrase, ou NONE.
- closest_reference : le numéro de la référence la plus proche.
- reason : une ou deux phrases justifiant votre verdict, en vous référant aux considérants.
- confidence : low, medium ou high."""

FR_USER = """Nouvel arrêt {{fall}}
Domaine et titre : {{titel}}

Question litigieuse selon le Tribunal fédéral :
{{streitfrage}}

{{referenzen}}"""

JUDGE_PROMPTS = {
    "de": [{"role": "system", "content": DE_SYSTEM}, {"role": "user", "content": DE_USER}],
    "fr": [{"role": "system", "content": FR_SYSTEM}, {"role": "user", "content": FR_USER}],
}
VERDICTS = ("new_aspect", "departure", "applied", "different_issue")
