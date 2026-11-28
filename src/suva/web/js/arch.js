// Architecture: how Briefcase works, from the Federal Supreme Court's lists to the lawyer and back.
// The diagram is plain HTML in the app's own style: four stage cards, one step per line, Apertus
// steps in cognac. *x* marks a number to highlight; {n} and {e} are the live counts from /api/meta.
import { h, add } from "./util.js";
import { t, getLang, num } from "./i18n.js";
import { S, loadMeta } from "./state.js";

// The diagram. A step is a title, or [title, true] when it calls Apertus; the fork splits the
// rulings inside the relevance gate (Apertus) from the rest (score 0, with the reason).
const STAGES = {
  en: [
    ["Collect", ["Federal Supreme Court lists", "Split each ruling", "*{n}* rulings", "*{e}* Suva example briefs"]],
    ["Rank", ["SQLite with full-text search",
      { q: "In the relevance gate?", pct: "about *5 %*", yes: "Apertus reads it", no: "Score 0, with the reason", y: "yes", n: "no" },
      ["Legal-point card: how the court reasoned", true], "Closest rulings Suva picked", ["Compared with Suva's picks", true],
      "Score *0–100* fitted on Suva's lists", "Reason in German and French"]],
    ["Brief", ["Read the ruling", ["Case note, every point quoted", true], ["German and French writers", true],
      "Fix-ups", "Check against the ruling", ["Repair if needed", true]]],
    ["Review", ["Ruling next to both briefs", "Edit, approve, overrule", "Export to Excel and SharePoint", "Snapshot"]],
  ],
  de: [
    ["Sammeln", ["Listen des Bundesgerichts", "Jedes Urteil zerlegen", "*{n}* Urteile", "*{e}* Beispiele der Suva"]],
    ["Bewerten", ["SQLite mit Volltextsuche",
      { q: "Im Relevanz-Filter?", pct: "rund *5 %*", yes: "Apertus liest es", no: "Score 0, mit dem Grund", y: "ja", n: "nein" },
      ["Karteikarte: wie das Gericht argumentiert", true], "Nächste Suva-Urteile", ["Vergleich mit Suva-Urteilen", true],
      "Score *0–100*, trainiert auf den Listen der Suva", "Begründung auf Deutsch und Französisch"]],
    ["Zusammenfassen", ["Urteil auslesen", ["Fallnotiz, jeder Punkt zitiert", true], ["Deutsche und französische Fassung", true],
      "Korrekturen", "Abgleich mit dem Urteil", ["Reparatur bei Bedarf", true]]],
    ["Prüfen", ["Urteil neben beiden Zusammenfassungen", "Bearbeiten, freigeben, übersteuern", "Export nach Excel und SharePoint", "Snapshot"]],
  ],
  fr: [
    ["Collecter", ["Listes du Tribunal fédéral", "Découper chaque arrêt", "*{n}* arrêts", "*{e}* résumés d'exemple de la Suva"]],
    ["Classer", ["SQLite avec recherche plein texte",
      { q: "Dans le filtre de pertinence ?", pct: "environ *5 %*", yes: "Apertus le lit", no: "Score 0, avec la raison", y: "oui", n: "non" },
      ["Fiche juridique : comment le Tribunal raisonne", true], "Arrêts de la Suva les plus proches", ["Comparaison avec la Suva", true],
      "Score *0–100* ajusté sur les listes de la Suva", "Motif en allemand et en français"]],
    ["Résumer", ["Lire l'arrêt", ["Note de cas, chaque point cité", true], ["Rédaction allemande et française", true],
      "Corrections", "Contrôle face à l'arrêt", ["Réparation si nécessaire", true]]],
    ["Vérifier", ["L'arrêt à côté des deux résumés", "Modifier, approuver, corriger", "Export vers Excel et SharePoint", "Instantané"]],
  ],
};
const LOOPS = {
  en: { brief: "Approved briefs and edits teach the writers", rank: "Relevance verdicts retrain the ranking", ai: "calls Apertus", rule: "rules and code" },
  de: { brief: "Freigaben und Änderungen schulen die Fassungen", rank: "Relevanzentscheide trainieren die Bewertung neu", ai: "ruft Apertus auf", rule: "Regeln und Code" },
  fr: { brief: "Validations et retouches guident la rédaction", rank: "Les avis de pertinence réentraînent le classement", ai: "appelle Apertus", rule: "règles et code" },
};

