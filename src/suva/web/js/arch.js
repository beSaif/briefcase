// Architecture: how Briefcase works, from the Federal Supreme Court's lists to the lawyer and back.
// Four stages; a cognac dot marks each step that calls Apertus, a ring a step done by rules and code.
// Counts come live from /api/meta. The page text lives here (one block per language), not in i18n.js.
import { h, add, icon } from "./util.js";
import { t, getLang, num } from "./i18n.js";
import { S, loadMeta } from "./state.js";

const TEXT = {
  en: {
    lead: "One container, one SQLite file, one Apertus endpoint. Rules read every ruling; Apertus reads only the ones that might matter.",
    model_on: "{m} connected", model_off: "{m} not connected: the app shows the stored scores and briefs",
    legend_ai: "calls Apertus", legend_rule: "rules and code, no model",
    stages: [
      { title: "Collect", when: "once, before the quarter", steps: [
        ["Federal Supreme Court lists", "bger.ch daily lists, full texts from entscheidsuche.ch"],
        ["Split each ruling", "facts, considerations, operative part"],
        ["{n} rulings", "one release zip, loaded in about 15 seconds"],
        ["Suva's own material", "{e} example briefs, the lists for Q4 2025 and Q1 2026"]] },
      { title: "Rank", when: "every ruling", steps: [
        ["SQLite with full-text search", "one file: var/suva.db"],
        { fork: "In the relevance gate? About 5 %: 8C/9C, accident or disability insurance, decided on the merits",
          yes: "Apertus reads it (next steps)", no: "Score 0, with the reason it is outside" },
        ["Legal-point card", "how the court reasoned: refines a rule or only applies settled law; full or arbitrariness review", null, true],
        ["Closest rulings Suva picked", "bge-m3 matches the considerations, German and French alike"],
        ["Compared with Suva's picks", "new aspect, departure or the same rule applied, read against Suva's own summaries", null, true],
        ["Model fitted on Suva's lists", "logistic regression over 11 answers; each quarter checked by a model that never saw it", "validation"],
        ["Reason in German and French", "the factors behind the score, the closest Suva pick, its matching consideration", "inbox"]] },
      { title: "Brief", when: "the top of the list", steps: [
        ["Read the ruling", "parties, insurer, outcome"],
        ["Case note", "each point quoted from the ruling and tied to its consideration", null, true],
        ["German and French writers", "in parallel, with Suva's examples and terms", null, true],
        ["Fix-ups", "statutes, dates, closing line"],
        ["Check against the ruling", "considerations, articles, outcome, amounts, dates"],
        ["Repair if needed", "kept only if it has fewer problems", null, true]] },
      { title: "Review", when: "by the legal service", steps: [
        ["Ruling next to both briefs", "score, reason, cited passages marked", "inbox"],
        ["Edit, approve, overrule", "every change is logged"],
        ["Export", "CSV or Excel list, HTML in the SharePoint layout"],
        ["Snapshot", "results/*.jsonl: a fresh copy shows everything, even without a model"]] },
    ],
    apertus: "Apertus v1.5 70B through one OpenAI-compatible endpoint. Every answer is cached.",
    loops_h: "What Briefcase learns from the legal service",
    loops: [
      ["Relevance verdicts become labels in the next ranking fit, counted three times.", 1],
      ["Approved briefs become examples for the writers.", 2],
      ["Edits become lessons the writers follow.", 2, "log"]],
    to: "back to {s}",
    where_h: "Where it runs", recommended: "Recommended",
    where: [
      ["On Suva's servers", "vLLM serves the open Apertus weights on Suva's own GPUs. Nothing leaves the network."],
      ["Air-gapped", "Container image, model weights and data are brought in once. The same setup runs with no internet."],
      ["Swiss cloud", "The CSCS gateway used at the hackathon, or any container platform in Switzerland with an Apertus endpoint."]],
    where_note: "Only LLM_BASE_URL and LLM_API_KEY change between the three. No code changes.",
    needs_h: "What it needs while running",
    needs: [
      ["Data", "local files: rulings, Suva's examples, the snapshot"],
      ["Model", "one Apertus v1.5 endpoint"],
      ["Interface", "served by the app itself, with no CDN, web fonts or trackers"],
      ["Other services", "none: no external database, queue, search or telemetry"]],
    fallback: "Without the model, Briefcase keeps working: stored scores and briefs, edits, search and exports. Only new model work pauses.",
  },
  de: {
    lead: "Ein Container, eine SQLite-Datei, ein Apertus-Endpunkt. Regeln lesen jedes Urteil; Apertus liest nur jene, die relevant sein könnten.",
    model_on: "{m} verbunden", model_off: "{m} nicht verbunden: Die App zeigt die gespeicherten Scores und Zusammenfassungen",
    legend_ai: "ruft Apertus auf", legend_rule: "Regeln und Code, ohne Modell",
    stages: [
      { title: "Sammeln", when: "einmal, vor dem Quartal", steps: [
        ["Listen des Bundesgerichts", "Tageslisten von bger.ch, Volltexte von entscheidsuche.ch"],
        ["Jedes Urteil zerlegen", "Sachverhalt, Erwägungen, Dispositiv"],
        ["{n} Urteile", "ein Release-ZIP, in rund 15 Sekunden geladen"],
        ["Material der Suva", "{e} Beispielzusammenfassungen, die Listen für Q4 2025 und Q1 2026"]] },
      { title: "Bewerten", when: "jedes Urteil", steps: [
        ["SQLite mit Volltextsuche", "eine Datei: var/suva.db"],
        { fork: "Im Relevanz-Filter? Rund 5 %: 8C/9C, Unfall- oder Invalidenversicherung, in der Sache entschieden",
          yes: "Apertus liest es (nächste Schritte)", no: "Score 0, mit dem Grund, warum es ausserhalb liegt" },
        ["Karteikarte", "wie das Gericht argumentiert: präzisiert eine Regel oder wendet nur Bekanntes an; volle oder Willkürprüfung", null, true],
        ["Nächste Suva-Urteile", "bge-m3 vergleicht die Erwägungen, Deutsch wie Französisch"],
        ["Vergleich mit Suva-Urteilen", "neuer Aspekt, Abweichung oder dieselbe Regel angewendet, gelesen mit den Suva-Zusammenfassungen", null, true],
        ["Modell, trainiert auf den Listen der Suva", "logistische Regression über 11 Antworten; jedes Quartal geprüft von einem Modell, das es nie gesehen hat", "validation"],
        ["Begründung auf Deutsch und Französisch", "die Faktoren hinter dem Score, das nächste Suva-Urteil, die passende Erwägung", "inbox"]] },
      { title: "Zusammenfassen", when: "die Spitze der Liste", steps: [
        ["Urteil auslesen", "Parteien, Versicherer, Ausgang"],
        ["Fallnotiz", "jeder Punkt wörtlich zitiert und seiner Erwägung zugeordnet", null, true],
        ["Deutsche und französische Fassung", "parallel, mit Beispielen und Terminologie der Suva", null, true],
        ["Korrekturen", "Gesetze, Daten, Schlusssatz"],
        ["Abgleich mit dem Urteil", "Erwägungen, Artikel, Ausgang, Beträge, Daten"],
        ["Reparatur bei Bedarf", "wird nur übernommen, wenn sie weniger Fehler hat", null, true]] },
      { title: "Prüfen", when: "durch den Rechtsdienst", steps: [
        ["Urteil neben beiden Zusammenfassungen", "Score, Begründung, zitierte Stellen markiert", "inbox"],
        ["Bearbeiten, freigeben, übersteuern", "jede Änderung wird protokolliert"],
        ["Export", "Liste als CSV oder Excel, HTML im SharePoint-Layout"],
        ["Snapshot", "results/*.jsonl: Eine frische Kopie zeigt alles, auch ohne Modell"]] },
    ],
    apertus: "Apertus v1.5 70B über einen OpenAI-kompatiblen Endpunkt. Jede Antwort wird zwischengespeichert.",
    loops_h: "Was Briefcase vom Rechtsdienst lernt",
    loops: [
      ["Relevanzentscheide werden im nächsten Training zu Labels, dreifach gewichtet.", 1],
      ["Freigegebene Zusammenfassungen werden zu Beispielen für die Fassungen.", 2],
      ["Änderungen werden zu Lektionen, an die sich die Fassungen halten.", 2, "log"]],
    to: "zurück zu {s}",
    where_h: "Wo es läuft", recommended: "Empfohlen",
    where: [
      ["Auf Servern der Suva", "vLLM betreibt die offenen Apertus-Gewichte auf eigenen GPUs. Nichts verlässt das Netz."],
      ["Ohne Internet", "Container-Image, Modellgewichte und Daten werden einmal eingespielt. Dasselbe Setup läuft vollständig offline."],
      ["Schweizer Cloud", "Das CSCS-Gateway des Hackathons oder eine Container-Plattform in der Schweiz mit Apertus-Endpunkt."]],
    where_note: "Zwischen den drei Varianten ändern sich nur LLM_BASE_URL und LLM_API_KEY. Kein Code.",
    needs_h: "Was es im Betrieb braucht",
    needs: [
      ["Daten", "lokale Dateien: Urteile, Beispiele der Suva, der Snapshot"],
      ["Modell", "ein Apertus-v1.5-Endpunkt"],
      ["Oberfläche", "von der App selbst ausgeliefert, ohne CDN, Webfonts oder Tracker"],
      ["Weitere Dienste", "keine: keine externe Datenbank, Queue, Suche oder Telemetrie"]],
    fallback: "Ohne Modell arbeitet Briefcase weiter: gespeicherte Scores und Zusammenfassungen, Bearbeiten, Suche und Export. Nur neue Modellarbeit pausiert.",
  },
  fr: {
    lead: "Un conteneur, un fichier SQLite, un point d'accès Apertus. Des règles lisent chaque arrêt ; Apertus ne lit que ceux qui pourraient compter.",
    model_on: "{m} connecté", model_off: "{m} non connecté : l'app affiche les scores et résumés enregistrés",
    legend_ai: "appelle Apertus", legend_rule: "règles et code, sans modèle",
    stages: [
      { title: "Collecter", when: "une fois, avant le trimestre", steps: [
        ["Listes du Tribunal fédéral", "listes quotidiennes de bger.ch, textes intégraux d'entscheidsuche.ch"],
        ["Découper chaque arrêt", "faits, considérants, dispositif"],
        ["{n} arrêts", "une archive de release, chargée en 15 secondes environ"],
        ["Le matériel de la Suva", "{e} résumés d'exemple, les listes du T4 2025 et du T1 2026"]] },
      { title: "Classer", when: "chaque arrêt", steps: [
        ["SQLite avec recherche plein texte", "un fichier : var/suva.db"],
        { fork: "Dans le filtre de pertinence ? Environ 5 % : 8C/9C, assurance-accidents ou invalidité, jugé sur le fond",
          yes: "Apertus le lit (étapes suivantes)", no: "Score 0, avec la raison de l'exclusion" },
        ["Fiche juridique", "comment le Tribunal raisonne : précise une règle ou applique seulement l'acquis ; plein examen ou arbitraire", null, true],
        ["Arrêts de la Suva les plus proches", "bge-m3 compare les considérants, en allemand comme en français"],
        ["Comparaison avec la Suva", "aspect nouveau, divergence ou même règle appliquée, lue avec les résumés de la Suva", null, true],
        ["Modèle ajusté sur les listes de la Suva", "régression logistique sur 11 réponses ; chaque trimestre vérifié par un modèle qui ne l'a jamais vu", "validation"],
        ["Motif en allemand et en français", "les facteurs derrière le score, l'arrêt Suva le plus proche, son considérant", "inbox"]] },
      { title: "Résumer", when: "le haut de la liste", steps: [
        ["Lire l'arrêt", "parties, assureur, issue"],
        ["Note de cas", "chaque point cité mot pour mot et rattaché à son considérant", null, true],
        ["Rédaction allemande et française", "en parallèle, avec les exemples et la terminologie de la Suva", null, true],
        ["Corrections", "lois, dates, phrase finale"],
        ["Contrôle face à l'arrêt", "considérants, articles, issue, montants, dates"],
        ["Réparation si nécessaire", "gardée seulement si elle a moins d'erreurs", null, true]] },
      { title: "Vérifier", when: "par le service juridique", steps: [
        ["L'arrêt à côté des deux résumés", "score, motif, passages cités surlignés", "inbox"],
        ["Modifier, approuver, corriger le choix", "chaque changement est journalisé"],
        ["Export", "liste en CSV ou Excel, HTML au format SharePoint"],
        ["Instantané", "results/*.jsonl : une copie neuve montre tout, même sans modèle"]] },
    ],
    apertus: "Apertus v1.5 70B via un point d'accès compatible OpenAI. Chaque réponse est mise en cache.",
    loops_h: "Ce que Briefcase apprend du service juridique",
    loops: [
      ["Les avis de pertinence deviennent des étiquettes au prochain ajustement, comptés trois fois.", 1],
      ["Les résumés approuvés deviennent des exemples pour la rédaction.", 2],
      ["Les modifications deviennent des leçons que la rédaction suit.", 2, "log"]],
    to: "retour à {s}",
    where_h: "Où il tourne", recommended: "Recommandé",
    where: [
      ["Sur les serveurs de la Suva", "vLLM sert les poids ouverts d'Apertus sur les GPU de la Suva. Rien ne quitte le réseau."],
      ["Sans internet", "Image du conteneur, poids du modèle et données sont importés une fois. La même installation tourne hors ligne."],
      ["Cloud suisse", "La passerelle CSCS du hackathon, ou une plateforme de conteneurs en Suisse avec un point d'accès Apertus."]],
    where_note: "Entre les trois, seuls LLM_BASE_URL et LLM_API_KEY changent. Aucun code.",
    needs_h: "Ce dont il a besoin en service",
    needs: [
      ["Données", "fichiers locaux : arrêts, exemples de la Suva, l'instantané"],
      ["Modèle", "un point d'accès Apertus v1.5"],
      ["Interface", "servie par l'app elle-même, sans CDN, polices web ni traceurs"],
      ["Autres services", "aucun : pas de base de données, file d'attente, recherche ni télémétrie externes"]],
    fallback: "Sans modèle, Briefcase continue : scores et résumés enregistrés, modifications, recherche et exports. Seul le nouveau travail du modèle s'arrête.",
  },
};

