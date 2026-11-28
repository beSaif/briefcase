// Architecture: how Briefcase works, from the Federal Supreme Court's lists to the lawyer and back.
// The diagram is an Excalidraw drawing, one SVG per language, made by design/architecture/make.mjs
// (edit text.mjs or scene.js there and run it again). The text around it lives here, not in i18n.js.
import { h, add } from "./util.js";
import { t, getLang } from "./i18n.js";
import { S, loadMeta } from "./state.js";

const TEXT = {
  en: {
    alt: "Diagram: rulings are collected, ranked, briefed and reviewed; Apertus is called only for candidates and for writing the briefs; the legal service's verdicts and edits flow back into ranking and briefing.",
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
    alt: "Diagramm: Urteile werden gesammelt, bewertet, zusammengefasst und geprüft; Apertus wird nur für Kandidaten und für die Zusammenfassungen aufgerufen; Entscheide und Änderungen des Rechtsdiensts fliessen in Bewertung und Zusammenfassung zurück.",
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
    alt: "Diagramme : les arrêts sont collectés, classés, résumés et vérifiés ; Apertus n'est appelé que pour les candidats et la rédaction des résumés ; les avis et modifications du service juridique reviennent dans le classement et la rédaction.",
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

export function mount(root) {
  const lang = TEXT[getLang()] ? getLang() : "en";
  const L = TEXT[lang];
  const status = h("span", { class: "ar-model" });

  function drawStatus() {
    const m = S.meta;
    if (!m) return;
    const on = m.llm.configured;
    status.className = `ar-model ${on ? "on" : "off"}`;
    status.replaceChildren(h("i", { "aria-hidden": "true" }), fill(on ? L.model_on : L.model_off, { m: m.llm.model }));
  }

  add(root, h("div", { class: "arch" },
    h("h2", { class: "view-h", text: t("nav_arch") }),
    h("p", { class: "lead ar-lead", text: L.lead }),
    h("div", { class: "ar-meta" }, status),
    h("figure", { class: "ar-fig" },
      h("img", { src: `/static/assets/arch/architecture-${lang}.svg`, alt: L.alt, width: 1574, height: 1356, decoding: "async" })),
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
