"""Prompt construction (instructions are written in the target language so the model writes natively)."""
from __future__ import annotations

from . import source as S
from . import style

# The French writer overshoots the length it is given by 15-50 % (Q2 2026 top 10: 258-399 words for a stated
# maximum of ~260; the human French median is 226), the German one by ~0-10 %. The French numbers in the prompt
# are scaled down so that the output lands near the human length; the verifier keeps the unscaled limits.
FR_SCALE = 0.85

LANG_NAME = {"de": {"de": "deutsch", "fr": "französisch", "it": "italienisch"},
             "fr": {"de": "allemand", "fr": "français", "it": "italien"}}


ACCURACY = {
    "de": [
        "Jede Aussage muss im Urteil stehen. Die Beispiele betreffen andere Fälle: aus ihnen nie Tatsachen, Diagnosen, "
        "Ereignisse, Rollen, Rechtssätze oder Begründungen übernehmen, nur Stil und Satzmuster.",
        "Rechtsgrundsätze so wiedergeben, wie das Bundesgericht sie formuliert (siehe «Wortlaut» in der Analyse): "
        "Bedingungen, Verneinungen und Ausnahmen nie umkehren; Artikel mit dem Absatz, den das Urteil nennt.",
        "Nur Aussagen des Bundesgerichts als solche darstellen. Vorbringen der Parteien und Würdigungen der Vorinstanz "
        "als solche kennzeichnen («Die Vorinstanz durfte ohne Willkür annehmen, dass …»).",
        "Sachverhalt kurz, höchstens drei Sätze: Ereignis, streitige Leistung, was Versicherer und Vorinstanz entschieden "
        "haben (genau wie in der «Prozessgeschichte im Wortlaut» der Eckdaten) und wer ans Bundesgericht gelangte. "
        "Prozentsätze und Beträge der Vorentscheide nur, wenn die Rechtsfrage davon abhängt, und dann genau wie dort "
        "(«um 5 %» ist nicht «auf 5 %»). Keine Zwischenschritte erfinden. Das Ergebnis vor Bundesgericht nur im Schlusssatz.",
        "Fundstellen (E. …) aus der Analyse übernehmen, jeweils bei der Aussage, die in dieser Erwägung steht.",
        "Aufbau wie im Hausstil: zuerst der Sachverhalt (ein bis drei Sätze), danach beginnt der zweite Absatz mit der "
        "Kernaussage der Analyse. Ist die Frage erstmals entschieden, nicht «erinnert daran», sondern «entscheidet» bzw. "
        "«hält fest».",
        "Alle Fachbegriffe und Gesetzesabkürzungen deutsch (UVG, UVV, ATSG, IVG, IVV, BGG), auch wenn das Urteil "
        "französisch oder italienisch ist; kein Wort aus der Sprache des Urteils stehen lassen.",
    ],
    "fr": [
        "Chaque affirmation doit figurer dans l'arrêt. Les exemples concernent d'autres affaires : n'en reprenez jamais "
        "des faits, diagnostics, événements, rôles, règles ou motifs, seulement le style et les tournures.",
        "Restituer les principes tels que le Tribunal fédéral les formule (voir les « termes de l'arrêt » dans la fiche) : ne jamais "
        "inverser une condition, une négation ou une exception ; citer l'article avec l'alinéa indiqué dans l'arrêt.",
        "Ne présenter comme telles que les affirmations du Tribunal fédéral. Les griefs des parties et l'appréciation de "
        "la juridiction cantonale sont signalés comme tels (« la juridiction cantonale pouvait sans arbitraire retenir que … »).",
        "Faits brefs, trois phrases au plus : événement, prestation litigieuse, ce qu'ont décidé l'assureur et la "
        "juridiction cantonale (exactement comme dans la « Procédure, dans les termes de l'arrêt » des données clés) et "
        "qui a recouru au Tribunal fédéral. Taux et montants des décisions antérieures seulement si la question juridique "
        "en dépend, et alors tels quels (« complémentaire de 5 % » n'est pas « de 5 % »). N'inventez aucune étape. L'issue devant le "
        "Tribunal fédéral figure seulement dans la phrase finale.",
        "Reprendre les références (consid. …) de la fiche, chacune pour l'affirmation qui figure dans ce considérant.",
        "Structure du style maison : d'abord les faits (une à trois phrases), puis le deuxième paragraphe commence par le "
        "point clé de la fiche. Si la question est tranchée pour la première fois, écrire « juge » ou « retient », non "
        "« rappelle ».",
        "Tous les termes juridiques et abréviations des lois en français (LAA, OLAA, LPGA, LAI, RAI, LTF), même si l'arrêt "
        "est en allemand ou en italien ; aucun mot de la langue de l'arrêt.",
    ],
}


