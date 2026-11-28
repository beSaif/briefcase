// The words in the diagram, one block per language. {n} and {e} are filled with live counts at build time.
// [title, detail, ai?]; the fork splits candidates (Apertus) from the rest (rules).
export const TEXT = {
  en: {
    stages: [
      { title: "Collect", when: "once, before the quarter", steps: [
        ["Federal Supreme Court lists", "bger.ch daily lists, full texts from entscheidsuche.ch"],
        ["Split each ruling", "facts, considerations, operative part"],
        ["{n} rulings", "one release zip, loaded in about 15 seconds"],
        ["Suva's own material", "{e} example briefs, the lists for Q4 2025 and Q1 2026"]] },
      { title: "Rank", when: "every ruling", steps: [
        ["SQLite with full-text search", "one file: var/suva.db"],
        ["12 signals per ruling", "subject area, merits, published in BGE, party"],
        ["Model fitted on Suva's lists", "logistic regression, score 0 to 100, 50 is the cut"],
        { fork: "Candidate?\nabout 6 %", yes: "Apertus states the legal question", no: "Rule-based reason", y: "yes", n: "no" },
        ["Reason in German and French", "with the evidence behind the score"]] },
      { title: "Brief", when: "the top of the list", steps: [
        ["Read the ruling", "parties, insurer, outcome"],
        ["Case note", "each point quoted from the ruling and tied to its consideration", true],
        ["German and French writers", "in parallel, with Suva's examples and terms", true],
        ["Fix-ups", "statutes, dates, closing line"],
        ["Check against the ruling", "considerations, articles, outcome, amounts, dates"],
        ["Repair if needed", "kept only if it has fewer problems", true]] },
      { title: "Review", when: "by the legal service", steps: [
        ["Ruling next to both briefs", "score, reason, cited passages marked"],
        ["Edit, approve, overrule", "every change is logged"],
        ["Export", "CSV or Excel list, HTML in the SharePoint layout"],
        ["Snapshot", "results/*.jsonl: a fresh copy shows everything, even without a model"]] },
    ],
    apertus: ["Apertus v1.5 70B", "one OpenAI-compatible endpoint, every answer cached"],
    legend_ai: "calls Apertus", legend_rule: "rules and code, no model",
    loops_h: "What Briefcase learns\nfrom the legal service",
    loop_rank: "Relevance verdicts become labels in the next ranking fit, counted three times.",
    loop_brief: "Approved briefs become examples for the writers. Edits become lessons they follow.",
  },
  de: {
    stages: [
      { title: "Sammeln", when: "einmal, vor dem Quartal", steps: [
        ["Listen des Bundesgerichts", "Tageslisten von bger.ch, Volltexte von entscheidsuche.ch"],
        ["Jedes Urteil zerlegen", "Sachverhalt, Erwägungen, Dispositiv"],
        ["{n} Urteile", "ein Release-ZIP, in rund 15 Sekunden geladen"],
        ["Material der Suva", "{e} Beispielzusammenfassungen, die Listen für Q4 2025 und Q1 2026"]] },
      { title: "Bewerten", when: "jedes Urteil", steps: [
        ["SQLite mit Volltextsuche", "eine Datei: var/suva.db"],
        ["12 Merkmale pro Urteil", "Rechtsgebiet, Sachentscheid, BGE-Publikation, Partei"],
        ["Modell, trainiert auf den Listen der Suva", "logistische Regression, Score 0 bis 100, Schwelle bei 50"],
        { fork: "Kandidat?\nrund 6 %", yes: "Apertus formuliert die Rechtsfrage", no: "Regelbasierte Begründung", y: "ja", n: "nein" },
        ["Begründung auf Deutsch und Französisch", "mit den Belegen hinter dem Score"]] },
      { title: "Zusammenfassen", when: "die Spitze der Liste", steps: [
        ["Urteil auslesen", "Parteien, Versicherer, Ausgang"],
        ["Fallnotiz", "jeder Punkt wörtlich zitiert und seiner Erwägung zugeordnet", true],
        ["Deutsche und französische Fassung", "parallel, mit Beispielen und Terminologie der Suva", true],
        ["Korrekturen", "Gesetze, Daten, Schlusssatz"],
        ["Abgleich mit dem Urteil", "Erwägungen, Artikel, Ausgang, Beträge, Daten"],
        ["Reparatur bei Bedarf", "wird nur übernommen, wenn sie weniger Fehler hat", true]] },
      { title: "Prüfen", when: "durch den Rechtsdienst", steps: [
        ["Urteil neben beiden Zusammenfassungen", "Score, Begründung, zitierte Stellen markiert"],
        ["Bearbeiten, freigeben, übersteuern", "jede Änderung wird protokolliert"],
        ["Export", "Liste als CSV oder Excel, HTML im SharePoint-Layout"],
        ["Snapshot", "results/*.jsonl: Eine frische Kopie zeigt alles, auch ohne Modell"]] },
    ],
    apertus: ["Apertus v1.5 70B", "ein OpenAI-kompatibler Endpunkt, jede Antwort zwischengespeichert"],
    legend_ai: "ruft Apertus auf", legend_rule: "Regeln und Code, ohne Modell",
    loops_h: "Was Briefcase vom\nRechtsdienst lernt",
    loop_rank: "Relevanzentscheide werden im nächsten Training zu Labels, dreifach gewichtet.",
    loop_brief: "Freigegebene Zusammenfassungen werden zu Beispielen. Änderungen werden zu Lektionen.",
  },
  fr: {
    stages: [
      { title: "Collecter", when: "une fois, avant le trimestre", steps: [
        ["Listes du Tribunal fédéral", "listes quotidiennes de bger.ch, textes intégraux d'entscheidsuche.ch"],
        ["Découper chaque arrêt", "faits, considérants, dispositif"],
        ["{n} arrêts", "une archive de release, chargée en 15 secondes environ"],
        ["Le matériel de la Suva", "{e} résumés d'exemple, les listes du T4 2025 et du T1 2026"]] },
      { title: "Classer", when: "chaque arrêt", steps: [
        ["SQLite avec recherche plein texte", "un fichier : var/suva.db"],
        ["12 indices par arrêt", "domaine, fond, publication ATF, partie"],
        ["Modèle ajusté sur les listes de la Suva", "régression logistique, score de 0 à 100, seuil à 50"],
        { fork: "Candidat ?\nenviron 6 %", yes: "Apertus formule la question juridique", no: "Motif fondé sur des règles", y: "oui", n: "non" },
        ["Motif en allemand et en français", "avec les indices derrière le score"]] },
      { title: "Résumer", when: "le haut de la liste", steps: [
        ["Lire l'arrêt", "parties, assureur, issue"],
        ["Note de cas", "chaque point cité mot pour mot et rattaché à son considérant", true],
        ["Rédaction allemande et française", "en parallèle, avec les exemples et la terminologie de la Suva", true],
        ["Corrections", "lois, dates, phrase finale"],
        ["Contrôle face à l'arrêt", "considérants, articles, issue, montants, dates"],
        ["Réparation si nécessaire", "gardée seulement si elle a moins d'erreurs", true]] },
      { title: "Vérifier", when: "par le service juridique", steps: [
        ["L'arrêt à côté des deux résumés", "score, motif, passages cités surlignés"],
        ["Modifier, approuver, corriger le choix", "chaque changement est journalisé"],
        ["Export", "liste en CSV ou Excel, HTML au format SharePoint"],
        ["Instantané", "results/*.jsonl : une copie neuve montre tout, même sans modèle"]] },
    ],
    apertus: ["Apertus v1.5 70B", "un point d'accès compatible OpenAI, chaque réponse en cache"],
    legend_ai: "appelle Apertus", legend_rule: "règles et code, sans modèle",
    loops_h: "Ce que Briefcase apprend\ndu service juridique",
    loop_rank: "Les avis de pertinence deviennent des étiquettes au prochain ajustement, comptés trois fois.",
    loop_brief: "Les résumés approuvés deviennent des exemples. Les modifications deviennent des leçons.",
  },
};
