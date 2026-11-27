// Triage inbox: every decision of a period, sortable and filterable client-side (2,000+ rows, instant).
import { h, add, clear, icon, api, saveBlob, fmtDate, debounce, store, caseKey } from "./util.js";
import { t, getLang, poolLabel, num } from "./i18n.js";
import { S, on, loadList, startJobs, toast, errText, defaultPool } from "./state.js";

const PAGE = 150;
const DEFAULTS = { pool: "", q: "", band: "all", ch: "", lg: "", sum: "all", ov: "all", sort: "", dir: "" };
const SORTS = [["score", "desc"], ["date", "desc"], ["date", "asc"], ["case", "asc"], ["pub", "desc"]];

export function mount(root, params) {
  const gen = S.gen;
  const alive = () => gen === S.gen;
  // only period and sort order are remembered across visits; filters live in the URL (and the
  // decision view's "back" link), so nobody comes back to a list silently narrowed by an old filter
  const saved = store("inbox.prefs") || {};
  const f = { ...DEFAULTS, pool: saved.pool || "", sort: saved.sort || "", dir: saved.dir || "", ...params };
  if (!f.pool) f.pool = defaultPool();
  let items = [], rows = [], shown = 0, cursor = -1;
  const selected = new Set();
  const offs = [];

  // ---------------------------------------------------------------- skeleton
  const stats = h("div", { class: "stats" });
  const progress = h("div", { class: "progress", hidden: true });
  const poolSel = h("select", { class: "pool-select", "aria-label": t("period"), onchange: () => { f.pool = poolSel.value; f.ch = ""; selected.clear(); load(true); } });
  const qIn = h("input", { type: "search", class: "filter-q", placeholder: t("filter_text"), value: f.q, "aria-label": t("filter_text"),
    oninput: debounce(() => { f.q = qIn.value; apply(0); }, 120) });
  const bandSeg = h("div", { class: "seg band-seg", role: "group", "aria-label": t("col_score") });
  const chSel = h("select", { "aria-label": t("chamber"), onchange: () => { f.ch = chSel.value; apply(0); } });
  const lgSel = h("select", { "aria-label": t("language"), onchange: () => { f.lg = lgSel.value; apply(0); } },
    opt("", t("lang_all")), opt("de", "Deutsch"), opt("fr", "Français"), opt("it", "Italiano"));
  const sumSel = h("select", { "aria-label": t("summary"), onchange: () => { f.sum = sumSel.value; apply(0); } },
    opt("all", t("summary") + ": " + t("sum_all")), opt("none", t("sum_none")), opt("any", t("sum_any")),
    opt("generated", t("sum_generated")), opt("edited", t("sum_edited")), opt("open", t("sum_open")), opt("approved", t("sum_approved")));
  const ovSel = h("select", { "aria-label": t("verdict"), onchange: () => { f.ov = ovSel.value; apply(0); } },
    opt("all", t("verdict") + ": " + t("verdict_all")), opt("rel", t("verdict_rel")), opt("irr", t("verdict_irr")), opt("none", t("verdict_none")));
  // sort control for narrow screens, where the table header is hidden
  const sortSel = h("select", { class: "sort-select", "aria-label": t("sort_by"), onchange: () => { [f.sort, f.dir] = sortSel.value.split(":"); apply(0); } },
    SORTS.map(([k, d]) => opt(`${k}:${d}`, t(`sort_${k}_${d}`))));
  lgSel.value = f.lg; sumSel.value = f.sum; ovSel.value = f.ov;
  const reset = h("button", { type: "button", class: "link-btn", text: t("reset_filters"),
    onclick: () => { Object.assign(f, { ...DEFAULTS, pool: f.pool, sort: f.sort, dir: f.dir }); qIn.value = ""; lgSel.value = ""; sumSel.value = "all"; ovSel.value = "all"; chSel.value = ""; apply(0); } });
  const count = h("span", { class: "count" });

  const exportMenu = menu(t("export"), "download", [
    [t("export_view_xlsx"), () => exportView("xlsx")],
    [t("export_view_csv"), () => exportView("csv")],
    [t("export_top30"), () => download(`/api/export/list.xlsx?pool=${encodeURIComponent(f.pool)}&top=30&lang=${getLang()}`)],
    [t("export_approved_zip"), () => download(`/api/export/summaries.zip?pool=${encodeURIComponent(f.pool)}&author=${encodeURIComponent(store("author") || "")}`)],
  ]);

  const bulk = h("div", { class: "bulk", hidden: true });
  const empty = h("div", { class: "notice", hidden: true });
  const thead = h("thead");
  const tbody = h("tbody");
  const table = h("table", { class: "grid inbox-grid" }, thead, tbody);
  const sentinel = h("div", { class: "sentinel" });
  const noRows = h("div", { class: "empty", hidden: true, text: t("no_rows") });

  add(root,
    h("section", { class: "inbox-head" },
      h("div", { class: "row wrap gap" },
        h("label", { class: "period" }, h("span", { class: "muted", text: t("period") }), poolSel),
        stats, h("div", { class: "grow" }), exportMenu),
      progress),
    h("section", { class: "filters" },
      h("div", { class: "row wrap gap" }, h("div", { class: "search-wrap" }, icon("search"), qIn), bandSeg),
      h("div", { class: "row wrap gap" }, chSel, lgSel, sumSel, ovSel, sortSel, reset, h("div", { class: "grow" }), count)),
    bulk, empty,
    h("div", { class: "table-wrap" }, table, noRows, sentinel),
    h("p", { class: "kbd muted small", text: t("kbd_hint") }),
  );

  const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) more(); }, { rootMargin: "600px" });
  io.observe(sentinel);

  // ---------------------------------------------------------------- data
  async function load(resetScroll) {
    renderPools();
    tbody.replaceChildren(h("tr", {}, h("td", { colspan: 8, class: "muted pad", text: t("loading") })));
    let entry;
    try {
      entry = await loadList(f.pool);
    } catch (e) {
      if (alive()) tbody.replaceChildren(h("tr", {}, h("td", { colspan: 8, class: "err pad", text: errText(e) })));
      return;
    }
    if (!alive()) return;
    items = entry.items;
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
    clear(stats);
    if (p) {
      add(stats, h("span", { text: t("n_decisions", { n: num(p.n) }) }), sep(),
        h("span", { text: t("n_scored", { n: num(p.scored) }) }), sep(),
        h("span", { text: t("n_summarised", { n: num(p.summarised) }) }), sep(),
        h("span", { text: t("n_approved", { n: num(p.approved || 0) }) }),
        p.decided_from ? h("span", { class: "muted small range", text: t("decided_range", { a: fmtDate(p.decided_from), b: fmtDate(p.decided_to) }) }) : null);
      progress.hidden = !(p.scored > 0 && p.scored < p.n);
      if (!progress.hidden) {
        add(clear(progress), h("div", { class: "bar" }, h("i", { style: `width:${(100 * p.scored / p.n).toFixed(1)}%` })),
          h("span", { class: "small muted", text: t("scoring_progress", { done: num(p.scored), n: num(p.n) }) }));
      }
    }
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
    for (const r of base) n[r.score == null ? "none" : (r.band || "low")]++;
    clear(bandSeg);
    for (const b of ["all", "high", "medium", "low", "none"]) {
      if (b === "none" && !n.none && f.band !== "none") continue;
      if (b !== "all" && b !== "none" && !n[b] && f.band !== b && n.none === n.all) continue;
      bandSeg.append(h("button", { type: "button", class: `seg-btn band-${b} ${f.band === b ? "on" : ""}`, "aria-pressed": f.band === b ? "true" : "false",
        onclick: () => { f.band = b; apply(0); } }, h("i", { class: "sw" }), t("band_" + b), h("span", { class: "n", text: num(n[b]) })));
    }
  }

  // ---------------------------------------------------------------- filtering + sorting
  function matches(r, ignoreBand) {
    if (!ignoreBand && f.band !== "all") {
      if (f.band === "none" ? r.score != null : (r.score == null || (r.band || "low") !== f.band)) return false;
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
    return items.some((r) => r.score != null) ? ["score", "desc"] : ["date", "desc"];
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
      score: (r) => (r.score == null ? -1 : r.score),
      case: (r) => caseKey(r.case_number),
      date: (r) => r.decision_date || "",
      pub: (r) => r.published_date || "",
    }[key];
    rows.sort((a, b) => {
      const va = val(a), vb = val(b);
      if (va < vb) return -sgn; if (va > vb) return sgn;
      if (key === "score") {  // same tie-break as the triage stage and the exports
        const d = (b.llm_score || 0) - (a.llm_score || 0) || (b.rule_score || 0) - (a.rule_score || 0);
        if (d) return d;
      }
      return (b.decision_date || "").localeCompare(a.decision_date || "") || caseKey(a.case_number).localeCompare(caseKey(b.case_number));
    });
    sortSel.value = SORTS.some(([k, d]) => k === key && d === dir) ? `${key}:${dir}` : "score:desc";
    count.textContent = t("n_shown", { n: num(rows.length) });
    const scored = items.some((r) => r.score != null);
    empty.hidden = scored || !items.length;
    if (!empty.hidden) add(clear(empty), h("b", { text: t("no_triage_title") }), " ", h("span", { text: t("no_triage_body") }));
    noRows.hidden = rows.length > 0 || !items.length;
    renderHead(key, dir);
    clear(tbody); shown = 0; cursor = -1;
    more();
    renderBulk();
    const qs = new URLSearchParams(Object.entries(f).filter(([k, v]) => v && v !== DEFAULTS[k] && !(k === "pool" && v === defaultPool()))).toString();
    const hash = "#/" + (qs ? "?" + qs : "");
    if (location.hash !== hash) history.replaceState(null, "", hash);
    S.order = { ids: rows.map((r) => r.id), route: hash, label: poolLabel(f.pool) };
    if (scrollTo != null) window.scrollTo(0, scrollTo);
  }

  function renderHead(key, dir) {
    const th = (k, label, cls) => {
      if (!k) return h("th", { class: cls, text: label });
      const on = key === k;
      return h("th", { class: `sortable ${cls || ""} ${on ? "on" : ""}`, "aria-sort": on ? (dir === "asc" ? "ascending" : "descending") : "none" },
        h("button", { type: "button", onclick: () => {
          if (on) f.dir = dir === "asc" ? "desc" : "asc"; else { f.sort = k; f.dir = k === "case" ? "asc" : "desc"; }
          f.sort = k; apply(null);
        } }, label, icon(on && dir === "asc" ? "up" : "down", "ic sort-ic")));
    };
    const all = h("input", { type: "checkbox", "aria-label": t("select_all"), checked: rows.length > 0 && rows.every((r) => selected.has(r.id)),
      onchange: (e) => { for (const r of rows) e.target.checked ? selected.add(r.id) : selected.delete(r.id); apply(window.scrollY); } });
    thead.replaceChildren(h("tr", {},
      h("th", { class: "c-sel" }, all),
      th("score", t("col_score"), "c-score"),
      th("case", t("col_case"), "c-case"),
      th("date", t("col_date"), "c-date"),
      th("pub", t("col_pub"), "c-date c-pub"),
      th(null, t("col_subject"), "c-subj"),
      th(null, t("col_summary"), "c-sum"),
      th(null, t("col_verdict"), "c-ov")));
  }

  function more() {
    const end = Math.min(rows.length, shown + PAGE);
    const frag = document.createDocumentFragment();
    for (let i = shown; i < end; i++) frag.append(rowEl(rows[i], i));
    tbody.append(frag);
    shown = end;
  }

  function rowEl(r, i) {
    const reason = r["explanation_" + getLang()] || r.explanation_de || r.explanation_fr || "";
    const href = `#/d/${encodeURIComponent(r.id)}`;
    const tr = h("tr", { class: `${r.override === 0 ? "dim" : ""} ${selected.has(r.id) ? "sel" : ""}`, dataset: { i, id: r.id },
      onclick: (e) => { if (e.target.closest("input,a,button,label")) return; openRow(r, e); } });
    add(tr,
      h("td", { class: "c-sel" }, h("input", { type: "checkbox", "aria-label": r.case_number, checked: selected.has(r.id),
        onchange: (e) => { e.target.checked ? selected.add(r.id) : selected.delete(r.id); tr.classList.toggle("sel", e.target.checked); renderBulk(); } })),
      h("td", { class: "c-score" }, scoreBadge(r.score, r.band)),
      h("td", { class: "c-case" }, h("a", { href, class: "case", text: r.case_number }),
        h("div", { class: "tags" },
          h("span", { class: "muted small", text: [r.chamber, (r.language || "").toUpperCase()].filter(Boolean).join(" · ") }),
          h("span", { class: "muted small m-date", text: "· " + fmtDate(r.decision_date) }),
          r.starred ? h("span", { class: "tag tag-star", title: t("tag_star_tip"), text: t("tag_star") }) : null,
          r.labelled ? h("span", { class: "tag tag-lab", title: t("tag_labelled_tip"), text: t("tag_labelled") }) : null,
          r.example ? h("span", { class: "tag tag-ex", title: t("tag_example_tip"), text: t("tag_example") }) : null,
          r.source === "manual" ? h("span", { class: "tag", text: t("tag_manual") }) : null)),
      h("td", { class: "c-date", text: fmtDate(r.decision_date) }),
      h("td", { class: "c-date c-pub", text: fmtDate(r.published_date) }),
      h("td", { class: "c-subj" },
        h("div", { class: "subj" }, h("b", { text: r.title || r.subject_area || "—" }),
          r.subject_area && !(r.title || "").startsWith(r.subject_area) ? h("span", { class: "muted", text: " · " + r.subject_area }) : null),
        reason ? h("div", { class: "reason", title: reason, text: reason }) : null),
      h("td", { class: "c-sum" }, sumPills(r)),
      h("td", { class: "c-ov" }, verdictBadge(r.override)));
    return tr;
  }

  function openRow(r, e) {
    const href = `#/d/${encodeURIComponent(r.id)}`;
    if (e && (e.ctrlKey || e.metaKey)) { window.open(href, "_blank"); return; }
    try { sessionStorage.setItem("suva.inboxScroll", String(window.scrollY)); } catch (_) { /* ignore */ }
    location.hash = href;
  }

  // ---------------------------------------------------------------- bulk + export
  function renderBulk() {
    bulk.hidden = !selected.size;
    if (!selected.size) return;
    add(clear(bulk),
      h("b", { text: t("selected", { n: num(selected.size) }) }),
      h("button", { type: "button", class: "btn primary small", onclick: async () => {
        try { const js = await startJobs([...selected], "summarize"); toast(t("jobs_started", { n: js.length }), "ok"); } catch (e) { toast(errText(e), "err"); }
      } }, icon("spark"), t("summarise_selected")),
      h("button", { type: "button", class: "btn small", onclick: () => exportView("xlsx", true) }, icon("download"), t("export_selected")),
      h("button", { type: "button", class: "link-btn", text: t("clear_selection"), onclick: () => { selected.clear(); apply(window.scrollY); } }));
  }

  async function exportView(format, onlySelected) {
    try {
      const order = (onlySelected ? rows.filter((r) => selected.has(r.id)) : rows).map((r) => r.id);
      saveBlob(await api("/api/export/list", { method: "POST", blob: true,
        body: { ids: order, format, lang: getLang(), name: "BG_Urteile_" + f.pool } }));
    } catch (e) { toast(errText(e), "err"); }
  }
  async function download(url) {
    try { saveBlob(await api(url, { blob: true })); } catch (e) { toast(errText(e), "err"); }
  }

  // ---------------------------------------------------------------- keyboard
  function onKey(e) {
    if (e.target.closest("input,textarea,select") && e.key !== "Escape") return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "/") { e.preventDefault(); qIn.focus(); return; }
    if (e.key === "Escape") { qIn.blur(); return; }
    const trs = tbody.querySelectorAll("tr[data-i]");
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
  offs.push(on("meta", () => alive() && renderPools()));

  let restore = null;
  try { restore = Number(sessionStorage.getItem("suva.inboxScroll")); sessionStorage.removeItem("suva.inboxScroll"); } catch (_) { /* ignore */ }
  load(false).then(() => {
    if (restore && alive()) {
      while (shown < rows.length && tbody.offsetHeight < restore + window.innerHeight) more();
      window.scrollTo(0, restore);
    }
  });

  return () => { io.disconnect(); document.removeEventListener("keydown", onKey); offs.forEach((o) => o()); };
}

// ------------------------------------------------------------------ shared small widgets
function fold(s) { return String(s).normalize("NFKD").replace(/[̀-ͯ]/g, "").toLocaleLowerCase(); }
export function opt(value, label) { return h("option", { value, text: label }); }
function sep() { return h("span", { class: "sep", text: "·" }); }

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
  return h("div", { class: "menu" }, btn, panel);
}