def _fewshot_block(shots: list[dict], lang: str) -> str:
    parts = []
    for i, s in enumerate(shots, 1):
        if lang == "de":
            head = f"### Beispiel {i}: {style_title(s, 'de')} — Gegenstand: {s.get('subject', '')}"
            if s["kind"] == "expert":
                head += " (von einer Suva-Juristin / einem Suva-Juristen überarbeitet und freigegeben — bevorzugter Stil)"
        else:
            head = f"### Exemple {i} : {style_title(s, 'fr')} — Objet : {s.get('subject', '')}"
            if s["kind"] == "expert":
                head += " (revu et validé par un·e juriste de la Suva — style à privilégier)"
        parts.append(head + "\n" + s[lang].strip())
    return "\n\n".join(parts)


def style_title(shot: dict, lang: str) -> str:
    return S.make_title(shot["case_number"], _date_from_id(shot.get("decision_id")), lang)


def _date_from_id(did: str | None) -> str | None:
    if not did or len(did) < 10:
        return None
    d, m, y = did[:2], did[3:5], did[6:10]
    return f"{y}-{m}-{d}" if (d + m + y).isdigit() else None


def system_prompt(lang: str, shots: list[dict], src: "S.Source", terms: list[dict], n_words: tuple[int, int, int]) -> str:
    g = style.guide()
    tgt, lo, hi = n_words
    rules = g["rules_de" if lang == "de" else "rules_fr"]
    src_lang = src.language if src.language in ("de", "fr", "it") else "de"
    table = style.term_table(terms, src_lang if src_lang != lang else ("fr" if lang == "de" else "de"), lang)
    laws = style.law_table(src_lang if src_lang != lang else ("fr" if lang == "de" else "de"), lang,
                           [a[1] for a in src.articles])
    if src.language == "it":   # Italian judgement: the mined table is DE<->FR only
        i = 1 if lang == "de" else 2
        table = "\n".join(f"- {t[0]} → {t[i]}" for t in S.IT_TERMS) + "\n" + table
    acc = ACCURACY[lang]
    if lang == "de":
        return (
            "Du bist Juristin bzw. Jurist im Rechtsdienst der Suva (Schweizerische Unfallversicherungsanstalt) und "
            "verfasst für die Kolleginnen und Kollegen die interne Zusammenfassung eines Urteils des Schweizerischen "
            "Bundesgerichts. Die Zusammenfassung erscheint zusammen mit einer französischen Fassung, die eine Kollegin "
            "aus der Romandie eigenständig verfasst. Massstab sind Präzision (richtige Rechtsfrage, tragende Begründung, "
            "korrekte Erwägungs- und Artikelangaben, korrektes Ergebnis) und der Stil der Suva-Beispiele.\n\n"
            "Genauigkeit (geht dem Stil vor):\n" + "\n".join(f"- {r}" for r in acc) + "\n\n"
            "Hausstil:\n" + "\n".join(f"- {r}" for r in rules) + "\n"
            f"- Länge: etwa {int(tgt * 0.9)} Wörter, höchstens {tgt}; kurze Urteile kürzer.\n\n"
            "Beispiele von Suva-Juristinnen und -Juristen (Stil, Ton, Wortwahl und Aufbau übernehmen, Inhalt NICHT übernehmen):\n\n"
            + _fewshot_block(shots, "de") + "\n\n"
            "Fachbegriffe, wie sie in den parallelen Suva-Zusammenfassungen verwendet werden (Begriff im Urteil → Begriff "
            "in der deutschen Zusammenfassung):\n" + table + "\n"
            "Gesetzesabkürzungen: " + laws + "."
        )
    return (
        "Vous êtes juriste au service juridique de la Suva et rédigez, pour vos collègues, le résumé interne d'un arrêt "
        "du Tribunal fédéral suisse. Le résumé est publié avec une version allemande rédigée de manière autonome par un "
        "collègue alémanique. Les critères sont la précision juridique (bonne question juridique, motivation décisive, "
        "références exactes aux considérants et aux articles, issue correcte) et le style des exemples de la Suva.\n\n"
        "Exactitude (prime sur le style) :\n" + "\n".join(f"- {r}" for r in acc) + "\n\n"
        "Style maison :\n" + "\n".join(f"- {r}" for r in rules) + "\n"
        f"- Longueur : environ {int(tgt * FR_SCALE * 0.9)} mots, au maximum {int(tgt * FR_SCALE)} ; plus court pour un arrêt simple.\n\n"
        "Exemples rédigés par des juristes de la Suva (reprendre le style, le ton, le vocabulaire et la structure, PAS le contenu) :\n\n"
        + _fewshot_block(shots, "fr") + "\n\n"
        "Terminologie employée dans les résumés parallèles de la Suva (terme de l'arrêt → terme du résumé français) :\n"
        + table + "\n"
        "Abréviations des lois : " + laws + "."
    )


