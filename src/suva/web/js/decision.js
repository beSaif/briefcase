// Decision view: original judgement | German summary | French summary, with relevance and the lawyer's verdict.
import { h, add, clear, icon, api, saveBlob, fmtDate, fmtDateTime, store, wordDiff, diffCounts, dropCase, debounce } from "./util.js";
import { t, getLang, sumLang, num } from "./i18n.js";
import { S, on, activeJobs, startJob, trackJob, refreshJobs, toast, errText, invalidateLists, loadMeta, loadList, defaultPool, prefetchDecision, takePrefetched,
  view, getMethod, setMethod, relevanceAvailable } from "./state.js";
import { scoreBadge, menu } from "./inbox.js";
import { splitInstruction, instructionHint, openIntentDialog } from "./savedlg.js";

// same pattern as suva.summarize.source.REF_RE: "E. 4.3.2 und 4.3.3", "consid. 5.1 et 5.2"
const CITE_RE = /\b(E\.|Erw\.|Erwägung(?:en)?|consid\.|considérants?|consid(?:érant)?s?)\s*(\d{1,2}(?:\.\d{1,2}){0,4}[a-z]?(?:\s*(?:,|und|et|bis|à|-|–|sowie|ainsi que)\s*\d{1,2}(?:\.\d{1,2}){0,4}[a-z]?)*)/g;
// ...unless the reference belongs to another cited decision: "BGE 145 V 57 E. 4.2", "arrêt 8C_1/2024 consid. 3"
const OTHER_DECISION_RE = /(BGE|ATF|DTF)\s+\d+\s+[IV]+\s+\d+\s*$|\d+[A-Z]_\d+\/\d{4}[^()]{0,25}$/;

// main.js waits for ready() before animating onto this page, so it lands on the ruling, not "Loading…"
export const waitsForReady = true;

