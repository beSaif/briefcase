// Knowledge base: full-text search over all rulings, generated summaries and Suva's own summaries.
import { h, clear, icon, api, fmtDate, marked, debounce } from "./util.js";
import { t, poolLabel, num } from "./i18n.js";
import { S, errText } from "./state.js";
import { scoreBadge, sumPills, opt } from "./inbox.js";

const PAGE = 10;
const TRIES = ["Art. 6 UVG Kausalität", "Integritätsentschädigung", "8C_178/2025"];
const BGER = "https://search.bger.ch/ext/eurospider/live/de/php/aza/http/index.php?lang=de&type=simple_query&top_subcollection_aza=all&query_words=";

// "8C 178/2025", "8c.178/2025" -> "8C_178/2025"; null if the text is not a case number
function caseNumberOf(q) {
  const m = /^\s*(\d+)\s*([A-Za-z])[\s_.]*(\d+)\s*\/\s*(\d{4})\s*$/.exec(q || "");
  return m ? `${m[1]}${m[2].toUpperCase()}_${m[3]}/${m[4]}` : null;
}

// decision dates the crawled collections cover
function coverage() {
  const pools = (S.meta && S.meta.pools) || [];
  const from = pools.map((p) => p.decided_from).filter(Boolean).sort()[0];
  const to = pools.map((p) => p.decided_to).filter(Boolean).sort().pop();
  return { from: from ? fmtDate(from) : "…", to: to ? fmtDate(to) : "…" };
}

export function mount(root, params) {
  const qIn = h("input", { type: "search", class: "find-input", value: params.q || "", placeholder: t("search_ph"), "aria-label": t("search_title") });
  const poolSel = h("select", { "aria-label": t("search_in") }, opt("all", poolLabel("all")));
  for (const p of (S.meta && S.meta.pools) || []) poolSel.append(opt(p.pool, poolLabel(p.pool)));
  poolSel.value = params.pool || "all";
  const out = h("div", { class: "find-out" });
  const head = h("div", { class: "find-head" },
    h("h2", { class: "view-h", text: t("search_title") }),
    h("p", { class: "lead", text: t("find_intro") }));
  const form = h("form", { class: "find-bar", role: "search", onsubmit: (e) => { e.preventDefault(); go(); } },
    icon("search"), qIn, h("button", { class: "btn primary", type: "submit" }, t("lookup")));
  const help = h("p", { class: "find-help muted small", text: t("search_help") });
  const page = h("div", { class: "finder" }, head, form, help, out);
  root.append(page);
  poolSel.onchange = go;
  qIn.addEventListener("input", debounce(() => { if (qIn.value.trim().length >= 3) go(); }, 450));

  let seq = 0;
  const setMode = (m) => { page.dataset.mode = m; };

  async function go() {
    const q = qIn.value.trim();
    history.replaceState(null, "", "#/search?" + new URLSearchParams({ q, pool: poolSel.value }));
    if (!q) { intro(); return; }
    const my = ++seq;
    setMode("results");
    clear(out).append(h("div", { class: "muted pad", text: t("loading") }));
    const caseNo = caseNumberOf(q);
    let r;
    // a case number goes in its canonical form so the server's exact-number match catches "8c 178/2025" too
    try { r = await api(`/api/search?q=${encodeURIComponent(caseNo || q)}&pool=${encodeURIComponent(poolSel.value)}`); }
    catch (e) { if (my === seq) clear(out).append(h("div", { class: "err pad", text: errText(e) })); return; }
    if (my !== seq) return;
    clear(out);
    if (r.error) out.append(h("div", { class: "err small", text: r.error }));
    // a case number Briefcase doesn't have: say why, and where to read it
    if (caseNo && !r.judgements.some((j) => j.exact)) {
      out.append(h("p", { class: "find-missing" },
        h("span", { class: "case", text: caseNo }), " ", t("missing", coverage()), " ",
        h("a", { href: BGER + encodeURIComponent(caseNo), target: "_blank", rel: "noopener noreferrer" }, t("open_bger"), " ", icon("ext", "ic tiny"))));
    }
    if (!r.judgements.length && !r.summaries.length && !r.examples.length) {
      if (!caseNo) out.append(h("p", { class: "muted pad", text: t("search_empty") }));
      return;
    }
    out.append(results(r));
  }

  function results(r) {
    const total = r.total || r.judgements.length;
    const tabs = [
      [t("res_judgements"), total, r.judgements.map(judgementHit), r.judgements.length < total ? t("hits_shown", { n: num(total), k: r.judgements.length }) : null],
      [t("res_summaries"), r.summaries.length, r.summaries.map(summaryHit), null],
      [t("res_examples"), r.examples.length, r.examples.map(exampleHit), null],
    ];
    let active = tabs.find((x) => x[2].length) || tabs[0];
    let limit = PAGE;
    const list = h("div", { class: "find-list" });
    const bar = h("div", { class: "find-tabs", role: "tablist", "aria-label": t("search_title") });
    const show = () => {
      clear(bar).append(...tabs.map((tab) => h("button", { type: "button", role: "tab", class: "chip-tab", "aria-selected": String(tab === active),
        onclick: () => { active = tab; limit = PAGE; show(); } }, `${tab[0]} · ${num(tab[1])}`)));
      const rows = active[2];
      const rest = rows.length - limit;
      clear(list).append(...(rows.length ? rows.slice(0, limit) : [h("div", { class: "muted pad", text: t("search_empty") })]),
        rest > 0 || active[3] ? h("div", { class: "find-foot row gap wrap" },
          rest > 0 ? h("button", { type: "button", class: "btn", onclick: () => { limit += PAGE; show(); } },
            t("more_hits", { k: Math.min(PAGE, rest) })) : null,
          h("span", { class: "grow" }),
          active[3] && rest <= 0 ? h("span", { class: "muted small", text: active[3] }) : null) : null);
    };
    show();
    return h("div", {}, h("div", { class: "find-toolbar" }, bar, h("span", { class: "grow" }),
      h("label", { class: "find-pool muted small" }, t("search_in"), poolSel)), list);
  }

  function judgementHit(r) {
    return h("a", { class: "hit-row", href: `#/d/${encodeURIComponent(r.id)}` },
      h("div", { class: "row gap wrap" }, scoreBadge(r.score, r.band), h("b", { class: "case", text: r.case_number }),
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
    seq++;
    setMode("start");
    clear(out).append(
      h("div", { class: "find-tries" }, h("span", { class: "muted", text: t("try") }),
        TRIES.map((x) => h("button", { type: "button", class: caseNumberOf(x) ? "try case" : "try", text: x,
          onclick: () => { qIn.value = x; go(); } }))),
      h("div", { class: "find-cover" }, icon("book"),
        h("span", {}, h("b", { text: t("cover_label") }), " ",
          t("cover_text", { n: num(S.meta ? S.meta.counts.decisions : 0), ...coverage() }), t("cover_tail"))));
  }

  if (qIn.value) go(); else intro();
  setTimeout(() => qIn.focus(), 0);
}