def user_prompt(lang: str, src: "S.Source", anchor: str | None = None, anchor_lang: str | None = None,
                notes: dict | None = None, n_words: tuple[int, int, int] | None = None) -> str:
    ln = LANG_NAME[lang].get(src.language, src.language)
    outcome = style.outcome_sentence(src, lang)
    nb = notes_block(notes, lang) if notes else ""
    if lang == "de":
        p = ("Eckdaten (automatisch aus dem Urteil gelesen):\n" + S.eckdaten(src, "de") + "\n\n"
             f"Urteil im Wortlaut ({ln}):\n<<<\n{src.text_for_prompt()}\n>>>\n\n")
        if nb:
            p += ("Analyse des Urteils (von einer Kollegin erstellt; die Erwägungsnummern sind am Urteilstext geprüft). "
                  "Sie legt den Inhalt fest, den die deutsche und die französische Fassung gemeinsam haben; "
                  "formuliere aber selbst, mit den deutschen Fachbegriffen und nicht als Übersetzung:\n<<<\n" + nb + "\n>>>\n\n"
                  "Gib die Rechtsgrundsätze und die tragenden Argumente mit ihrer Fundstelle in Klammern an, z. B. (E. 4.2), "
                  "und verwende dafür die Erwägungsnummern aus der Analyse.\n\n")
        if anchor:
            p += ("Zur inhaltlichen Abstimmung: die französische Fassung der Kollegin (gleiche Aussagen, gleiche "
                  "Erwägungsangaben; NICHT wörtlich übersetzen, sondern als deutschsprachige Juristin mit den deutschen "
                  "Fachbegriffen formulieren):\n<<<\n" + anchor + "\n>>>\n\n")
        if n_words:
            p += (f"Länge: etwa {int(n_words[0] * 0.9)} Wörter, auf keinen Fall mehr als {n_words[0]}. Nicht jeden Punkt der Analyse "
                  "übernehmen, nur die Kernaussage und die tragenden Punkte; Sachverhalt in zwei bis drei Sätzen.\n")
        p += ("Schreibe jetzt die deutsche Zusammenfassung dieses Urteils im Suva-Hausstil. "
              + (f"Der Schlusssatz zum Ergebnis kann lauten: «{outcome}» (an das Dispositiv angepasst). " if outcome else "")
              + "Gib nur den Text der Zusammenfassung aus, ohne Titel.")
        return p
    p = ("Données clés (extraites automatiquement de l'arrêt) :\n" + S.eckdaten(src, "fr") + "\n\n"
         f"Texte intégral de l'arrêt ({ln}) :\n<<<\n{src.text_for_prompt()}\n>>>\n\n")
    if nb:
        p += ("Fiche d'analyse de l'arrêt (établie par un collègue ; les numéros de considérants ont été vérifiés dans "
              "l'arrêt). Elle fixe le contenu commun des versions française et allemande ; rédigez toutefois vous-même, "
              "avec la terminologie juridique française et non comme une traduction :\n<<<\n" + nb + "\n>>>\n\n"
              "Indiquez les principes juridiques et les arguments décisifs avec leur référence entre parenthèses, "
              "p. ex. (consid. 4.2), en reprenant les numéros de considérants de la fiche.\n\n")
    if anchor:
        p += ("Pour harmoniser le contenu : la version allemande du collègue (mêmes affirmations, mêmes références aux "
              "considérants ; NE PAS traduire mot à mot, mais rédiger comme un juriste romand avec la terminologie "
              "juridique française) :\n<<<\n" + anchor + "\n>>>\n\n")
    if n_words:
        p += (f"Longueur : environ {int(n_words[0] * FR_SCALE * 0.9)} mots, en aucun cas plus de {int(n_words[0] * FR_SCALE)}. Ne reprenez pas chaque point de "
              "la fiche, seulement le point clé et les points décisifs ; faits en deux ou trois phrases.\n")
    p += ("Rédigez maintenant le résumé français de cet arrêt dans le style maison de la Suva. "
          + (f"La phrase finale sur l'issue peut être : « {outcome} » (à adapter au dispositif). " if outcome else "")
          + "Ne donnez que le texte du résumé, sans titre.")
    return p