const TEXT = {
  en: {
    alt: "Diagram: rulings are collected, ranked, briefed and reviewed; Apertus is called only for rulings inside the relevance gate and for writing the briefs; the legal service's verdicts and edits flow back into ranking and briefing.",
    lead: "One container, one SQLite file, one Apertus endpoint. Rules read every ruling; Apertus reads only the ones that might matter.",
    model_on: "{m} connected", model_off: "{m} not connected: the app shows the stored scores and briefs",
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
    alt: "Diagramm: Urteile werden gesammelt, bewertet, zusammengefasst und geprüft; Apertus wird nur für Urteile im Relevanz-Filter und für die Zusammenfassungen aufgerufen; Entscheide und Änderungen des Rechtsdiensts fliessen in Bewertung und Zusammenfassung zurück.",
    lead: "Ein Container, eine SQLite-Datei, ein Apertus-Endpunkt. Regeln lesen jedes Urteil; Apertus liest nur jene, die relevant sein könnten.",
    model_on: "{m} verbunden", model_off: "{m} nicht verbunden: Die App zeigt die gespeicherten Scores und Zusammenfassungen",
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
    alt: "Diagramme : les arrêts sont collectés, classés, résumés et vérifiés ; Apertus n'est appelé que pour les arrêts du filtre de pertinence et la rédaction des résumés ; les avis et modifications du service juridique reviennent dans le classement et la rédaction.",
    lead: "Un conteneur, un fichier SQLite, un point d'accès Apertus. Des règles lisent chaque arrêt ; Apertus ne lit que ceux qui pourraient compter.",
    model_on: "{m} connecté", model_off: "{m} non connecté : l'app affiche les scores et résumés enregistrés",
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

const fill = (s, v) => Object.entries(v).reduce((a, [k, x]) => a.split(`{${k}}`).join(x), s);

// "*12* signals" -> ["", <b>12</b>, " signals"]; the counts fill in once /api/meta answers
function rich(s, counts) {
  return fill(s, counts).split(/\*(.+?)\*/).map((part, i) => (i % 2 ? h("b", { class: "ar-n", text: part }) : part));
}

function diagram(lang, counts) {
  const L = LOOPS[lang];
  const step = (s) => {
    if (s.q) return h("li", { class: "ar-fork" },
      h("div", { class: "ar-q" }, s.q, " ", rich(s.pct, counts)),
      h("div", { class: "ar-branch" },
        h("div", { class: "ar-step ai" }, h("small", { text: s.y }), s.yes),
        h("div", { class: "ar-step" }, h("small", { text: s.n }), s.no)));
    const [title, ai] = Array.isArray(s) ? s : [s, false];
    return h("li", { class: `ar-step${ai ? " ai" : ""}` }, rich(title, counts));
  };
  return h("div", { class: "ar-flow" },
    h("ol", { class: "ar-stages" }, STAGES[lang].map(([title, steps], i) => h("li", { class: "ar-stage" },
      h("h3", {}, h("span", { class: "ar-no", text: i + 1 }), title),
      h("ol", { class: "ar-steps" }, steps.map(step))))),
    h("div", { class: "ar-loops", "aria-label": "feedback" },
      h("p", { class: "ar-loop rank" }, h("span", { text: L.rank })),
      h("p", { class: "ar-loop brief" }, h("span", { text: L.brief }))),
    h("p", { class: "ar-legend" },
      h("span", {}, h("i", { class: "ai" }), L.ai), h("span", {}, h("i", {}), L.rule)));
}

export function mount(root) {
  const lang = TEXT[getLang()] ? getLang() : "en";
  const L = TEXT[lang];
  const status = h("span", { class: "ar-model" });
  const fig = h("figure", { class: "ar-fig", "aria-label": L.alt });

  function drawMeta() {
    const m = S.meta;
    if (!m) return;
    const on = m.llm.configured;
    status.className = `ar-model ${on ? "on" : "off"}`;
    status.replaceChildren(h("i", { "aria-hidden": "true" }), fill(on ? L.model_on : L.model_off, { m: m.llm.model }));
    fig.replaceChildren(diagram(lang, { n: num(m.counts?.decisions), e: num(m.counts?.examples) }));
  }
  fig.append(diagram(lang, { n: "…", e: "…" }));

  add(root, h("div", { class: "arch" },
    h("h2", { class: "view-h", text: t("nav_arch") }),
    h("p", { class: "lead ar-lead", text: L.lead }),
    h("div", { class: "ar-meta" }, status),
    fig,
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

  if (S.meta) drawMeta();
  else loadMeta().then(drawMeta).catch(() => {});
}
