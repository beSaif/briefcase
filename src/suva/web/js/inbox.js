// Triage inbox: every decision of a period, sortable and filterable client-side (2,000+ rows, instant).
import { h, add, clear, icon, api, saveBlob, fmtDate, debounce, store, caseKey, dropCase } from "./util.js";
import { t, getLang, sumLang, poolLabel, poolEyebrow, num } from "./i18n.js";
import { S, on, loadList, startJobs, toast, errText, defaultPool, prefetchDecision, view, getMethod, setMethod, relevanceAvailable } from "./state.js";

const PAGE = 150;
const DEFAULTS = { pool: "", q: "", band: "high", ch: "", lg: "", sum: "all", ov: "all", sort: "", dir: "" };
const SORTS = [["score", "desc"], ["date", "desc"], ["date", "asc"], ["case", "asc"], ["pub", "desc"]];

// main.js waits for ready() (rows drawn, scroll restored) before animating back onto the list
export const waitsForReady = true;

export function mount(root, params, ready = () => {}) {
  const gen = S.gen;
  const alive = () => gen === S.gen;
  // only period and sort order are remembered across visits; filters live in the URL (and the
  // decision view's "back" link), so nobody comes back to a list silently narrowed by an old filter
  const saved = store("inbox.prefs") || {};
  const f = { ...DEFAULTS, pool: saved.pool || "", sort: saved.sort || "", dir: saved.dir || "", ...params };
  if (!f.pool) f.pool = defaultPool();
  let items = [], rows = [], shown = 0, cursor = -1;
  // score / band under the selected method (Briefcase triage or relevance pack); "outside" the relevance gate
  // shares the "none" tab
  const bandOf = (r) => { const b = view(r).band; return b === "outside" ? "none" : b; };
  const scoreOf = (r) => view(r).score;
  const selected = new Set();
  const offs = [];

  // ---------------------------------------------------------------- skeleton
  const headline = h("div", { class: "headline" });
  const progress = h("div", { class: "progress", hidden: true });
  const poolSel = h("select", { class: "pool-select", "aria-label": t("period"), onchange: () => { f.pool = poolSel.value; f.ch = ""; selected.clear(); load(true); } });
  const qIn = h("input", { type: "search", class: "filter-q", placeholder: t("filter_text"), value: f.q, "aria-label": t("filter_text"),
    oninput: debounce(() => { f.q = qIn.value; apply(0); }, 120) });
  const bandSeg = h("div", { class: "seg band-seg", role: "group", "aria-label": t("col_score") });
  const methodSeg = h("div", { class: "seg method-seg", role: "group", "aria-label": t("method") });
  function renderMethod() {
    clear(methodSeg);
    methodSeg.hidden = !relevanceAvailable();
    if (methodSeg.hidden) return;
    for (const m of ["triage", "relevance"]) {
      methodSeg.append(h("button", { type: "button", class: `seg-btn ${getMethod() === m ? "on" : ""}`, "aria-pressed": getMethod() === m ? "true" : "false",
        title: t(`method_${m}_tip`), onclick: () => { if (getMethod() !== m) setMethod(m); } }, t(`method_${m}`)));
    }
  }
  const chSel = h("select", { "aria-label": t("chamber"), onchange: () => { f.ch = chSel.value; apply(0); } });
  const lgSel = h("select", { "aria-label": t("language"), onchange: () => { f.lg = lgSel.value; apply(0); } },
    opt("", t("lang_all")), opt("de", "Deutsch"), opt("fr", "Français"), opt("it", "Italiano"));
  const sumSel = h("select", { "aria-label": t("summary"), onchange: () => { f.sum = sumSel.value; apply(0); } },
    opt("all", t("summary") + ": " + t("sum_all")), opt("none", t("sum_none")), opt("any", t("sum_any")),
    opt("generated", t("sum_generated")), opt("edited", t("sum_edited")), opt("open", t("sum_open")), opt("approved", t("sum_approved")));
  const ovSel = h("select", { "aria-label": t("verdict"), onchange: () => { f.ov = ovSel.value; apply(0); } },
    opt("all", t("verdict") + ": " + t("verdict_all")), opt("rel", t("verdict_rel")), opt("irr", t("verdict_irr")), opt("none", t("verdict_none")));
  const sortSel = h("select", { class: "sort-select", "aria-label": t("sort_by"), onchange: () => { [f.sort, f.dir] = sortSel.value.split(":"); apply(0); } },
    SORTS.map(([k, d]) => opt(`${k}:${d}`, t(`sort_${k}_${d}`))));
  lgSel.value = f.lg; sumSel.value = f.sum; ovSel.value = f.ov;
  const reset = h("button", { type: "button", class: "link-btn", text: t("reset_filters"),
    onclick: () => { Object.assign(f, { ...DEFAULTS, pool: f.pool, sort: f.sort, dir: f.dir }); qIn.value = ""; lgSel.value = ""; sumSel.value = "all"; ovSel.value = "all"; chSel.value = ""; apply(0); } });

  const exportMenu = menu(t("export"), "download", [
    [t("export_view_xlsx"), () => exportView("xlsx")],
    [t("export_view_csv"), () => exportView("csv")],
    [t("export_top30"), () => download(`/api/export/list.xlsx?pool=${encodeURIComponent(f.pool)}&top=30&lang=${sumLang()}`)],
    [t("export_approved_zip"), () => download(`/api/export/summaries.zip?pool=${encodeURIComponent(f.pool)}&author=${encodeURIComponent(store("author") || "")}`, t("export_none"))],
  ]);

  const moreBox = h("div", { class: "more-filters", hidden: !store("inbox.more") },
    h("label", { class: "period" }, h("span", { class: "small muted", text: t("period") }), poolSel),
    chSel, lgSel, sumSel, ovSel, sortSel, reset);
  const moreBtn = h("button", { type: "button", class: "link-btn more-btn", "aria-expanded": String(!moreBox.hidden),
    text: moreBox.hidden ? t("more_filters") : t("fewer_filters"),
    onclick: () => { moreBox.hidden = !moreBox.hidden; store("inbox.more", !moreBox.hidden); moreBtn.textContent = moreBox.hidden ? t("more_filters") : t("fewer_filters"); moreBtn.setAttribute("aria-expanded", String(!moreBox.hidden)); } });

  const bulk = h("div", { class: "bulk", hidden: true });
  const empty = h("div", { class: "notice", hidden: true });
  const tbody = h("div", { class: "cards", role: "list" });
  const sentinel = h("div", { class: "sentinel" });
  const noRows = h("div", { class: "empty", hidden: true, text: t("no_rows") });

  add(root,
    h("section", { class: "inbox-head" },
      h("div", { class: "inbox-head-row" }, headline, exportMenu),
      progress),
    h("section", { class: "filters" },
      h("div", { class: "row wrap gap filters-main" }, methodSeg, bandSeg, h("div", { class: "search-wrap" }, icon("search"), qIn), moreBtn),
      moreBox),
    bulk, empty,
    h("div", { class: "cards-wrap" }, tbody, noRows, sentinel),
    h("p", { class: "kbd muted small", text: t("kbd_hint") }),
  );
  const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) more(); }, { rootMargin: "600px" });
  io.observe(sentinel);

  // ---------------------------------------------------------------- data
  async function load(resetScroll) {
    renderPools();
    tbody.replaceChildren(h("div", { class: "muted pad", text: t("loading") }));
    let entry;
    try {
      entry = await loadList(f.pool);
    } catch (e) {
      if (alive()) tbody.replaceChildren(h("div", { class: "err pad", text: errText(e) }));
      return;
    }
    if (!alive()) return;
    items = entry.items;
    renderPools();
    renderChambers();
    apply(resetScroll ? 0 : null);
  }

  function renderPools() {
    const pools = (S.meta && S.meta.pools) || [];
    clear(poolSel);
    for (const p of pools) poolSel.append(opt(p.pool, poolLabel(p.pool)));
    poolSel.append(opt("all", poolLabel("all")));
    if (pools.length && ![...poolSel.options].some((o) => o.value === f.pool)) f.pool = defaultPool();
    poolSel.value = f.pool;
    const p = pools.find((x) => x.pool === f.pool);
    renderHeadline(p);
    if (p) {
      progress.hidden = !(p.scored > 0 && p.scored < p.n);
      if (!progress.hidden) {
        add(clear(progress), h("div", { class: "bar" }, h("i", { style: `width:${(100 * p.scored / p.n).toFixed(1)}%` })),
          h("span", { class: "small muted", text: t("scoring_progress", { done: num(p.scored), n: num(p.n) }) }));
      }
    }
  }

  function renderHeadline(p) {
    const n = p ? p.n : items.length;
    const high = items.filter((r) => bandOf(r) === "high");
    const done = high.filter((r) => r.summary_de === "approved" && r.summary_fr === "approved").length;
    add(clear(headline),
      h("p", { class: "eyebrow", text: poolEyebrow(f.pool) }),
      h("h1", { text: high.length ? t("head_matter", { k: num(high.length) }) : poolLabel(f.pool) }),
      h("p", { class: "lead-l", text: t("head_from", { n: num(n) }) }),
      high.length ? h("div", { class: "done-progress" },
        h("span", { class: "bar" }, h("i", { style: `width:${(100 * done / high.length).toFixed(1)}%` })),
        h("span", { class: "muted", text: t("head_done_short", { a: num(done) }) })) : null);
  }

  function renderChambers() {
    const counts = new Map();
    for (const r of items) counts.set(r.chamber || "?", (counts.get(r.chamber || "?") || 0) + 1);
    clear(chSel).append(opt("", t("chamber_all")));
    for (const [c, n] of [...counts].sort((a, b) => b[1] - a[1])) chSel.append(opt(c, `${c} (${num(n)})`));
    if (f.ch && !counts.has(f.ch)) f.ch = "";
    chSel.value = f.ch;
  }

  function renderBands(base) {
    const n = { all: base.length, high: 0, medium: 0, low: 0, none: 0 };
    for (const r of base) n[bandOf(r)]++;
    clear(bandSeg);
    for (const b of ["all", "high", "medium", "low", "none"]) {
      // like the design, the tabs are just the bands; "all" only shows for an old link that still asks for it
      if (b === "all" && f.band !== "all") continue;
      if (b === "none" && !n.none && f.band !== "none") continue;
      if (b !== "all" && b !== "none" && !n[b] && f.band !== b && n.none === n.all) continue;
      bandSeg.append(h("button", { type: "button", class: `seg-btn band-${b} ${f.band === b ? "on" : ""}`, "aria-pressed": f.band === b ? "true" : "false",
        onclick: () => { f.band = b; apply(0); } }, h("i", { class: "sw" }), b === "none" && getMethod() === "relevance" ? t("rel_outside") : t("band_" + b), h("span", { class: "n", text: num(n[b]) })));
    }
  }

  // ---------------------------------------------------------------- filtering + sorting
  function matches(r, ignoreBand) {
    if (!ignoreBand && f.band !== "all") {
      if (bandOf(r) !== f.band) return false;
    }
    if (f.ch && (r.chamber || "?") !== f.ch) return false;
    if (f.lg && r.language !== f.lg) return false;
    const st = [r.summary_de, r.summary_fr].filter(Boolean);
    switch (f.sum) {
      case "none": if (st.length) return false; break;
      case "any": if (!st.length) return false; break;
      case "generated": case "edited": case "approved": if (!st.includes(f.sum)) return false; break;
      case "open": if (!st.length || st.every((s) => s === "approved")) return false; break;
    }
    if (f.ov === "rel" && r.override !== 1) return false;
    if (f.ov === "irr" && r.override !== 0) return false;
    if (f.ov === "none" && r.override != null) return false;
    if (f.q) {
      const hay = r._hay || (r._hay = fold([r.case_number, r.title, r.subject_area, r.explanation_de, r.explanation_fr, r.chamber].filter(Boolean).join(" ")));
      for (const w of fold(f.q).split(/\s+/).filter(Boolean)) if (!hay.includes(w)) return false;
    }
    return true;
  }

  function sortKey() {
    if (f.sort) return [f.sort, f.dir || (f.sort === "case" ? "asc" : "desc")];
    return items.some((r) => scoreOf(r) != null) ? ["score", "desc"] : ["date", "desc"];
  }

  function apply(scrollTo) {
    if (!alive()) return;
    store("inbox.prefs", { pool: f.pool, sort: f.sort, dir: f.dir });
    const base = items.filter((r) => matches(r, true));
    renderBands(base);
    rows = base.filter((r) => f.band === "all" || matches(r, false));
    const [key, dir] = sortKey();
    const sgn = dir === "asc" ? 1 : -1;
    const val = {
      score: (r) => (scoreOf(r) == null ? -1 : scoreOf(r)),
      case: (r) => caseKey(r.case_number),
      date: (r) => r.decision_date || "",
      pub: (r) => r.published_date || "",
    }[key];
    rows.sort((a, b) => {
      const va = val(a), vb = val(b);
      if (va < vb) return -sgn; if (va > vb) return sgn;
      if (key === "score") {  // same tie-break as the triage stage and the exports
        const d = view(b).tie - view(a).tie;
        if (d) return d;
      }
      return (b.decision_date || "").localeCompare(a.decision_date || "") || caseKey(a.case_number).localeCompare(caseKey(b.case_number));
    });
    sortSel.value = SORTS.some(([k, d]) => k === key && d === dir) ? `${key}:${dir}` : "score:desc";
    const scored = items.some((r) => scoreOf(r) != null);
    empty.hidden = scored || !items.length;
    if (!empty.hidden) add(clear(empty), h("b", { text: t("no_triage_title") }), " ", h("span", { text: t("no_triage_body") }));
    noRows.hidden = rows.length > 0 || !items.length;
    clear(tbody); shown = 0; cursor = -1;
    more();
    renderBulk();
    const qs = new URLSearchParams(Object.entries(f).filter(([k, v]) => v && v !== DEFAULTS[k] && !(k === "pool" && v === defaultPool()))).toString();
    const hash = "#/" + (qs ? "?" + qs : "");
    if (location.hash !== hash) history.replaceState(null, "", hash);
    S.order = { ids: rows.map((r) => r.id), route: hash, label: poolLabel(f.pool) };
    if (scrollTo != null) window.scrollTo(0, scrollTo);
  }

  function more() {
    const end = Math.min(rows.length, shown + PAGE);
    const frag = document.createDocumentFragment();
    for (let i = shown; i < end; i++) frag.append(rowEl(rows[i], i));
    tbody.append(frag);
    shown = end;
  }

  function rowEl(r, i) {
    const v = view(r);
    const reason = v.method === "relevance"
      ? (v.band === "outside" ? t("rel_outside") : [v.court_action ? t("ca_" + v.court_action) : null, v.verdict ? t("vd_" + v.verdict) : null].filter(Boolean).join(" · "))
      : dropCase(r["explanation_" + getLang()] || r["explanation_" + sumLang()] || r.explanation_de || r.explanation_fr || "", r.case_number);
    const href = `#/d/${encodeURIComponent(r.id)}`;
    const band = bandOf(r);
    const card = h("div", { class: `rcard band-${band} ${r.override === 0 ? "dim" : ""} ${selected.has(r.id) ? "sel" : ""}`, role: "listitem", dataset: { i, id: r.id },
      onclick: (e) => {
        // the title and Read links open the ruling themselves; keep the place in the list for coming back
        if (e.target.closest("a")) { if (!e.ctrlKey && !e.metaKey) saveScroll(); return; }
        if (e.target.closest("input,button,label")) return;
        openRow(r, e);
      },
      // load the ruling while the pointer rests on its row: the click then opens it without a wait
      onpointerenter: () => { clearTimeout(card._pre); card._pre = setTimeout(() => prefetchDecision(r.id), 80); },
      onpointerleave: () => clearTimeout(card._pre),
      onpointerdown: () => prefetchDecision(r.id) });
    const title = r.title || r.subject_area || "—";
    const meta = [r.case_number, t("decided", { d: fmtDate(r.decision_date) }), r.published_date ? t("published", { d: fmtDate(r.published_date) }) : null,
      { de: "Deutsch", fr: "Français", it: "Italiano" }[r.language] || (r.language || "").toUpperCase()].filter(Boolean);
    const done = r.summary_de === "approved" && r.summary_fr === "approved";
    add(card,
      h("label", { class: "rc-sel", title: t("select_all") }, h("input", { type: "checkbox", "aria-label": r.case_number, checked: selected.has(r.id),
        onchange: (e) => { e.target.checked ? selected.add(r.id) : selected.delete(r.id); card.classList.toggle("sel", e.target.checked); renderBulk(); } })),
      scoreBadge(v.score, band === "none" ? null : band, true),
      h("div", { class: "rc-body" },
        h("div", { class: "rc-level" }, band === "none" ? h("span", { text: v.method === "relevance" ? t("rel_outside") : t("not_scored") }) : null,
          done ? h("span", { class: "rc-done" }, icon("check", "ic tiny"), t("sum_approved")) : null,
          verdictBadge(r.override),
          r.starred ? h("span", { class: "tag tag-star", title: t("tag_star_tip"), text: t("tag_star") }) : null,
          r.labelled ? h("span", { class: "tag tag-lab", title: t("tag_labelled_tip"), text: t("tag_labelled") }) : null,
          r.example ? h("span", { class: "tag tag-ex", title: t("tag_example_tip"), text: t("tag_example") }) : null,
          r.source === "manual" ? h("span", { class: "tag", text: t("tag_manual") }) : null),
        h("a", { class: "rc-title", href, text: title }),
        reason ? h("p", { class: "rc-reason", title: reason, text: reason }) : null,
        h("div", { class: "rc-meta" }, h("span", { class: "case", text: meta[0] }), h("span", { text: " · " + meta.slice(1).join(" · ") }))),
      h("a", { class: "btn-pill soft rc-read", href, text: t("read") }));
    return card;
  }

  function openRow(r, e) {
    const href = `#/d/${encodeURIComponent(r.id)}`;
    if (e && (e.ctrlKey || e.metaKey)) { window.open(href, "_blank"); return; }
    saveScroll();
    location.hash = href;
  }
  function saveScroll() {
    try { sessionStorage.setItem("suva.inboxScroll", String(window.scrollY)); } catch (_) { /* ignore */ }
  }

  // ---------------------------------------------------------------- bulk + export
  function renderBulk() {
    bulk.hidden = !selected.size;
    if (!selected.size) return;
    add(clear(bulk),
      h("b", { text: t("selected", { n: num(selected.size) }) }),
      S.meta && S.meta.modules && S.meta.modules.summarize === false ? null
        : h("button", { type: "button", class: "btn primary small", onclick: async () => {
          try { const js = await startJobs([...selected], "summarize"); toast(t("jobs_started", { n: js.length }), "ok"); } catch (e) { toast(errText(e), "err"); }
        } }, icon("spark"), t("summarise_selected")),
      h("button", { type: "button", class: "btn small", onclick: () => exportView("xlsx", true) }, icon("download"), t("export_selected")),
      h("button", { type: "button", class: "link-btn", text: t("clear_selection"), onclick: () => { selected.clear(); apply(window.scrollY); } }));
  }

  async function exportView(format, onlySelected) {
    try {
      const order = (onlySelected ? rows.filter((r) => selected.has(r.id)) : rows).map((r) => r.id);
      saveBlob(await api("/api/export/list", { method: "POST", blob: true,
        body: { ids: order, format, lang: sumLang(), name: "BG_Urteile_" + f.pool } }));
    } catch (e) { toast(errText(e), "err"); }
  }
  async function download(url, none) {
    try { saveBlob(await api(url, { blob: true })); } catch (e) { toast(none && e.status === 404 ? none : errText(e), "err"); }
  }

  // ---------------------------------------------------------------- keyboard
  function onKey(e) {
    if (e.target.closest("input,textarea,select") && e.key !== "Escape") return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "/") { e.preventDefault(); qIn.focus(); return; }
    if (e.key === "Escape") { qIn.blur(); return; }
    const trs = tbody.querySelectorAll("[data-i]");
    if (!trs.length) return;
    if (e.key === "j") cursor = Math.min(trs.length - 1, cursor + 1);
    else if (e.key === "k") cursor = Math.max(0, cursor - 1);
    else if (e.key === "Enter" && cursor >= 0) { openRow(rows[cursor]); return; }
    else if (e.key === "x" && cursor >= 0) { trs[cursor].querySelector("input").click(); return; }
    else return;
    e.preventDefault();
    trs.forEach((tr) => tr.classList.remove("cursor"));
    trs[cursor].classList.add("cursor");
    trs[cursor].scrollIntoView({ block: "nearest" });
  }
  document.addEventListener("keydown", onKey);

  const refresh = async () => {
    try {
      const entry = await loadList(f.pool, { force: true });
      if (!alive()) return;
      const keep = shown;
      items = entry.items; renderPools(); renderChambers(); apply(null);
      while (shown < Math.min(keep, rows.length)) more();
    } catch (_) { /* keep old */ }
  };
  offs.push(on("data-changed", refresh));
  offs.push(on("job-finished", refresh));
  offs.push(on("meta", () => alive() && (renderPools(), renderMethod())));
  offs.push(on("method-changed", () => { if (alive()) { renderMethod(); renderHeadline((S.meta && S.meta.pools || []).find((x) => x.pool === f.pool)); apply(0); } }));
  renderMethod();

  let restore = null;
  try { restore = Number(sessionStorage.getItem("suva.inboxScroll")); sessionStorage.removeItem("suva.inboxScroll"); } catch (_) { /* ignore */ }
  load(false).then(() => {
    if (restore && alive()) {
      while (shown < rows.length && tbody.offsetHeight < restore + window.innerHeight) more();
      window.scrollTo(0, restore);
    }
    ready();
  });

  return () => { io.disconnect(); document.removeEventListener("keydown", onKey); offs.forEach((o) => o()); };
}