def analysis_prompt(src: "S.Source", notes_lang: str) -> list[dict]:
    """Step 1: a structured case note (JSON) of the judgement, in the judgement's own language (German for an
    Italian judgement) so that statements stay close to the court's wording. Every principle / application point
    carries a verbatim quote from the judgement; analysis.check_refs locates the quote and fixes the reference."""
    if notes_lang == "fr":
        sys_ = (
            "Vous êtes juriste au service juridique de la Suva (assurance-accidents). Vous préparez la fiche d'analyse "
            "d'un arrêt du Tribunal fédéral, qui servira de base aux résumés internes en allemand et en français. "
            "Lisez l'arrêt en entier et identifiez ce qu'un juriste de la Suva doit en retenir pour la pratique.\n\n"
            "Répondez uniquement par un objet JSON :\n"
            '{"question": "la question juridique tranchée (une phrase)",\n'
            ' "point_cle": "LA règle que le juriste de la Suva doit retenir : ce que le Tribunal fédéral juge et pourquoi, '
            'avec ses conditions, exceptions et distinctions, au plus près de sa formulation (1 à 2 phrases)",\n'
            ' "portee": "tranché pour la première fois | précision de la jurisprudence | confirmation de la jurisprudence | '
            'application au cas d\'espèce",\n'
            ' "faits": "les faits et la procédure en 2 à 4 phrases : personne assurée, événement ou atteinte (tels que '
            'décrits dans l\'arrêt), prestation litigieuse, décision de l\'assureur, décision de l\'instance cantonale, '
            'qui a recouru au Tribunal fédéral",\n'
            ' "principes": [{"texte": "principe juridique rappelé ou posé par le Tribunal fédéral, formulé de manière '
            'générale", "citation": "extrait littéral de l\'arrêt (au plus 40 mots) qui énonce ce principe", '
            '"consid": "numéro du considérant, p. ex. 4.2"}],\n'
            ' "application": [{"texte": "argument décisif du Tribunal fédéral dans le cas d\'espèce", '
            '"citation": "extrait littéral", "consid": "5.1"}],\n'
            ' "issue": "issue devant le Tribunal fédéral selon le dispositif (rejet, admission, renvoi à qui et pour quoi)",\n'
            ' "remarques": "facultatif : question laissée ouverte, précision ou changement de jurisprudence, sinon \\"\\""}\n\n'
            "Choix : retenez ce qui compte pour la pratique de la Suva, c'est-à-dire ce que le Tribunal fédéral tranche, "
            "précise ou clarifie dans les points litigieux de cette affaire, y compris les distinctions qu'il fait et les "
            "seuils concrets qu'il retient ; les formules standard (valeur probante d'une expertise, maxime inquisitoire, "
            "pouvoir d'examen) seulement si elles sont décisives pour l'issue.\n"
            "Exactitude : (1) Uniquement ce que le Tribunal fédéral expose lui-même ; ni les griefs des parties ni les "
            "motifs de la juridiction cantonale comme s'ils étaient ceux du Tribunal fédéral. Si le Tribunal fédéral "
            "examine une constatation cantonale seulement sous l'angle de l'arbitraire, écrivez-le (« la constatation "
            "cantonale selon laquelle … n'est pas arbitraire »). (2) Conditions, négations, exceptions et alinéas des "
            "articles exactement comme dans l'arrêt ; le « texte » ne doit jamais contredire la « citation ». "
            "(3) La « citation » est copiée mot pour mot de l'arrêt, dans le considérant indiqué. (4) Dans les faits, "
            "indiquez exactement qui a décidé quoi (assureur, juridiction cantonale, Tribunal fédéral).\n"
            "Règles : 1 à 3 principes et 1 à 4 éléments d'application, chacun avec le considérant le plus précis qui le "
            "contient (sous-considérant, p. ex. 5.2.1 plutôt que 5). N'utilisez que des numéros de considérants qui "
            "figurent dans l'arrêt. Ignorez la recevabilité, le pouvoir d'examen et les frais, sauf s'ils constituent "
            "la question litigieuse. Pas de noms ni de désignations anonymisées (A.________, Dr B.________) : "
            "désignez les personnes par leur fonction (l'assuré, l'employeur, l'expert, le médecin traitant). N'inventez rien."
        )
        user = "Arrêt :\n<<<\n" + src.text_for_prompt() + "\n>>>\n\nFiche d'analyse JSON :"
    else:
        lang_hint = "" if src.language == "de" else (
            " Das Urteil ist nicht deutsch; formuliere die Analyse auf Deutsch, nah am Wortlaut des Urteils, mit den "
            "deutschen Fachbegriffen und Gesetzesabkürzungen (UVG, UVV, ATSG, IVG, IVV, BGG; nie LAINF, OAINF, LAA, "
            "OAI, RAI, LTF); die «zitat»-Felder bleiben wörtlich in der Sprache des Urteils.")
        sys_ = (
            "Du bist Juristin im Rechtsdienst der Suva (Unfallversicherung) und erstellst die Analyse eines "
            "Bundesgerichtsurteils, die als Grundlage für die interne deutsche und französische Zusammenfassung dient. "
            "Lies das ganze Urteil und halte fest, was eine Suva-Juristin daraus für die Praxis wissen muss." + lang_hint +
            "\n\nAntworte nur mit einem JSON-Objekt:\n"
            '{"rechtsfrage": "die entschiedene Rechtsfrage (ein Satz)",\n'
            ' "kernaussage": "DIE Regel, die eine Suva-Juristin mitnehmen muss: was das Bundesgericht entscheidet und '
            'warum, mit seinen Bedingungen, Ausnahmen und Abgrenzungen, nah an seinem Wortlaut (1 bis 2 Sätze)",\n'
            ' "neuheit": "erstmals entschieden | Präzisierung der Rechtsprechung | Bestätigung der Rechtsprechung | '
            'Anwendung im Einzelfall",\n'
            ' "sachverhalt": "Sachverhalt und Prozessgeschichte in 2 bis 4 Sätzen: versicherte Person, Ereignis bzw. '
            'Gesundheitsschaden (so wie im Urteil beschrieben), streitige Leistung, Entscheid des Versicherers, Entscheid '
            'der Vorinstanz, wer ans Bundesgericht gelangte",\n'
            ' "grundsaetze": [{"text": "vom Bundesgericht dargelegter oder festgelegter Rechtsgrundsatz, allgemein '
            'formuliert", "zitat": "wörtlicher Auszug aus dem Urteil (höchstens 40 Wörter), der diesen Grundsatz '
            'ausspricht", "erwaegung": "Nummer der Erwägung, z. B. 4.2"}],\n'
            ' "anwendung": [{"text": "tragendes Argument des Bundesgerichts im konkreten Fall", "zitat": "wörtlicher '
            'Auszug", "erwaegung": "5.1"}],\n'
            ' "ergebnis": "Ergebnis vor Bundesgericht laut Dispositiv (Abweisung, Gutheissung, Rückweisung an wen und wozu)",\n'
            ' "hinweise": "fakultativ: offen gelassene Frage, Präzisierung oder Änderung der Rechtsprechung, sonst \\"\\""}\n\n'
            "Auswahl: Halte fest, was für die Praxis der Suva zählt, also was das Bundesgericht in den strittigen Punkten "
            "dieses Falls entscheidet, präzisiert oder klarstellt, einschliesslich der Abgrenzungen, die es vornimmt, und "
            "der konkreten Schwellen, die es nennt; Standardformeln (Beweiswert von Gutachten, Untersuchungsgrundsatz, "
            "Kognition) nur, wenn sie für das Ergebnis entscheidend sind.\n"
            "Genauigkeit: (1) Nur was das Bundesgericht selbst ausführt; weder Vorbringen der Parteien noch Erwägungen der "
            "Vorinstanz als Aussagen des Bundesgerichts. Prüft das Bundesgericht eine Feststellung der Vorinstanz nur auf "
            "Willkür, so schreiben («die vorinstanzliche Feststellung, dass …, ist nicht willkürlich»). (2) Bedingungen, "
            "Verneinungen, Ausnahmen und Absätze der Artikel genau wie im Urteil; der «text» darf dem «zitat» nie "
            "widersprechen. (3) Das «zitat» ist wörtlich aus dem Urteil abgeschrieben, aus der angegebenen Erwägung. "
            "(4) Im Sachverhalt genau angeben, wer (Versicherer, Vorinstanz, Bundesgericht) was entschieden hat.\n"
            "Regeln: 1 bis 3 Grundsätze und 1 bis 4 Anwendungspunkte, jeweils mit der genauesten Erwägung, in der die "
            "Aussage steht (Unter-Erwägung, z. B. 5.2.1 statt 5). Nur Erwägungsnummern verwenden, die es im Urteil gibt. "
            "Eintreten, Kognition und Kosten weglassen, ausser sie sind die strittige Frage. Keine Namen und keine "
            "anonymisierten Platzhalter (A.________, Dr. B.________): Personen nach ihrer Funktion bezeichnen (der "
            "Versicherte, die Arbeitgeberin, der Gutachter, der behandelnde Arzt). Nichts erfinden."
        )
        user = "Urteil:\n<<<\n" + src.text_for_prompt() + "\n>>>\n\nAnalyse als JSON:"
    return [{"role": "system", "content": sys_}, {"role": "user", "content": user}]