// links from a step to the tab where it can be seen
const GO = { inbox: ["#/", "nav_inbox"], validation: ["#/validation", "nav_validation"], log: ["#/log", "nav_log"] };

const fill = (s, v) => Object.entries(v).reduce((a, [k, x]) => a.split(`{${k}}`).join(x), s);

export function mount(root) {
  const L = TEXT[getLang()] || TEXT.en;
  const status = h("span", { class: "ar-model" });
  const vars = { n: "…", e: "…" };
  const flow = h("div", { class: "ar-flow" });

  function marker(ai) { return h("span", { class: `ar-mk ${ai ? "ai" : ""}`, "aria-hidden": "true" }); }
  function go(k) {
    if (!k) return null;
    const [href, key] = GO[k];
    return h("a", { class: "ar-go", href }, t(key));
  }

  function step(s) {
    if (!Array.isArray(s)) {   // the fork: gated rulings go to Apertus, the rest get the reason they are outside
      return h("li", { class: "ar-step ar-forkstep" }, marker(false),
        h("div", {}, h("b", { text: s.fork }),
          h("div", { class: "ar-fork" },
            h("div", { class: "ar-branch ai" }, marker(true), h("span", { text: s.yes })),
            h("div", { class: "ar-branch" }, marker(false), h("span", { text: s.no })))));
    }
    const [title, detail, link, ai] = s;
    return h("li", { class: `ar-step ${ai ? "is-ai" : ""}` }, marker(ai),
      h("div", {}, h("b", { text: fill(title, vars) }), h("p", { text: fill(detail, vars) }), go(link)));
  }

  function drawFlow() {
    flow.replaceChildren(...L.stages.flatMap((st, i) => [
      i ? h("div", { class: "ar-arrow", "aria-hidden": "true" }, icon("next")) : null,
      h("section", { class: "ar-stage", "aria-labelledby": `ar-s${i}` },
        h("header", { class: "ar-stage-h" },
          h("span", { class: "ar-n", text: String(i + 1) }),
          h("div", {}, h("h3", { id: `ar-s${i}`, text: st.title }), h("p", { text: st.when }))),
        h("ol", { class: "ar-steps" }, st.steps.map(step))),
    ].filter(Boolean)));
  }

  function drawStatus() {
    const m = S.meta;
    if (!m) return;
    vars.n = num(m.counts.decisions); vars.e = num(m.counts.examples);
    const on = m.llm.configured;
    status.className = `ar-model ${on ? "on" : "off"}`;
    status.replaceChildren(h("i", { "aria-hidden": "true" }), fill(on ? L.model_on : L.model_off, { m: m.llm.model }));
    drawFlow();
  }

  drawFlow();
  add(root, h("div", { class: "arch" },
    h("h2", { class: "view-h", text: t("nav_arch") }),
    h("p", { class: "lead ar-lead", text: L.lead }),
    h("div", { class: "ar-meta" }, status,
      h("span", { class: "ar-legend" }, marker(true), L.legend_ai),
      h("span", { class: "ar-legend" }, marker(false), L.legend_rule)),
    flow,
    h("p", { class: "ar-apertus" }, marker(true), L.apertus),
    h("section", { class: "ar-loops" },
      h("h3", {}, icon("refresh"), L.loops_h),
      h("ul", {}, L.loops.map(([text, to, link]) => h("li", {},
        h("span", { text }),
        h("span", { class: "ar-to", text: fill(L.to, { s: L.stages[to].title }) }),
        go(link))))),
    h("div", { class: "ar-two" },
      h("section", { class: "ar-where" },
        h("h3", { text: L.where_h }),
        h("ol", {}, L.where.map(([title, body], i) => h("li", { class: i ? "" : "rec" },
          h("b", {}, title, i ? null : h("span", { class: "tag ar-rec", text: L.recommended })),
          h("p", { text: body })))),
        h("p", { class: "small muted", text: L.where_note })),
      h("section", { class: "ar-needs" },
        h("h3", { text: L.needs_h }),
        h("dl", {}, L.needs.flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: v })])),
        h("p", { class: "small muted", text: L.fallback })))));

  if (S.meta) drawStatus();
  else loadMeta().then(drawStatus).catch(() => {});
}
