// Knowledge base: full-text search over all judgements, generated summaries and Suva's own summaries.
import { h, clear, icon, api, fmtDate, marked, debounce } from "./util.js";
import { t, poolLabel, num } from "./i18n.js";
import { S, errText } from "./state.js";
import { scoreBadge, sumPills, opt } from "./inbox.js";

export function mount(root, params) {
  const qIn = h("input", { type: "search", class: "big-search", value: params.q || "", placeholder: t("search_ph"), "aria-label": t("search_title") });
  const poolSel = h("select", { "aria-label": t("search_in") }, opt("all", poolLabel("all")));
  for (const p of (S.meta && S.meta.pools) || []) poolSel.append(opt(p.pool, poolLabel(p.pool)));
  poolSel.value = params.pool || "all";
  const out = h("div", { class: "results" });
  const form = h("form", { class: "search-form", onsubmit: (e) => { e.preventDefault(); go(); } },
    h("div", { class: "search-wrap big" }, icon("search"), qIn),
    poolSel, h("button", { class: "btn primary", type: "submit" }, t("lookup")));
  root.append(h("h2", { class: "view-h", text: t("search_title") }), form,
    h("p", { class: "small muted", text: t("search_help") }), out);
  poolSel.onchange = go;
  qIn.addEventListener("input", debounce(() => { if (qIn.value.trim().length >= 3) go(); }, 450));

  let seq = 0;
  async function go() {
    const q = qIn.value.trim();
    history.replaceState(null, "", "#/search?" + new URLSearchParams({ q, pool: poolSel.value }));
    if (!q) { intro(); return; }
    const my = ++seq;
    clear(out).append(h("div", { class: "muted pad", text: t("loading") }));
    let r;
    try { r = await api(`/api/search?q=${encodeURIComponent(q)}&pool=${encodeURIComponent(poolSel.value)}`); }
    catch (e) { if (my === seq) clear(out).append(h("div", { class: "err pad", text: errText(e) })); return; }
    if (my !== seq) return;
    clear(out);
    const total = r.total || r.judgements.length;
    const groups = [
      [t("res_judgements"), r.judgements.length < total ? t("n_hits_top", { n: num(total), k: r.judgements.length }) : t("n_hits", { n: num(total) }), r.judgements.map(judgementHit)],
      [t("res_summaries"), t("n_hits", { n: r.summaries.length }), r.summaries.map(summaryHit)],
      [t("res_examples"), t("n_hits", { n: r.examples.length }), r.examples.map(exampleHit)],
    ];
    const cols = h("div", { class: "res-cols" });
    for (const [title, cnt, els] of groups) {
      cols.append(h("section", { class: "res-group card" },
        h("div", { class: "res-head" }, h("b", { text: title }), h("span", { class: "muted small", text: cnt })),
        els.length ? h("div", { class: "res-list" }, els) : h("div", { class: "muted small pad", text: t("search_empty") })));
    }
    if (r.error) out.append(h("div", { class: "err small", text: r.error }));
    out.append(cols);
  }

  function judgementHit(r) {
    return h("a", { class: "hit-row", href: `#/d/${encodeURIComponent(r.id)}` },
      h("div", { class: "row gap" }, scoreBadge(r.score, r.band), h("b", { class: "case", text: r.case_number }),
        h("span", { class: "muted small", text: [fmtDate(r.decision_date), r.chamber, (r.language || "").toUpperCase()].filter(Boolean).join(" · ") }),
        h("div", { class: "grow" }), sumPills(r)),
      h("div", { class: "subj" }, h("b", { text: r.title || "" }), r.subject_area ? h("span", { class: "muted", text: " · " + r.subject_area }) : null),
      r.snippet ? h("div", { class: "snip" }, marked(r.snippet)) : null);
  }
  function summaryHit(s) {
    return h("a", { class: "hit-row", href: `#/d/${encodeURIComponent(s.id)}` },
      h("div", { class: "row gap" }, h("b", { class: "case", text: s.case_number }), h("span", { class: "pill", text: s.lang.toUpperCase() }),
        h("span", { class: `pill sum-${s.status}`, text: t("status_" + s.status) })),
      h("div", { class: "subj", text: s.title || "" }),
      h("div", { class: "snip" }, marked(s.snippet)));
  }
  function exampleHit(e) {
    const inner = [h("div", { class: "row gap" }, h("b", { class: "case", text: e.case_number }), h("span", { class: "pill", text: e.lang.toUpperCase() }),
      h("span", { class: "muted small", text: e.author || "" })),
    h("div", { class: "subj", text: e.title || "" }), h("div", { class: "snip" }, marked(e.snippet))];
    return e.decision_id ? h("a", { class: "hit-row", href: `#/d/${encodeURIComponent(e.decision_id)}` }, inner) : h("div", { class: "hit-row" }, inner);
  }

  function intro() {
    clear(out).append(h("p", { class: "muted", text: t("search_start", { n: num(S.meta ? S.meta.counts.decisions : 0) }) }));
  }

  if (qIn.value) go(); else intro();
  setTimeout(() => qIn.focus(), 0);
}