def notes_block(notes: dict, lang: str) -> str:
    """Render the checked case note for a writer prompt (labels in the writer's language). Verbatim quotes that
    were found in the judgement are shown with their point, so the writer sees the court's own wording."""
    if not notes:
        return ""
    L = {"de": ("Rechtsfrage", "Sachverhalt", "Grundsätze", "Anwendung", "Ergebnis", "Hinweise", "E.",
                "Kernaussage", "Tragweite", "Wortlaut"),
         "fr": ("Question juridique", "Faits", "Principes", "Application", "Issue", "Remarques", "consid.",
                "Point clé", "Portée", "termes de l'arrêt"), }[lang]

    def item(p):
        s = f"- {p['text']}" + (f" ({L[6]} {p['ref']})" if p.get("ref") else "")
        if p.get("voice") == "lower":
            s += (" [ACHTUNG: diese Erwägung gibt die Vorinstanz oder eine Partei wieder, nicht das Bundesgericht — "
                  "nur als deren Auffassung darstellen]" if lang == "de" else
                  " [ATTENTION : ce considérant expose la position de la juridiction cantonale ou d'une partie, non celle "
                  "du Tribunal fédéral — ne la présenter que comme telle]")
        if p.get("quote") and p.get("quote_found"):
            s += f" — {L[9]}: «{p['quote']}»"
        return s
    lines = [f"{L[0]}: {notes.get('question', '')}"]
    if notes.get("key_point"):
        lines.append(f"{L[7]}: {notes['key_point']}")
    if notes.get("novelty"):
        lines.append(f"{L[8]}: {notes['novelty']}")
    lines.append(f"{L[1]}: {notes.get('facts', '')}")
    lines.append(f"{L[2]}:")
    lines += [item(p) for p in notes.get("principles", [])]
    lines.append(f"{L[3]}:")
    lines += [item(p) for p in notes.get("application", [])]
    lines.append(f"{L[4]}: {notes.get('outcome', '')}")
    if notes.get("remarks"):
        lines.append(f"{L[5]}: {notes['remarks']}")
    return "\n".join(lines)