export function mount(root, params, ready = () => {}) {
  const gen = S.gen;
  const alive = () => gen === S.gen;
  const id = params.id;
  let data = null;
  const offs = [];
  const editing = { de: null, fr: null };   // {title, text} while a summary is being edited
  const checking = { de: null, fr: null };  // id of the passage-check job started by the last save
  const mode = { de: "ai", fr: "ai" };       // 'ai' | 'suva' | 'diff'
  const cols = { j: true, de: true, fr: true, ...(store("cols") || {}) };
  let tab = params.tab === "fr" || params.tab === "de" ? params.tab : sumLang();   // summary language shown
  let findTerm = "";
  let original = null;     // the ruling as bger.ch lays it out (paragraphs of text runs), or null: text view
  let cited = [];          // passages the shown summary cites, in reading order: {n, raw, els}
  let active = null;       // the passage marked strongest, scrolled to
  const scanFor = { de: false, fr: false };   // an edit of this language was saved here and is being / was scanned
  let lessonsBusy = false;

  root.append(h("div", { class: "muted pad", text: t("loading") }));

  async function fetchData() { return api(`/api/decisions/${encodeURIComponent(id)}`); }
  // rulings never change once crawled: the page only arrives once per visit, next to the decision
  async function fetchOriginal() {
    try { return (await api(`/api/decisions/${encodeURIComponent(id)}/original`)).paras; } catch (_) { return null; }
  }

  async function load() {
    try {
      const pre = takePrefetched(id);
      [data, original] = await Promise.all(pre ? [pre.data, pre.original] : [fetchData(), fetchOriginal()]);
    } catch (e) {
      if (alive()) add(clear(root), h("div", { class: "empty err" }, e && e.status === 404 ? t("ruling_missing") : errText(e), " ", h("a", { href: "#/", text: t("back") })));
      ready();
      return;
    }
    if (!alive()) return;
    if (!(S.order.ids || []).includes(id)) await fallbackOrder();
    if (!alive()) return;
    render();
    ready();
    const at = (S.order.ids || []).indexOf(id);   // J / Next is the likely next step
    if (at >= 0) prefetchDecision(S.order.ids[at + 1]);
  }

  // opened from a link (search, log, bookmark): page through the decision's period, ranked by score
  async function fallbackOrder() {
    const pool = data.pools.includes(defaultPool()) ? defaultPool() : data.pools[0];
    if (!pool) return;
    try {
      const l = await loadList(pool);
      const ids = [...l.items].sort((a, b) => (b.score ?? -1) - (a.score ?? -1) || (b.decision_date || "").localeCompare(a.decision_date || "")).map((r) => r.id);
      const route = pool === defaultPool() ? "#/" : "#/?pool=" + encodeURIComponent(pool);
      S.order = { ids, route, label: pool };
    } catch (_) { /* no paging then */ }
  }

  // ---------------------------------------------------------------- layout
  const els = {};
  function render() {
    const d = data.decision;
    document.title = `${d.case_number} · Briefcase`;
    clear(root);
    els.top = topBar(d);
    els.rel = h("section", { class: "dec-hero" });
    els.tabs = h("div", { class: "lang-tabs", role: "tablist", "aria-label": t("language") });
    els.de = h("div", { class: "pane-sum", id: "pane-de", lang: "de", role: "tabpanel" });
    els.fr = h("div", { class: "pane-sum", id: "pane-fr", lang: "fr", role: "tabpanel" });
    els.sumCard = h("section", { class: "sum-card" },
      h("div", { class: "sum-card-head" }, h("h2", { text: t("summary_h") }), els.tabs), els.de, els.fr);
    els.j = h("div", { class: "pane-j" });
    els.aside = h("aside", { class: "src-panel", "aria-labelledby": "src-h" },
      h("div", { class: "src-head" }, h("h2", { id: "src-h", text: t("from_ruling") }), els.citeSlot = h("div", { class: "cite-slot" }), h("span", { class: "grow" }),
        d.url ? h("a", { class: "src-ext", href: d.url, target: "_blank", rel: "noopener noreferrer", title: t("open_bger"), "aria-label": t("open_bger") },
          "bger.ch", icon("ext", "ic tiny")) : null),
      els.j);
    els.actions = h("div", { class: "action-bar" });
    add(root, els.top, els.rel, h("div", { class: "dec-grid" }, els.sumCard, els.aside), els.actions);
    renderRelevance();
    renderJudgement();
    renderSummary("de"); renderSummary("fr");
    layout();
    renderActions();
  }

  function layout() {
    els.de.hidden = tab !== "de"; els.fr.hidden = tab !== "fr";
    clear(els.tabs);
    for (const k of ["de", "fr"]) {
      const st = data.summaries[k] ? data.summaries[k].status : null;
      els.tabs.append(h("button", { type: "button", role: "tab", class: `tab-btn ${tab === k ? "on" : ""}`, "aria-selected": String(tab === k),
        title: st ? t("status_" + st) : t("sum_missing"),
        onclick: () => { if (tab === k) return; tab = k; layout(); renderActions(); markCited(); } },
        t(k === "de" ? "lang_de" : "lang_fr")));
    }
  }

  function renderActions() {
    const box = clear(els.actions);
    const sd = data.summaries.de, sf = data.summaries.fr;
    const both = !!(sd && sf);
    const allOk = both && sd.status === "approved" && sf.status === "approved";
    add(box,
      allOk
        ? h("a", { class: "btn-pill primary big", href: `#/done?id=${encodeURIComponent(id)}` }, icon("check"), t("approved_msg"))
        : h("button", { type: "button", class: "btn-pill primary big", disabled: !both, onclick: approveBoth }, t("approve_both")),
      h("button", { type: "button", class: `btn-pill ghost big ${data.override && data.override.relevant === 0 ? "on" : ""}`, text: t("not_important"),
        onclick: () => els.setVerdict && els.setVerdict(data.override && data.override.relevant === 0 ? null : false) }),
      h("span", { class: "grow" }),
      h("span", { class: "muted", text: t("both_go") }));
  }

  async function approveBoth() {
    if (dirty()) { toast(t("leave_confirm"), "err"); return; }
    try {
      for (const l of ["de", "fr"]) {
        const s = data.summaries[l];
        if (s && s.status !== "approved") {
          data.summaries[l] = await api(`/api/decisions/${encodeURIComponent(id)}/summaries/${l}/status`, { method: "POST", body: { status: "approved" } });
        }
      }
      invalidateLists(); loadMeta().catch(() => {});
      if (!alive()) return;
      S.leaveGuard = null;
      location.hash = `#/done?id=${encodeURIComponent(id)}`;
    } catch (e) { toast(errText(e), "err"); }
  }

  // ---------------------------------------------------------------- top bar
  function topBar(d) {
    const ids = S.order.ids || [];
    const i = ids.indexOf(id);
    // els.pos moves on at once, so J pressed again while the page changes goes one further, not to the same ruling
    const go = (j) => { if (j >= 0 && j < ids.length && confirmLeave()) { S.leaveGuard = null; els.pos = j; location.hash = `#/d/${encodeURIComponent(ids[j])}`; } };
    els.go = go; els.pos = i;
    const nav = i >= 0 ? h("div", { class: "prevnext" },
      h("button", { type: "button", class: "icon-btn", title: t("prev") + " (K)", "aria-label": t("prev"), disabled: i <= 0, onclick: () => go(i - 1) }, icon("prev")),
      h("span", { class: "muted small nowrap", text: t("pos", { i: i + 1, n: ids.length }) }),
      h("button", { type: "button", class: "icon-btn", title: t("next") + " (J)", "aria-label": t("next"), disabled: i >= ids.length - 1, onclick: () => go(i + 1) }, icon("next"))) : null;
    return h("header", { class: "dec-top" },
      h("a", { class: "back-link", href: S.order.route || "#/", onclick: (e) => { if (!confirmLeave()) e.preventDefault(); else S.leaveGuard = null; } }, icon("back"), h("span", { text: t("back") })),
      h("div", { class: "grow" }),
      exportMenu(d), nav,
      data.same_case && data.same_case.length ? h("div", { class: "small muted same-case" }, data.same_case.map((o) =>
        h("a", { href: `#/d/${encodeURIComponent(o.id)}`, text: t("other_decision", { d: fmtDate(o.decision_date) }) }))) : null);
  }

  function exportMenu(d) {
    if (!Object.keys(data.summaries).length) return null;
    const author = h("input", { type: "text", value: store("author") || "", placeholder: "Muster Anna (MUA), Rechtsanwältin",
      onchange: () => store("author", author.value) });
    const panel = h("div", { class: "menu-panel wide", hidden: true },
      h("label", { class: "field" }, h("span", { class: "small muted", text: t("export_author") }), author),
      h("button", { type: "button", onclick: () => doExport("download") }, icon("download"), t("export_html")),
      h("button", { type: "button", onclick: () => doExport("preview") }, icon("eye"), t("export_preview")),
      h("button", { type: "button", onclick: () => doExport("copy") }, icon("copy"), t("export_copy")));
    const btn = h("button", { type: "button", class: "btn", "aria-haspopup": "true", onclick: (e) => { e.stopPropagation(); panel.hidden = !panel.hidden; } },
      icon("download"), h("span", { class: "btn-label", text: t("export") }), icon("down", "ic tiny"));
    const close = (e) => { if (!panel.isConnected) { document.removeEventListener("click", close); return; } if (!panel.contains(e.target) && !btn.contains(e.target)) panel.hidden = true; };
    document.addEventListener("click", close);
    async function doExport(how) {
      store("author", author.value);
      const url = `/api/export/summary/${encodeURIComponent(id)}.html?author=${encodeURIComponent(author.value)}`;
      try {
        if (how === "download") saveBlob(await api(url, { blob: true }));
        else if (how === "preview") window.open(url + "&inline=1", "_blank", "noopener");
        else {
          const r = await fetch(url + "&inline=1"); const html = await r.text();
          const body = html.replace(/^[\s\S]*<body>/, "").replace(/<\/body>[\s\S]*$/, "");
          const doc = new DOMParser().parseFromString(html, "text/html");
          const plain = [...doc.body.querySelectorAll("h1, h2, p")].map((e) => e.textContent.trim()).join("\n\n");
          if (window.ClipboardItem && navigator.clipboard && navigator.clipboard.write) {
            await navigator.clipboard.write([new ClipboardItem({
              "text/html": new Blob([body], { type: "text/html" }), "text/plain": new Blob([plain], { type: "text/plain" }) })]);
          } else await navigator.clipboard.writeText(plain);
          toast(t("copied"), "ok");
        }
      } catch (e) { toast(errText(e), "err"); }
      panel.hidden = true;
    }
    return h("div", { class: "menu", onkeydown: (e) => { if (e.key === "Escape" && !panel.hidden) { e.stopPropagation(); panel.hidden = true; btn.focus(); } } }, btn, panel);
  }

  // ---------------------------------------------------------------- relevance + verdict
  // the Briefcase triage | relevance pack toggle, beside the importance pill
  function methodToggle() {
    if (!relevanceAvailable()) return null;
    return h("div", { class: "seg mini method-seg", role: "group", "aria-label": t("method") }, ["triage", "relevance"].map((m) =>
      h("button", { type: "button", class: `seg-btn ${getMethod() === m ? "on" : ""}`, "aria-pressed": getMethod() === m ? "true" : "false",
        title: t(`method_${m}_tip`), onclick: () => { if (getMethod() !== m) setMethod(m); } }, t(`method_${m}`))));
  }

  // relevance pack: the legal-point card (how the court reasoned) and the grounded judge (vs Suva's own picks)
  function renderRelevancePack(heroFacts) {
    const rel = data.relevance, ov = data.override, d = data.decision;
    const v = view({ rel_score: rel ? rel.score : null, rel_band: rel ? rel.band : null, override: ov ? (ov.relevant ? 1 : 0) : null,
      rel_verdict: rel && rel.verdict, rel_court_action: rel && rel.court_action }, "relevance");
    const band = v.band === "outside" ? "none" : v.band;
    const heroHead = h("div", { class: "hero-head" },
      h("p", { class: "hero-meta" }, h("span", { class: "case", text: d.case_number }), h("span", { text: " · " + heroFacts.join(" · ") })),
      h("h1", { class: "hero-title", text: d.title || d.subject_area || d.case_number }),
      h("div", { class: "hero-pills" },
        h("span", { class: `imp-pill band-${band}` }, rel ? `${t("band_long_" + band)} · ${scoreTxt(v.score)}` : t("rel_outside")),
        methodToggle()));
    const why = h("div", { class: "rel-why open" }, h("div", { class: "lbl" }, t("why_short"), h("span", { class: "rel-tags" }, t("method_relevance"))));
    if (!rel) {
      why.append(h("p", { class: "muted expl", text: t("rel_outside_hint") }));
      add(clear(els.rel), heroHead, h("div", { class: "hero-body" }, why));
      return;
    }
    const chip = (text, w) => text ? h("span", { class: `chip ${w > 0 ? "pos" : w < 0 ? "neg" : ""}` },
      w ? h("i", { class: "chip-dir", text: w > 0 ? "▲" : "▼" }) : null, h("span", { text })) : null;
    const caW = { interpret: 1, refine: 1, extend: 1, depart: 1, apply_to_facts: -1, arbitrariness_only: -1 }[rel.court_action] || 0;
    const vdW = { new_aspect: 1, departure: 1, applied: -1, different_issue: -1 }[rel.verdict] || 0;
    const chips = h("div", { class: "chips", "aria-label": t("evidence") },
      chip(rel.court_action && t("ca_" + rel.court_action), caW),
      chip(rel.standard_of_review && t("sr_" + rel.standard_of_review), rel.standard_of_review === "full" ? 1 : 0),
      chip(rel.verdict && t("vd_" + rel.verdict), vdW));
    const line = (label, text) => text && text !== "NONE" ? h("p", { class: "expl rel-line" }, h("b", { text: label + ": " }), text) : null;
    const consN = rel.query_passage ? String(rel.query_passage).replace(/^E\.\s*/, "") : null;
    const pick = rel.closest_pick ? h("p", { class: "small rel-pick" },
      rel.closest_pick_id ? h("a", { href: `#/d/${encodeURIComponent(rel.closest_pick_id)}`, text: t("rel_closest", { c: rel.closest_pick }) })
        : h("span", { text: t("rel_closest", { c: rel.closest_pick }) }),
      consN ? h("button", { type: "button", class: "link-btn small rel-mark", title: t("rel_match_tip", { c: rel.closest_pick }),
        onclick: () => markMatch(consN) }, " · ", t("rel_match", { n: rel.query_passage })) : null) : null;
    add(why, rel.judge_reason ? h("p", { class: "expl", text: rel.judge_reason }) : null, chips,
      line(t("rel_legal_q"), rel.legal_question), line(t("rel_rule"), rel.rule_stated), pick,
      /held out/.test(rel.model || "") ? h("p", { class: "small muted", text: t("rel_held_out") }) : null);
    const hist = historyBox();
    if (hist) why.append(h("div", { class: "row small muted rel-hist" }, h("div", { class: "grow" }), hist));
    add(clear(els.rel), heroHead, h("div", { class: "hero-body" }, why));
  }

  function renderRelevance() {
    const tr = data.triage, ov = data.override, lang = getLang();
    const box = clear(els.rel);
    const scoreJob = activeJobs(id).find((j) => j.kind === "score");
    const d = data.decision;
    const langName = { de: "Deutsch", fr: "Français", it: "Italiano" }[d.language] || (d.language || "").toUpperCase();
    const facts = [d.decision_date ? t("decided", { d: fmtDate(d.decision_date) }) : null,
      d.published_date ? t("published", { d: fmtDate(d.published_date) }) : null, langName, d.division || d.chamber].filter(Boolean);
    // "Not important" in the action bar is the only verdict control; it keeps any note saved earlier
    const setVerdict = async (rel) => {
      try {
        const r = await api(`/api/decisions/${encodeURIComponent(id)}/override`, { method: "PUT", body: { relevant: rel, note: ov ? ov.note || "" : "" } });
        data.override = r.override;
        invalidateLists(); toast(rel === false ? t("marked_irr") : t("verdict_saved"), "ok"); await refreshHistory();
        if (els.actions) renderActions();
      } catch (e) { toast(errText(e), "err"); }
    };
    els.setVerdict = setVerdict;
    if (getMethod() === "relevance") { renderRelevancePack(facts); return; }
    const band = tr ? (tr.band || "low") : "none";
    const heroHead = h("div", { class: "hero-head" },
      h("p", { class: "hero-meta" }, h("span", { class: "case", text: d.case_number }), h("span", { text: " · " + facts.join(" · ") })),
      h("h1", { class: "hero-title", text: d.title || d.subject_area || d.case_number }),
      h("div", { class: "hero-pills" },
        tr ? h("span", { class: `imp-pill band-${band}` }, `${t("band_long_" + band)} · ${scoreTxt(tr.score)}`)
          : h("span", { class: `imp-pill band-${band}` }, t("not_scored")),
        tr ? h("button", { type: "button", class: "link-btn how-btn", "aria-haspopup": "dialog", onclick: openHow }, t("how_link")) : null,
        methodToggle()));

    const expl = tr ? dropCase(tr["explanation_" + lang] || tr.explanation_de || tr.explanation_fr || "", d.case_number) : "";
    const sigs = (tr && Array.isArray(tr.signals)) ? tr.signals.filter((s) => s.key !== "override") : [];
    const tags = [
      data.labels.length ? h("span", { class: "tag tag-lab", title: t("tag_labelled_tip"), text: `${t("tag_labelled")} ${data.labels.map((l) => l.quarter).join(", ")}` }) : null,
      data.example ? h("span", { class: "tag tag-ex", title: t("tag_example_tip"), text: t("tag_example") }) : null,
      data.decision.starred ? h("span", { class: "tag tag-star", title: t("tag_star_tip"), text: t("tag_star") }) : null,
      data.decision.source === "manual" ? h("span", { class: "tag", text: t("tag_manual") }) : null,
    ].filter(Boolean);
    // the triage explanation can run to a paragraph and a dozen evidence chips: show the gist
    // (first lines + strongest chips) and let the lawyer expand it, so the texts keep the space
    const open = !!store("relOpen");
    const CHIPS = 6;
    const long = sigs.length > CHIPS || expl.length > 260;
    const shown = open ? sigs : sigs.slice(0, CHIPS);
    const why = h("div", { class: `rel-why ${open ? "open" : ""}` },
      h("div", { class: "lbl" }, t("why_short"), tags.length ? h("span", { class: "rel-tags" }, tags) : null,
        h("span", { class: "grow" }),
        scoreJob ? h("span", { class: "pill st-running" }, h("i", { class: "spin" }), t("job_score") + " · " + t("job_" + scoreJob.status))
          : moduleOk("score") ? h("button", { type: "button", class: "link-btn small rescore", onclick: () => runJob("score", !!tr) },
            icon("refresh", "ic tiny"), tr ? t("rescore") : t("score_now")) : null),
      expl ? h("p", { class: "expl", text: expl, title: open ? null : expl }) : h("p", { class: "muted expl", text: tr ? "" : t("not_scored_hint") }),
      h("div", { class: "chips", "aria-label": t("evidence") }, shown.map(signalChip),
        long ? h("button", { type: "button", class: "link-btn small", "aria-expanded": String(open),
          onclick: () => { store("relOpen", !open); renderRelevance(); } },
          open ? t("show_less") : (sigs.length > CHIPS ? t("show_more_n", { n: sigs.length - CHIPS }) : t("show_more"))) : null));

    const hist = historyBox();
    if (hist) why.append(h("div", { class: "row small muted rel-hist" }, h("div", { class: "grow" }), hist));
    add(box, heroHead, h("div", { class: "hero-body" }, why));
  }

  // ---------------------------------------------------------------- how the score was computed (popup)
  // The server recomputes the score from the fitted model, factor by factor, checks it against the stored row
  // and adds the held-out track record of similar scores. The popup shows the gist; "Show the math" has the rest.
  let how = null, howKey = null;
  const scoreTxt = (s) => (s < 1 ? "<1" : String(Math.round(s)));
  const sgn = (x, d = 2) => (x < 0 ? "−" : "+") + Math.abs(x).toFixed(d);
  const par = (x, d = 2) => (x < 0 ? `(−${Math.abs(x).toFixed(d)})` : x.toFixed(d));

  async function loadHow() {
    const tr = data.triage;
    const key = `${tr.model}|${tr.score}|${data.override ? data.override.relevant : ""}`;
    if (howKey === key && how) return how;
    howKey = key;
    try { how = await api(`/api/decisions/${encodeURIComponent(id)}/score-breakdown`); }
    catch (e) { how = { available: false, reason: "error", err: errText(e) }; }
    return how;
  }

  function openHow() {
    const tr = data.triage;
    if (!tr) return;
    const body = h("div", { class: "how-body" }, h("p", { class: "muted", text: t("loading") }));
    const dlg = h("dialog", { class: "how-dlg", "aria-labelledby": "how-title" },
      h("div", { class: "how-top" },
        h("h2", { id: "how-title", text: t("how_title", { s: scoreTxt(tr.score) }) }),
        h("button", { type: "button", class: "how-x", "aria-label": t("how_close"), onclick: () => dlg.close() }, icon("x", "ic"))),
      body);
    const onHash = () => dlg.close();
    dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });   // click on the backdrop
    dlg.addEventListener("close", () => { window.removeEventListener("hashchange", onHash); dlg.remove(); });
    window.addEventListener("hashchange", onHash);
    document.body.append(dlg);
    dlg.showModal();
    loadHow().then((b) => { if (dlg.isConnected) body.replaceChildren(...howContent(b, tr.score)); });
  }

  // a factor as a reason: "Long reasoning (35,737 characters)", "Accident insurance (UVG)", "Invalidity insurance: no"
  function reason(f) {
    if (f.key === "log_chars") return t(f.weight >= 0 ? "how_long" : "how_short", { n: num(f.chars) });
    return f.value ? t("f_" + f.key) : t("how_absent", { x: t("f_" + f.key) });
  }

  function howContent(b, score) {
    const out = [];
    const tk = b.track_record;
    const cur = tk && tk.n ? tk.bins.find((x) => score >= x.lo && (score < x.hi || x.hi >= 100)) : null;
    out.push(h("p", { class: "how-lead", text: t("how_means_txt") }));
    if (cur && cur.n) out.push(h("p", { class: "how-track" }, h("b", { text: `${num(cur.listed)} / ${num(cur.n)}` }),
      h("span", { text: t("how_track", { r: `${cur.lo}–${cur.hi}`, p: Math.round((100 * cur.listed) / cur.n) }) })));
    if (!b.available) {
      out.push(h("p", { class: "muted", text: t("how_na_" + b.reason) + (b.err ? ` (${b.err})` : "") }));
      return out;
    }
    // who set the score: Apertus' decision, the rules (not read, estimate capped), or the estimate as a fallback
    if (b.decided_by) out.push(h("p", { class: "how-note", text: b.decided_by === "apertus"
      ? t("how_apertus", { s: scoreTxt(b.apertus), e: scoreTxt(b.estimate) })
      : t(b.decided_by === "rules" ? "how_rules" : "how_fallback") }));
    if (b.override) out.push(h("p", { class: "how-note", text: t("how_pinned", { s: scoreTxt(b.score), m: scoreTxt(b.model_score) }) }));
    // the gist: the factors that really moved it, as plain reasons
    const strong = b.factors.filter((f) => Math.abs(f.weight) >= 0.3);
    const max = Math.max(...strong.map((f) => Math.abs(f.weight)), 0.5);
    const list = (title, fs) => fs.length ? h("div", { class: "how-group" }, h("div", { class: "lbl", text: title }),
      h("ul", { class: "how-reasons" }, fs.map((f) => h("li", {},
        h("span", { text: reason(f) }),
        h("span", { class: `how-bar ${f.weight >= 0 ? "up" : "down"}`, title: sgn(f.weight) },
          h("i", { style: `width:${Math.max(4, (100 * Math.abs(f.weight)) / max)}%` })))))) : null;
    const up = list(t("how_up"), strong.filter((f) => f.weight > 0));
    const down = list(t("how_down"), strong.filter((f) => f.weight < 0));
    if (up || down) out.push(up, down);
    else out.push(h("p", { class: "muted", text: t("how_nothing") }));
    out.push(howMath(b, tk, cur));
    return out.filter(Boolean);
  }

  function howMath(b, tk, cur) {
    const sum = b.logit - b.intercept;
    const row = (label, thisV, typV, w, cls = "") => h("tr", { class: cls },
      h("th", { scope: "row", text: label }), h("td", { text: thisV }), h("td", { class: "muted", text: typV }),
      h("td", { class: "how-w", text: w == null ? "" : sgn(w) }));
    const valueOf = (f) => f.key === "log_chars" ? t("how_chars", { n: num(f.chars) }) : f.value ? t("how_yes") : t("how_no");
    const typOf = (f) => f.key === "log_chars" ? t("how_chars", { n: num(f.typical_chars) }) : t("how_typ_pct", { p: Math.round(f.typical * 100) });
    const m = b.model;
    const q = (m.quarters || []).join(" + ");
    const det = h("details", { class: "how-math" }, h("summary", {}, t("how_math")),
      h("p", { class: "how-small", text: t("how_sum_txt") }),
      h("table", { class: "how-table" },
        h("thead", {}, h("tr", {}, [t("how_c_factor"), t("how_c_this"), t("how_c_typ"), t("how_c_w")].map((x, i) => h("th", { class: i === 3 ? "how-w" : null, text: x })))),
        h("tbody", {},
          row(t("how_start"), t("how_score", { s: scoreTxt(b.start_score) }), "", null, "how-edge"),
          b.factors.map((f) => row(t("f_" + f.key), valueOf(f), typOf(f), f.weight)),
          row(t("how_end"), t("how_score", { s: scoreTxt(b.estimate) }), "", sum, "how-edge"))),
      h("p", { class: "how-formula", title: t("how_formula_tip") },
        `estimate = 100 / (1 + e^−(${b.intercept.toFixed(2)} ${sgn(sum).replace(/^([+−])/, "$1 ")})) = ${b.estimate.toFixed(2)}`),
      h("p", { class: `how-check ${b.matches ? "ok" : "warn"}` }, icon(b.matches ? "check" : "x", "ic tiny"),
        h("span", { text: !(b.override || b.matches) ? t("how_mismatch") : b.decided_by === "apertus"
          ? t("how_check_apertus", { s: scoreTxt(b.apertus), e: b.estimate.toFixed(2) })
          : t("how_check", { s: b.model_score.toFixed(2) }) })),
      tk && tk.n ? h("div", { class: "how-sub" }, h("div", { class: "lbl", text: t("how_record") }),
        h("table", { class: "how-table" },
          h("thead", {}, h("tr", {}, [t("how_c_score"), t("how_c_rulings"), t("how_c_listed")].map((x) => h("th", { text: x })))),
          h("tbody", {}, tk.bins.slice().reverse().map((x) => h("tr", { class: x === cur ? "cur" : "" },
            h("th", { scope: "row", text: `${x.lo}–${x.hi}` }), h("td", { text: num(x.n) }),
            h("td", { text: x.n ? `${num(x.listed)} (${Math.round((100 * x.listed) / x.n)}%)` : "–" }))))),
        h("p", { class: "how-small", text: t("how_track_note", { q: tk.quarters.join(" + "), k: num(tk.high.listed), n: num(tk.listed) })
          + " " + (tk.below_medium_listed ? t("how_track_low", { m: num(tk.below_medium_listed) }) : t("how_track_low0")) })) : null,
      h("div", { class: "how-sub" }, h("div", { class: "lbl", text: t("how_model") }),
        h("p", { class: "how-small", text: [t("how_model_txt", { n: num(m.n), k: num(m.n_pos), q, d: fmtDate(m.created) }),
          m.q3_examples ? t("how_model_q3", { e: num(m.q3_examples) }) : "", t("how_model_" + m.key, { q }), t("how_llm")].filter(Boolean).join(" ") }),
        h("p", { class: "how-small mono muted", text: `${m.version} · ${m.signature}` }),
        h("a", { class: "link-btn", href: "#/validation" }, t("how_validation"), icon("next", "ic tiny"))));
    return det;
  }

  function signalChip(s) {
    const label = s["label_" + getLang()] || s.label_de || s.label_fr || s.key || "";
    const w = typeof s.weight === "number" ? s.weight : null;
    const val = s.value;
    const findable = s.key === "article" || (typeof val === "string" && val.length >= 3 && val.length < 120);
    const needle = typeof val === "string" ? val : label.replace(/\s*\(\d+×?\)\s*$/, "");
    return h(findable ? "button" : "span", { type: findable ? "button" : null,
      class: `chip ${w == null ? "" : w > 0 ? "pos" : w < 0 ? "neg" : ""}`,
      title: findable ? t("find_in_text", { q: needle }) : (w != null ? t("weight_tip", { w: (w > 0 ? "+" : "") + w }) : null),
      onclick: findable ? () => find(needle) : null },
      w != null && w !== 0 ? h("i", { class: "chip-dir", text: w > 0 ? "▲" : "▼" }) : null, h("span", { text: label }));
  }

  function historyBox() {
    const fb = data.feedback || [];
    if (!fb.length) return null;
    const det = h("details", { class: "history" }, h("summary", {}, `${t("history")} (${fb.length})`));
    const list = h("div", { class: "history-list" });
    for (const f of fb.slice(0, 20)) list.append(h("div", { class: "hist-item small" },
      h("span", { class: "muted", text: fmtDateTime(f.created_at) }), " ", h("b", { text: t("ev_" + f.kind) }), " ", feedbackDetail(f)));
    det.append(list);
    return det;
  }
  async function refreshHistory() {
    try { const d = await fetchData(); if (!alive()) return; data.feedback = d.feedback; data.override = d.override; renderRelevance(); } catch (_) { /* ignore */ }
  }

  // ---------------------------------------------------------------- the ruling, as bger.ch shows it
  // The panel shows the whole ruling. Every consideration the summary cites is marked; the one
  // picked last (a citation clicked, the arrows, a mark on the rail) is marked strongest and
  // scrolled to. Without the crawled page (rulings added by hand) the parsed text stands in.
  function renderJudgement() {
    const d = data.decision;
    const pane = clear(els.j);
    const findIn = h("input", { type: "search", placeholder: t("find_ph"), value: findTerm, "aria-label": t("find_ph"),
      onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); e.shiftKey ? stepFind(-1) : (findIn.value === findTerm ? stepFind(1) : find(findIn.value)); } },
      oninput: () => { if (!findIn.value) find(""); } });
    els.findIn = findIn;
    els.findCount = h("span", { class: "small muted find-count" });
    const has = original ? new Set(original.filter((p) => p.head).map((p) => p.sec)).add("header")
      : new Set(["header", "facts", "considerations", "dispositive"].filter((k) => d[k]));
    const secs = [["header", "sec_header"], ["facts", "sec_facts"], ["considerations", "sec_cons"], ["dispositive", "sec_disp"]].filter(([k]) => has.has(k));
    els.citeLbl = h("span", { class: "cite-lbl" });
    els.citePos = h("span", { class: "cite-pos small muted" });
    // the cited-passage stepper sits small beside the title; the toolbar keeps sections and find
    els.citeNav = h("div", { class: "cite-nav" },
      h("span", { class: "cite-dot", "aria-hidden": "true" }), els.citeLbl, els.citePos,
      h("button", { type: "button", class: "icon-btn small", title: t("prev_cite"), "aria-label": t("prev_cite"), onclick: () => stepCite(-1) }, icon("up", "ic tiny")),
      h("button", { type: "button", class: "icon-btn small", title: t("next_cite"), "aria-label": t("next_cite"), onclick: () => stepCite(1) }, icon("down", "ic tiny")));
    clear(els.citeSlot).append(els.citeNav);
    els.find = h("div", { class: "find" }, icon("search", "ic tiny"), findIn, els.findCount,
        h("button", { type: "button", class: "icon-btn small", title: t("prev_hit"), "aria-label": t("prev_hit"), onclick: () => stepFind(-1) }, icon("up", "ic tiny")),
        h("button", { type: "button", class: "icon-btn small", title: t("next_hit"), "aria-label": t("next_hit"), onclick: () => stepFind(1) }, icon("down", "ic tiny")));
    const bar = h("div", { class: "doc-tools" },
      h("nav", { class: "sec-nav", "aria-label": t("judgement") }, secs.map(([k, label]) => h("button", { type: "button", class: "link-btn small", text: t(label),
        onclick: () => { const el = els.jbody.querySelector(`#sec-${k}`); if (el) scrollDoc(el, 0); } }))),
      els.find);
    const body = h("div", { class: `judgement ${original ? "bger-doc" : ""}`, lang: d.language || null });
    if (original) originalDoc(body, original);
    else {
      body.append(h("p", { class: "small muted text-only", text: t("text_only") }));
      if (secs.length) for (const [k, label] of secs) body.append(section(k, t(label), d[k]));
      else body.append(section("full", t("sec_full"), d.full_text || ""));
    }
    els.scroll = h("div", { class: "doc-scroll" }, body);
    els.rail = h("div", { class: "doc-rail" });
    pane.append(bar, h("div", { class: "doc-wrap" }, els.scroll, els.rail));
    els.jbody = body;
    if (els.ro) els.ro.disconnect();
    els.ro = new ResizeObserver(() => drawRail());
    els.ro.observe(body);
    if (findTerm) find(findTerm);
  }

  // bger's page, line for line: the server sends text runs, never markup
  function originalDoc(body, paras) {
    const seen = new Set();
    for (const p of paras) {
      if (p.gap) { body.append(h("div", { class: "gap" })); continue; }
      if (p.logo) {   // the court's logo where bger.ch has it, from our own copy; hidden if the file is missing
        body.append(h("div", { class: "bger-logo" }, h("img", { src: "/static/assets/bger-logo.png", alt: "Bundesgericht", width: 95, height: 74,
          onerror: (e) => { e.target.parentNode.hidden = true; } })));
        continue;
      }
      const el = h("p", { class: `blk ${p.head ? "head" : ""}`, dataset: p.n ? { n: p.n } : {} }, p.runs.map(runEl));
      const anchor = p.head ? p.sec : (!seen.size ? "header" : null);
      if (anchor && !seen.has(anchor)) { seen.add(anchor); el.id = "sec-" + anchor; }
      body.append(el);
    }
  }
  function runEl(r) {
    let el = r.href ? h("a", { href: r.href, target: "_blank", rel: "noopener noreferrer", class: r.ref === "bge" ? "bge" : null, text: r.t })
      : r.ref === "art" ? h("span", { class: "artref", text: r.t }) : document.createTextNode(r.t);
    for (const tag of ["sup", "sub", "u", "i", "b"]) if (r[tag]) el = h(tag, {}, el);
    return el;
  }

  function section(key, title, text) {
    const sec = h("div", { class: `jsec jsec-${key}` }, h("h3", { class: "jsec-h blk head", id: `sec-${key}`, text: title }));
    if (key === "header") {  // the rubrum: keep its line structure, compact
      sec.append(h("div", { class: "rubrum" }, String(text || "").split(/\n\s*\n/).map((b) => b.trim()).filter(Boolean)
        .map((b) => h("div", { class: "rubrum-block", text: b }))));
      return sec;
    }
    for (const raw of String(text || "").split(/\n/)) {
      const line = raw.trim();
      if (!line) continue;
      let m;
      if (key === "considerations" && (m = /^(\d{1,2}(?:\.\d{1,2}){0,5})\.(?:\s+([\s\S]*))?$/.exec(line))) {
        if (!m[2]) { sec.append(h("h4", { class: "cnum blk", dataset: { n: m[1] }, text: m[1] + "." })); continue; }
        sec.append(h("p", { class: "blk", dataset: { n: m[1] } }, h("span", { class: "num", text: m[1] + ". " }), m[2]));
        continue;
      }
      if (key === "facts" && (m = /^([A-Z](?:\.[a-z]{1,2})?)\.(?:\s+([\s\S]*))?$/.exec(line))) {
        if (!m[2]) { sec.append(h("h4", { class: "cnum blk", text: m[1] + "." })); continue; }
        sec.append(h("p", { class: "blk" }, h("span", { class: "num", text: m[1] + ". " }), m[2]));
        continue;
      }
      sec.append(h("p", { class: "blk", text: line }));
    }
    return sec;
  }

  // scroll the document (not the page) so el sits near its top
  // (layout offsets, not screen boxes: the app runs zoomed, and those two disagree under zoom)
  function scrollDoc(el, gap = 18, smooth = true) {
    const box = els.scroll;
    let top = 0;
    for (let n = el; n && n !== box; n = n.offsetParent) top += n.offsetTop;
    box.scrollTo({ top: Math.max(0, top - gap), behavior: smooth && !matchMedia("(prefers-reduced-motion: reduce)").matches ? "smooth" : "auto" });
  }

  // A cited consideration and everything under it: "4.4" runs through 4.4.1 … 4.4.4 and their
  // unnumbered follow-on paragraphs, up to the next consideration outside it or a section heading.
  // A number the ruling doesn't have falls back to its parent ("4.4.3a" -> "4.4.3" -> "4.4").
  function passage(raw) {
    const blocks = [...els.jbody.querySelectorAll(".blk, .gap")];   // blank lines inside a passage are marked too
    let n = String(raw).replace(/[a-z]$/, ""), i = -1;
    while (n && (i = blocks.findIndex((b) => b.dataset.n === n)) < 0) n = n.includes(".") ? n.slice(0, n.lastIndexOf(".")) : "";
    if (i < 0) return null;
    const out = [blocks[i]];
    for (let j = i + 1; j < blocks.length; j++) {
      const b = blocks[j], m = b.dataset.n;
      if (b.classList.contains("head") || (m && !m.startsWith(n + "."))) break;
      out.push(b);
    }
    while (out.length > 1 && out[out.length - 1].classList.contains("gap")) out.pop();
    return { n, raw: String(raw), els: out };
  }

  // the summary shown decides what is marked: every passage it cites, once, in reading order
  function markCited() {
    if (!els.jbody) return;
    els.jbody.querySelectorAll(".cited").forEach((x) => x.classList.remove("cited", "on"));
    cited = [];
    for (const link of els[tab].querySelectorAll(".sum-text .cite:not(.bad)")) {
      const p = passage(link.dataset.n);
      if (!p || cited.some((c) => c.n === p.n)) continue;
      cited.push(p);
      p.els.forEach((x) => x.classList.add("cited"));
    }
    const keep = active && cited.find((c) => c.n === active.n);
    select(keep || cited[0] || null, false);
  }

  function select(p, smooth = true) {
    active = p;
    els.jbody.querySelectorAll(".cited.on").forEach((x) => x.classList.remove("on"));
    root.querySelectorAll(".cite.on").forEach((x) => x.classList.remove("on"));
    const i = p ? cited.findIndex((c) => c.n === p.n) : -1;
    els.citeNav.hidden = !cited.length && !p;
    els.citeLbl.textContent = p ? t("cons_short", { n: p.n }) : t("no_cites");
    els.citeNav.title = p ? t("cons_n", { n: p.n }) : "";
    els.citePos.textContent = i >= 0 && cited.length > 1 ? `${i + 1}/${cited.length}` : "";
    els.citeNav.classList.toggle("multi", cited.length > 1);
    els.citeNav.querySelectorAll("button").forEach((b) => { b.disabled = cited.length < 2; });
    drawRail();
    if (!p) return;
    p.els.forEach((x) => x.classList.add("on"));
    for (const link of els[tab].querySelectorAll(".cite")) {
      const q = passage(link.dataset.n);
      if (q && q.n === p.n) link.classList.add("on");
    }
    scrollDoc(p.els[0], 18, smooth);
  }
  function stepCite(dir) {
    if (!cited.length) return;
    const i = active ? cited.findIndex((c) => c.n === active.n) : -1;
    select(cited[(i + dir + cited.length) % cited.length]);
  }

  // where the marked passages sit in the whole ruling, as marks on a thin rail beside it
  function drawRail() {
    const rail = els.rail;
    if (!rail) return;
    clear(rail);
    const total = els.scroll.scrollHeight;
    rail.hidden = !cited.length || !total;
    if (rail.hidden) return;
    for (const c of cited) {
      const first = c.els[0], last = c.els[c.els.length - 1];
      const top = first.offsetTop / total, height = (last.offsetTop + last.offsetHeight - first.offsetTop) / total;
      rail.append(h("button", { type: "button", class: `rail-mark ${active && active.n === c.n ? "on" : ""}`,
        style: `top:${(top * 100).toFixed(2)}%;height:max(8px, ${(height * 100).toFixed(2)}%)`,
        title: t("cons_n", { n: c.n }), "aria-label": t("cons_n", { n: c.n }), onclick: () => select(c) }));
    }
  }

  // find-in-text: wraps matches in <mark class=hit> by walking text nodes (never via innerHTML)
  let hits = [], hitIdx = -1;
  function find(term) {
    findTerm = term || "";
    if (els.findIn && els.findIn.value !== findTerm) els.findIn.value = findTerm;
    const body = els.jbody;
    body.querySelectorAll("mark.hit").forEach((m) => m.replaceWith(document.createTextNode(m.textContent)));
    body.normalize();
    hits = []; hitIdx = -1;
    if (findTerm.length >= 2) {
      const needle = findTerm.toLocaleLowerCase();
      const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
      const nodes = []; while (walker.nextNode()) nodes.push(walker.currentNode);
      for (const node of nodes) {
        const txt = node.nodeValue, low = txt.toLocaleLowerCase();
        let i = low.indexOf(needle); if (i < 0) continue;
        const frag = document.createDocumentFragment(); let last = 0;
        while (i >= 0) {
          frag.append(txt.slice(last, i));
          const m = h("mark", { class: "hit", text: txt.slice(i, i + needle.length) }); frag.append(m); hits.push(m);
          last = i + needle.length; i = low.indexOf(needle, last);
        }
        frag.append(txt.slice(last)); node.replaceWith(frag);
      }
    }
    els.findCount.textContent = findTerm.length >= 2 ? (hits.length ? t("hits", { i: 1, n: hits.length }) : t("no_hits")) : "";
    els.find.classList.toggle("on", findTerm.length >= 2);
    if (hits.length) stepFind(1);
  }
  function stepFind(dir) {
    if (!hits.length) return;
    if (hitIdx >= 0) hits[hitIdx].classList.remove("cur");
    hitIdx = (hitIdx + dir + hits.length) % hits.length;
    hits[hitIdx].classList.add("cur");
    scrollDoc(hits[hitIdx], 80);
    els.findCount.textContent = t("hits", { i: hitIdx + 1, n: hits.length });
  }

  // ---------------------------------------------------------------- summaries
  function moduleOk(kind) { return !S.meta || !S.meta.modules || S.meta.modules[kind] !== false; }

  async function runJob(kind, force, langs) {
    if (!moduleOk(kind)) { toast(t(kind === "score" ? "module_off_score" : "module_off_summarize"), "err"); return; }
    try {
      await startJob(id, kind, { force: !!force, ...(langs ? { langs } : {}) });
      if (!alive()) return;
      renderSummary("de"); renderSummary("fr"); renderRelevance();
    } catch (e) { toast(errText(e), "err"); }
  }

  function regenerate(lang) {
    const langs = lang ? [lang] : ["de", "fr"];
    const protectedOnes = langs.filter((l) => data.summaries[l] && data.summaries[l].status !== "generated");
    if (protectedOnes.length && !window.confirm(t("regenerate_confirm"))) return;
    runJob("summarize", true, langs);
  }

  function renderSummary(lang) {
    drawSummary(lang);
    if (lang === tab) markCited();
  }

  function drawSummary(lang) {
    const pane = clear(els[lang]);
    const s = data.summaries[lang];
    const job = activeJobs(id).find((j) => j.kind === "summarize");
    const ex = data.example;
    const m = mode[lang];
    const ed = editing[lang];

    const status = s ? h("span", { class: `pill sum-${s.status}` }, s.status === "approved" ? icon("check", "ic tiny") : s.status === "edited" ? icon("edit", "ic tiny") : null, t("status_" + s.status)) : null;
    const actions = h("div", { class: "row gap" });
    if (ex && (ex["text_" + lang] || "").trim()) {
      actions.append(h("div", { class: "seg mini", role: "group" },
        h("button", { type: "button", class: `seg-btn ${m !== "suva" ? "on" : ""}`, "aria-pressed": String(m !== "suva"), text: t("ai_view"), onclick: () => { mode[lang] = "ai"; renderSummary(lang); } }),
        h("button", { type: "button", class: `seg-btn ${m === "suva" ? "on" : ""}`, "aria-pressed": String(m === "suva"), text: t("suva_view"), onclick: () => { mode[lang] = "suva"; renderSummary(lang); } })));
    }
    if (s && !ed && m !== "suva") {
      actions.append(h("button", { type: "button", class: "btn small", onclick: () => { editing[lang] = { title: s.title || "", text: s.text || "" }; renderSummary(lang); renderActions(); } }, icon("edit", "ic tiny"), t("edit")));
      if (s.status === "approved") actions.append(h("button", { type: "button", class: "btn small ghost", text: t("reopen"), onclick: () => setStatus(lang, "edited") }));
      else actions.append(h("button", { type: "button", class: "btn small ok", onclick: () => setStatus(lang, "approved") }, icon("check", "ic tiny"), t("approve")));
    }
    add(pane, h("div", { class: "pane-bar" },
      h("b", { class: "pane-title", title: t("summary_" + lang), text: lang === "de" ? "Deutsch" : "Français" }), status, h("div", { class: "grow" }), actions));

    const body = h("div", { class: "pane-body summary", lang });
    pane.append(body);

    if (m === "suva" && ex) {
      add(body, h("div", { class: "note-box small", text: t("suva_original_note", { a: ex.author || "Suva" }) }),
        h("h3", { class: "sum-title", text: ex.title || "" }), summaryText(ex["text_" + lang] || ""));
      return;
    }
    if (job) body.append(jobBox(job));
    if (!s) {
      if (!job) add(body, h("div", { class: "empty-sum" },
        h("p", { class: "muted", text: t("no_summary") }),
        h("p", { class: "small muted", text: t("no_summary_hint") }),
        moduleOk("summarize")
          ? h("button", { type: "button", class: "btn primary", onclick: () => runJob("summarize", false) }, icon("spark"), t("summarise"))
          : h("p", { class: "small err", text: t("module_off_summarize") })));
      return;
    }
    if (ed) { body.append(editor(lang, s, ed)); return; }

    const ln = lessonNotice(lang);   // one line: the review happens on its own page (review.js)
    if (ln) body.append(ln);
    body.append(h("h3", { class: "sum-title", text: s.title || "" }));
    if (m === "diff" && s.meta && s.meta.ai_draft) body.append(diffView(s.meta.ai_draft.text, s.text));
    else body.append(summaryText(s.text || "", (((s.meta || {}).verification || {}).considerations || {}).not_found));

    const words = ((s.text || "").match(/\S+/g) || []).length;
    const lt = s.meta && s.meta.length_target;
    add(body, h("div", { class: "sum-foot small muted" },
      h("span", { text: t("words", { n: words }) + (lt && lt.min ? " " + t("words_target", { a: lt.min, b: lt.max }) : "") }),
      s.updated_at ? h("span", { text: " · " + t("updated", { d: fmtDateTime(s.updated_at) }) }) : null,
      s.meta && s.meta.ai_draft ? h("button", { type: "button", class: "link-btn small", text: m === "diff" ? t("hide_diff") : t("show_diff"),
        onclick: () => { mode[lang] = m === "diff" ? "ai" : "diff"; renderSummary(lang); } }) : null));
    const vb = verification(s.meta || {}, lang);
    if (vb) body.append(vb);
    if (checking[lang] && activeJobs(id).some((j) => j.id === checking[lang])) {
      body.append(h("div", { class: "job-box small", role: "status" }, h("i", { class: "spin" }), " ", t("v_passages_run")));
    }
    if (moduleOk("summarize") && !job) {
      add(body, h("div", { class: "regen" },
        h("button", { type: "button", class: "link-btn small", onclick: () => regenerate(lang) }, icon("refresh", "ic tiny"), t("regenerate_one", { l: lang.toUpperCase() })),
        h("button", { type: "button", class: "link-btn small", onclick: () => regenerate(null) }, icon("refresh", "ic tiny"), t("regenerate_both"))));
    }
  }

  // lessons proposed from this ruling's edits in `lang`: one line linking to the review page
  function lessonNotice(lang) {
    // intentions are decided in the save dialog or on the Learning page, not on the review page this links to
    const open = (data.lessons || []).filter((l) => l.source_lang === lang && l.status === "candidate" && l.kind !== "intention").length;
    const busy = scanFor[lang] && activeJobs(id).some((j) => j.kind === "lessons");
    const href = `#/review/${encodeURIComponent(id)}?lang=${lang}`;
    if (busy) return h("div", { class: "ls-notice busy", role: "status" }, h("i", { class: "spin" }), h("span", { text: t("ls_scanning") }));
    if (open) {
      return h("a", { class: "ls-notice", href }, icon("spark"),
        h("span", { class: "grow" }, h("b", { text: t(open === 1 ? "ls_notice_n_1" : "ls_notice_n", { n: num(open) }) }), " ", t("ls_notice")),
        h("span", { class: "ls-notice-go" }, t("ls_review"), icon("next", "ic tiny")));
    }
    if (scanFor[lang]) {
      return h("div", { class: "ls-notice quiet", role: "status" }, h("span", { class: "grow", text: t("ls_none") }),
        h("a", { class: "ls-notice-go", href }, t("rv_see_edit"), icon("next", "ic tiny")));
    }
    return null;
  }

  function jobBox(job) {
    const log = (job.log || []).slice(-4);
    return h("div", { class: "job-box", role: "status" },
      h("div", { class: "row gap" }, h("i", { class: "spin" }), h("b", { text: job.status === "queued" ? t("job_waiting") : t("working") }),
        h("span", { class: "muted small", text: job.status === "queued" ? "" : t("elapsed", { s: Math.round(job.elapsed || 0) }) })),
      log.length ? h("ol", { class: "job-log small" }, log.map((l) => h("li", {}, l.msg))) : null,
      h("div", { class: "small muted", text: t("job_keep_working") }));
  }

  function summaryText(text, notFound) {
    const bad = new Set(notFound || []);
    const wrap = h("div", { class: "sum-text" });
    let paras = String(text).split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
    if (paras.length === 1 && paras[0].includes("\n")) paras = paras[0].split(/\n/).map((p) => p.trim()).filter(Boolean);
    for (const p of paras) wrap.append(withCitations(p, bad));
    return wrap;
  }

  function withCitations(p, bad) {
    const el = h("p");
    let last = 0;
    for (const m of p.matchAll(CITE_RE)) {
      if (OTHER_DECISION_RE.test(p.slice(Math.max(0, m.index - 40), m.index))) continue;
      el.append(p.slice(last, m.index), m[1] + " ");
      const nums = m[2];
      let k = 0;
      for (const n of nums.matchAll(/\d{1,2}(?:\.\d{1,2})*[a-z]?/g)) {
        el.append(nums.slice(k, n.index));
        el.append(citeLink(n[0], bad && bad.has(n[0])));
        k = n.index + n[0].length;
      }
      el.append(nums.slice(k));
      last = m.index + m[0].length;
    }
    el.append(p.slice(last));
    return el;
  }

  // an inline (not inline-block) control, so "(E. 5.4.3)." never breaks before the bracket
  function citeLink(n, bad) {
    return h("span", { class: `cite ${bad ? "bad" : ""}`, role: "button", tabindex: "0", title: bad ? t("cite_bad", { n }) : t("cite_tip", { n }), text: n,
      dataset: { n }, onclick: () => mark(n), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); mark(n); } } });
  }
  // the consideration the relevance pack matched to the closest Suva pick: highlighted like a cited passage
  function markMatch(n) {
    const p = passage(n);
    if (!p) { toast(t("cite_missing", { n }), "err"); return; }
    p.els.forEach((x) => x.classList.add("cited"));
    select(p);
  }
  function mark(n) {
    const p = passage(n);
    if (!p) { toast(t("cite_missing", { n }), "err"); return; }
    select(cited.find((c) => c.n === p.n) || p);
  }

  function diffView(a, b) {
    const parts = wordDiff(a, b);
    const { a: added, r: removed } = diffCounts(parts);
    return h("div", { class: "sum-text diff" },
      h("div", { class: "small muted", text: t("diff_stats", { a: added, r: removed }) }),
      h("p", { class: "pre" }, parts.map((x) => x.op === "eq" ? x.text : h(x.op === "add" ? "ins" : "del", { text: x.text }))));
  }

  // verification report of suva.summarize.verify.check, written for a lawyer
  function verification(meta, lang) {
    const v = meta.verification;
    if (!v || typeof v !== "object") return null;
    const list = h("ul", { class: "verif" });
    const item = (ok, ...kids) => list.append(h("li", { class: ok ? "good" : "bad" }, icon(ok ? "check" : "alert", "ic tiny"), h("span", {}, ...kids)));
    for (const p of v.problems || []) item(false, typeof p === "string" ? p : JSON.stringify(p));
    const cons = v.considerations;
    if (cons && (cons.confirmed || []).length) {
      item(true, t("v_cons_ok") + " ", ...cons.confirmed.map((n) => [citeLink(n), " "]));
    }
    const arts = v.articles;
    if (arts && (arts.confirmed || []).length) item(true, t("v_arts_ok") + " " + arts.confirmed.join(", "));
    const o = v.outcome;
    if (o && o.dispositive && o.stated && o.dispositive === o.stated) item(true, t("v_outcome_ok", { o: t("outcome_" + o.stated) }));
    const nums = v.numbers;
    if (nums && !["amounts_not_found", "percents_not_found", "dates_not_found"].some((k) => (nums[k] || []).length)) item(true, t("v_numbers_ok"));
    const ps = v.passages;
    if (ps && ps.checked && !(ps.flagged || []).length) item(true, t("v_passages_ok", { n: ps.checked }));
    if (meta.repaired) list.append(h("li", { class: "info" }, icon("refresh", "ic tiny"), h("span", { text: t("v_repaired") })));
    if (!list.children.length) return null;
    const wrap = h("div", { class: "meta-box" }, h("div", { class: "lbl", text: t("verification") }), list);
    const shots = (meta.fewshot || []).filter((s) => s && s.case_number);
    if (shots.length) {
      wrap.append(h("div", { class: "small muted shots" }, t("v_fewshot") + " ",
        shots.map((s, i) => [i ? ", " : "", h("span", { class: "case", text: s.case_number }), s.kind === "expert" ? " " + t("v_expert") : ""])));
    }
    if ((v.warnings || []).length || meta.model) {
      const det = h("details", { class: "small tech" }, h("summary", { text: t("details") }));
      const dl = h("dl", { class: "kv" });
      if (meta.model) dl.append(h("dt", { text: t("model") }), h("dd", { text: meta.model }));
      for (const w of v.warnings || []) dl.append(h("dt", { text: t("warning") }), h("dd", { text: String(w) }));
      if (meta.seconds) dl.append(h("dt", { text: t("duration") }), h("dd", { text: `${meta.seconds} s, ${meta.llm_calls || "?"} LLM-Calls` }));
      det.append(dl); wrap.append(det);
    }
    return wrap;
  }

  function editor(lang, s, ed) {
    const title = h("input", { type: "text", class: "ed-title", value: ed.title, placeholder: t("title_ph"), "aria-label": t("title_ph"), oninput: () => { ed.title = title.value; } });
    const text = h("textarea", { class: "ed-text", value: ed.text, placeholder: t("text_ph"), "aria-label": t("text_ph"), spellcheck: true, lang,
      oninput: () => { ed.text = text.value; grow(); counter(); hinted(); } });
    // a sentence added at the very end is an instruction for Apertus: say so while the lawyer types
    const keep = { value: "" };   // the tail the lawyer said belongs to the summary
    const hint = instructionHint(keep);
    const hinted = debounce(() => hint.update(s.text || "", text.value), 200);
    const cnt = h("span", { class: "small muted" });
    const counter = () => { cnt.textContent = t("words", { n: (text.value.match(/\S+/g) || []).length }); };
    const grow = () => { text.style.height = "auto"; text.style.height = Math.max(260, text.scrollHeight + 4) + "px"; };
    // the PUT and what follows it
    const commit = async ({ approve, text: body = text.value, instruction = "" }) => {
      const r = await api(`/api/decisions/${encodeURIComponent(id)}/summaries/${lang}`, { method: "PUT",
        body: { title: title.value, text: body, approve, instruction, base_updated_at: s.updated_at } });
      const lj = r.lessons_job, ij = r.intent_job;
      delete r.lessons_job;
      if (lj) { scanFor[lang] = true; trackJob(lj); }
      if (ij) trackJob(ij);
      data.summaries[lang] = r; editing[lang] = null; invalidateLists();
      if (r.passage_job) { checking[lang] = r.passage_job.id; refreshJobs(); }
      const np = ((((r.meta || {}).verification || {}).problems) || []).length;  // re-checked on save
      toast(np ? t("saved_problems", { n: np }) : r.status === "approved" ? t("approved_msg") : t("saved"), np ? "err" : "ok");
      if (alive()) { renderSummary(lang); layout(); renderActions(); refreshHistory(); loadMeta().catch(() => {}); }
      return r;
    };
    // the added last sentence goes to Apertus, not into the summary; the dialog then shows what Apertus made of the edit
    const save = async (approve) => {
      const cut = splitInstruction(s.text || "", text.value);
      const ask = cut && cut.instruction !== keep.value ? cut : null;
      try {
        const r = await commit({ approve, text: ask ? ask.text : text.value, instruction: ask ? ask.instruction : "" });
        if (r.intent_job) openIntentDialog({ r, asked: !!ask,
          onUpdated: (sum) => { if (sum) { data.summaries[lang] = sum; invalidateLists(); if (alive() && !editing[lang]) { renderSummary(lang); renderActions(); } } } });
      } catch (e) { toast(errText(e), "err"); }
    };
    setTimeout(() => { grow(); counter(); hint.update(s.text || "", text.value); text.focus(); }, 0);
    return h("div", { class: "editor" },
      h("p", { class: "small muted", text: t("edit_hint") }), title, text, hint.el,
      h("div", { class: "row gap wrap ed-actions" },
        h("button", { type: "button", class: "btn primary", onclick: () => save(false) }, t("save")),
        h("button", { type: "button", class: "btn ok", onclick: () => save(true) }, icon("check", "ic tiny"), t("save_approve")),
        h("button", { type: "button", class: "btn ghost", text: t("cancel"), onclick: () => { editing[lang] = null; renderSummary(lang); renderActions(); } }),
        h("div", { class: "grow" }), cnt));
  }

  async function setStatus(lang, status) {
    try {
      data.summaries[lang] = await api(`/api/decisions/${encodeURIComponent(id)}/summaries/${lang}/status`, { method: "POST", body: { status } });
      invalidateLists(); toast(status === "approved" ? t("approved_msg") : t("reopened_msg"), "ok");
      if (!alive()) return;
      renderSummary(lang); layout(); renderActions(); refreshHistory(); loadMeta().catch(() => {});
    } catch (e) { toast(errText(e), "err"); }
  }

  function feedbackDetail(f) {
    const p = f.payload || {};
    if (f.kind === "override") return [p.relevant === true ? t("rel_yes") : p.relevant === false ? t("rel_no") : t("verdict_cleared"), p.note ? ` – «${p.note}»` : ""].join("");
    if ((f.kind === "summary_edit" || f.kind === "summary_revise") && p.after) {
      const c = diffCounts(wordDiff(p.before ? p.before.text : "", p.after.text));
      return `${(p.lang || "").toUpperCase()} ${t("diff_stats", c)}` + (p.instruction ? ` – «${p.instruction}»` : "");
    }
    if (p.lang) return (p.lang || "").toUpperCase();
    return "";
  }

  function dirty() {
    return ["de", "fr"].some((l) => editing[l] && data && data.summaries[l] &&
      (editing[l].text !== (data.summaries[l].text || "") || editing[l].title !== (data.summaries[l].title || "")));
  }
  function confirmLeave() { return !dirty() || window.confirm(t("leave_confirm")); }
  S.leaveGuard = confirmLeave;
  const beforeUnload = (e) => { if (dirty()) { e.preventDefault(); e.returnValue = ""; } };
  window.addEventListener("beforeunload", beforeUnload);

  // ---------------------------------------------------------------- live updates
  offs.push(on("jobs", () => {
    if (!data || !alive()) return;
    const active = activeJobs(id);
    const lb = active.some((j) => j.kind === "lessons");
    if (lb !== lessonsBusy) { lessonsBusy = lb; for (const l of ["de", "fr"]) if (scanFor[l] && !editing[l]) renderSummary(l); }
    if (active.some((j) => j.kind === "summarize" || j.kind === "passages")) { if (!editing.de) renderSummary("de"); if (!editing.fr) renderSummary("fr"); }
    const typing = document.activeElement && document.activeElement.closest && document.activeElement.closest(".rel");
    if (active.some((j) => j.kind === "score") && !typing) renderRelevance();
  }));
  offs.push(on("job-finished", async (j) => {
    if (j.decision_id !== id || !data) return;
    try {
      const fresh = await fetchData();
      if (!alive()) return;
      const keep = { ...data.summaries };
      data = fresh;
      for (const l of ["de", "fr"]) { if (editing[l] && keep[l]) data.summaries[l] = keep[l]; else renderSummary(l); }
      renderRelevance(); layout(); renderActions();
      const top = topBar(data.decision); els.top.replaceWith(top); els.top = top;
      if (j.status === "error") for (const l of ["de", "fr"]) if (!editing[l]) els[l].querySelector(".pane-body").prepend(jobError(j));
    } catch (_) { /* ignore */ }
  }));
  offs.push(on("method-changed", () => { if (data && alive()) renderRelevance(); }));
  offs.push(on("data-changed", async () => {
    if (!data || editing.de || editing.fr || !alive()) return;
    try { const fresh = await fetchData(); if (!alive()) return; data = fresh; renderRelevance(); renderSummary("de"); renderSummary("fr"); layout(); renderActions(); } catch (_) { /* ignore */ }
  }));

  function jobError(j) {
    return h("div", { class: "notice err-box small", role: "alert" }, icon("alert", "ic tiny"), " ",
      t("err_" + (j.error_code || "failed")), j.error ? h("div", { class: "muted", text: j.error }) : null);
  }

  function onKey(e) {
    if (e.target.closest("input,textarea,select") || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "j" && els.go) els.go(els.pos + 1);
    else if (e.key === "k" && els.go) els.go(els.pos - 1);
    else if (e.key === "/" && els.findIn) { e.preventDefault(); els.findIn.focus(); }
  }
  document.addEventListener("keydown", onKey);

  load();
  return () => {
    offs.forEach((o) => o()); document.removeEventListener("keydown", onKey);
    window.removeEventListener("beforeunload", beforeUnload);
    if (els.ro) els.ro.disconnect();
    document.title = "Briefcase";
  };
}