// ------------------------------------------------------------------ shared small widgets
function fold(s) { return String(s).normalize("NFKD").replace(/[̀-ͯ]/g, "").toLocaleLowerCase(); }
export function opt(value, label) { return h("option", { value, text: label }); }

export function scoreBadge(score, band, big) {
  if (score == null) return h("span", { class: `score none ${big ? "big" : ""}`, title: t("not_scored"), text: "–" });
  const b = band || "low";
  return h("span", { class: `score band-${b} ${big ? "big" : ""}`, title: `${t("col_score")} ${Math.round(score)} · ${t("band_short_" + b)}` },
    h("b", { text: Math.round(score) }),
    h("i", { class: "meter" }, h("i", { style: `width:${Math.max(3, Math.min(100, score))}%` })));
}

export function sumPills(r) {
  return h("span", { class: "pills" }, ["de", "fr"].map((l) => {
    const st = r["summary_" + l];
    return h("span", { class: `pill sum-${st || "none"}`, title: `${l.toUpperCase()}: ${st ? t("sum_" + st) : t("sum_missing")}` },
      st === "approved" ? icon("check", "ic tiny") : st === "edited" ? icon("edit", "ic tiny") : null, l.toUpperCase());
  }));
}

export function verdictBadge(ov) {
  if (ov === 1) return h("span", { class: "verdict yes" }, icon("check", "ic tiny"), t("rel_yes"));
  if (ov === 0) return h("span", { class: "verdict no" }, icon("x", "ic tiny"), t("rel_no"));
  return null;
}

export function menu(label, ic, entries) {
  const panel = h("div", { class: "menu-panel", hidden: true, role: "menu" });
  const btn = h("button", { type: "button", class: "btn", "aria-haspopup": "true",
    onclick: (e) => { e.stopPropagation(); panel.hidden = !panel.hidden; } }, icon(ic), h("span", { class: "btn-label", text: label }), icon("down", "ic tiny"));
  for (const [text, fn] of entries) panel.append(h("button", { type: "button", role: "menuitem", text, onclick: () => { panel.hidden = true; fn(); } }));
  const close = (e) => { if (!panel.isConnected) { document.removeEventListener("click", close); return; } if (!panel.contains(e.target)) panel.hidden = true; };
  document.addEventListener("click", close);
  return h("div", { class: "menu", onkeydown: (e) => { if (e.key === "Escape" && !panel.hidden) { e.stopPropagation(); panel.hidden = true; btn.focus(); } } }, btn, panel);
}