def review_prompt(lang: str, src: "S.Source", draft: str, hints: list[str] | None = None) -> list[dict]:
    """Apertus self-check of a finished draft against the full judgement. Only errors that can be backed by a
    verbatim quote from the judgement are asked for; review.py verifies the quote and the span before applying
    the correction. Returns JSON {"fehler"/"erreurs": [{"zitat", "korrektur", "beleg", "art"}]}."""
    ln = LANG_NAME[lang].get(src.language, src.language)
    if lang == "de":
        sys_ = (
            "Du prüfst als erfahrene Juristin im Rechtsdienst der Suva die Zusammenfassung eines Bundesgerichtsurteils "
            "Satz für Satz am Urteil. Melde nur eindeutige inhaltliche Fehler, die du mit einem wörtlichen Zitat aus dem "
            "Urteil belegen kannst:\n"
            "a) Tatsache falsch oder nicht im Urteil (Ereignis, Diagnose, Körperteil, Beruf, Daten, Beträge, Prozente);\n"
            "b) Partei oder Rolle falsch (welcher Versicherer, Gutachter oder Arzt, wer was entschieden hat, wer Beschwerde führte);\n"
            "c) Rechtssatz oder Begründung falsch wiedergegeben: umgekehrte Bedingung oder Verneinung, Ausnahme als Regel, "
            "falscher Artikel oder Absatz;\n"
            "d) Ausführungen der Vorinstanz oder Vorbringen einer Partei als Aussage des Bundesgerichts dargestellt;\n"
            "e) Aussage, die im Urteil nicht vorkommt (etwa aus einem anderen Fall).\n"
            "Stil, Auswahl, Kürze, fehlende Punkte und Erwägungsnummern sind KEINE Fehler. Im Zweifel nichts melden.\n"
            "Antworte nur mit JSON: {\"fehler\": [{\"art\": \"a|b|c|d|e\", \"zitat\": \"wörtlicher, möglichst kurzer "
            "Ausschnitt aus der Zusammenfassung\", \"korrektur\": \"Ersatz für genau diesen Ausschnitt, auf Deutsch, "
            "im gleichen Stil\", \"beleg\": \"wörtliches Zitat aus dem Urteil (" + ln + ")\"}]} — ohne Fehler: "
            "{\"fehler\": []}")
        user = ("Eckdaten:\n" + S.eckdaten(src, "de") + "\n\nUrteil (" + ln + "):\n<<<\n" + src.text_for_prompt(60_000)
                + "\n>>>\n\nZusammenfassung:\n<<<\n" + draft + "\n>>>")
        if hints:
            user += ("\n\nHinweise der automatischen Prüfung (besonders prüfen, ob vom Urteil gedeckt):\n"
                     + "\n".join(f"- {h}" for h in hints))
    else:
        sys_ = (
            "En tant que juriste expérimentée du service juridique de la Suva, vous vérifiez phrase par phrase le résumé "
            "d'un arrêt du Tribunal fédéral au regard de l'arrêt. Signalez uniquement les erreurs de fond évidentes que "
            "vous pouvez établir par une citation littérale de l'arrêt :\n"
            "a) fait erroné ou absent de l'arrêt (événement, diagnostic, partie du corps, profession, dates, montants, taux) ;\n"
            "b) partie ou rôle erroné (quel assureur, expert ou médecin, qui a décidé quoi, qui a recouru) ;\n"
            "c) règle ou motivation mal restituée : condition ou négation inversée, exception présentée comme règle, "
            "article ou alinéa erroné ;\n"
            "d) motifs de la juridiction cantonale ou griefs d'une partie présentés comme ceux du Tribunal fédéral ;\n"
            "e) affirmation qui ne figure pas dans l'arrêt (p. ex. reprise d'une autre affaire).\n"
            "Le style, la sélection, la concision, les points manquants et les numéros de considérants ne sont PAS des "
            "erreurs. Dans le doute, ne signalez rien.\n"
            "Répondez uniquement en JSON : {\"erreurs\": [{\"art\": \"a|b|c|d|e\", \"zitat\": \"extrait littéral, aussi "
            "court que possible, du résumé\", \"korrektur\": \"remplacement de cet extrait exactement, en français, dans "
            "le même style\", \"beleg\": \"citation littérale de l'arrêt (" + ln + ")\"}]} — sans erreur : {\"erreurs\": []}")
        user = ("Données clés :\n" + S.eckdaten(src, "fr") + "\n\nArrêt (" + ln + ") :\n<<<\n" + src.text_for_prompt(60_000)
                + "\n>>>\n\nRésumé :\n<<<\n" + draft + "\n>>>")
        if hints:
            user += ("\n\nIndications du contrôle automatique (vérifier en particulier si l'arrêt les couvre) :\n"
                     + "\n".join(f"- {h}" for h in hints))
    return [{"role": "system", "content": sys_}, {"role": "user", "content": user}]


def edit_prompt(lang: str, src: "S.Source", draft: str, problems: list[str]) -> list[dict]:
    """Targeted repair: the model returns span edits (JSON) instead of rewriting the text. Short prompt (no
    judgement text), so it is fast and cannot drift away from the draft."""
    cids = ", ".join(sorted(src.consid_ids, key=lambda x: [int(p) for p in x.split(".")])) or "-"
    li = 0 if lang == "de" else 1
    arts = ", ".join(dict.fromkeys(f"{'Art.' if lang == 'de' else 'art.'} {n} {S.LAWS.get(k, (k, k))[li]}"
                                   for n, k in src.articles[:40])) or "-"
    if lang == "de":
        sys_ = ("Du korrigierst als Juristin der Suva gezielt einzelne Stellen einer Urteilszusammenfassung. Ändere nur, "
                "was die genannten Probleme verlangt; alles andere bleibt Wort für Wort gleich. Zum Kürzen oder Streichen "
                "ganze Sätze oder Satzteile mit \"neu\": \"\" entfernen. Anonymisierte Platzhalter "
                "(A.________, Dr. B.________) ersetzt du durch die Funktion der Person (der Versicherte, die Arbeitgeberin, "
                "der Gutachter, der behandelnde Arzt) oder streichst sie, grammatisch korrekt. Antworte nur mit JSON: "
                '{"edits": [{"alt": "exakter Textausschnitt aus der Zusammenfassung", "neu": "Ersatz"}]}')
        user = ("Eckdaten:\n" + S.eckdaten(src, "de") + f"\nErwägungsnummern des Urteils: {cids}\n"
                f"Im Urteil zitierte Artikel: {arts}\n\nZusammenfassung:\n<<<\n{draft}\n>>>\n\nProbleme:\n"
                + "\n".join(f"- {p}" for p in problems))
    else:
        sys_ = ("En tant que juriste de la Suva, vous corrigez ponctuellement certains passages d'un résumé d'arrêt. Ne "
                "modifiez que ce qu'exigent les problèmes indiqués ; tout le reste demeure identique mot pour mot. Pour "
                "raccourcir ou supprimer, retirez des phrases ou des segments entiers avec \"neu\": \"\". Les "
                "désignations anonymisées (A.________, Dr B.________) sont remplacées par la fonction de la personne "
                "(l'assuré, l'employeur, l'expert, le médecin traitant) ou supprimées, de manière grammaticalement correcte. "
                'Répondez uniquement en JSON : {"edits": [{"alt": "extrait exact du résumé", "neu": "remplacement"}]}')
        user = ("Données clés :\n" + S.eckdaten(src, "fr") + f"\nNuméros des considérants de l'arrêt : {cids}\n"
                f"Articles cités dans l'arrêt : {arts}\n\nRésumé :\n<<<\n{draft}\n>>>\n\nProblèmes :\n"
                + "\n".join(f"- {p}" for p in problems))
    return [{"role": "system", "content": sys_}, {"role": "user", "content": user}]


def repair_prompt(lang: str, src: "S.Source", draft: str, problems: list[str]) -> list[dict]:
    if lang == "de":
        sys_ = ("Du bist Juristin im Rechtsdienst der Suva und korrigierst die Zusammenfassung eines Bundesgerichtsurteils. "
                "Behebe ausschliesslich die genannten Probleme anhand des Urteils; Stil, Aufbau und Länge bleiben gleich. "
                "Gib nur den korrigierten Text aus.")
        user = ("Eckdaten:\n" + S.eckdaten(src, "de") + "\n\nUrteil:\n<<<\n" + src.text_for_prompt() + "\n>>>\n\n"
                "Entwurf:\n<<<\n" + draft + "\n>>>\n\nProbleme:\n" + "\n".join(f"- {p}" for p in problems) +
                "\n\nKorrigierte Zusammenfassung:")
    else:
        sys_ = ("Vous êtes juriste au service juridique de la Suva et corrigez le résumé d'un arrêt du Tribunal fédéral. "
                "Corrigez uniquement les problèmes indiqués en vous fondant sur l'arrêt ; le style, la structure et la "
                "longueur restent identiques. Ne donnez que le texte corrigé.")
        user = ("Données clés :\n" + S.eckdaten(src, "fr") + "\n\nArrêt :\n<<<\n" + src.text_for_prompt() + "\n>>>\n\n"
                "Projet :\n<<<\n" + draft + "\n>>>\n\nProblèmes :\n" + "\n".join(f"- {p}" for p in problems) +
                "\n\nRésumé corrigé :")
    return [{"role": "system", "content": sys_}, {"role": "user", "content": user}]
