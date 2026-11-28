// Validation on Suva's own lists: per labelled quarter, how many listed decisions are in our top 30 / top 50?
import { h, add, clear, api, fmtDate } from "./util.js";
import { t, num } from "./i18n.js";
import { S, errText } from "./state.js";
import { scoreBadge, verdictBadge } from "./inbox.js";

export function mount(root, params) {
  const gen = S.gen;
  const out = h("div", { class: "val" }, h("div", { class: "muted pad", text: t("loading") }));
  let view = params.view === "top" ? "top" : "listed";
  add(root, h("h2", { class: "view-h", text: t("val_title") }), h("p", { class: "muted lead", text: t("val_intro") }), out);

  async function load() {
    let r;
    try { r = await api("/api/validation?pool=train"); }
    catch (e) { if (gen === S.gen) add(clear(out), h("div", { class: "err pad", text: errText(e) })); return; }
    if (gen !== S.gen) return;
    clear(out);
    if (!r.quarters.length) { out.append(h("p", { class: "muted", text: t("val_none") })); return; }
    if (r.quarters.every((q) => !q.scored)) out.append(h("div", { class: "notice", text: t("val_unscored") }));

    // headline: one card per quarter, the challenge's two numbers first
    const cards = h("div", { class: "val-cards" });
    for (const q of r.quarters) {
      const at = Object.fromEntries(q.at_k.map((x) => [x.k, x.hits]));
      cards.append(h("section", { class: "card val-card" },
        h("div", { class: "val-q" }, h("b", { text: qLabel(q.quarter) }),
          h("span", { class: "muted small", text: t("val_cands", { n: num(q.candidates), l: q.listed }) })),
        h("div", { class: "val-nums" },
          kpi(at[30], q.listed, t("in_top", { k: 30 }), true),
          kpi(at[50], q.listed, t("in_top", { k: 50 })),
          kpi(at[100], q.listed, t("in_top", { k: 100 }))),
        q.curve.length && q.scored ? curve(q) : null,
        q.not_in_pool.length ? h("p", { class: "small muted", text: t("val_not_bger", { n: q.not_in_pool.length, x: q.not_in_pool.join("; ") }) }) : null));
    }
    out.append(cards);

    // detail table, per quarter: Suva's listed decisions with our rank, or our top 50 with Suva's verdict
    const seg = h("div", { class: "seg", role: "group" },
      [["listed", t("val_view_listed")], ["top", t("val_view_top")]].map(([k, label]) =>
        h("button", { type: "button", class: `seg-btn ${view === k ? "on" : ""}`, "aria-pressed": String(view === k), text: label,
          onclick: () => { view = k; history.replaceState(null, "", "#/validation" + (k === "top" ? "?view=top" : "")); load(); } })));
    out.append(h("div", { class: "row gap wrap val-switch" }, h("h3", { text: t("val_detail") }), seg));
    const grid = h("div", { class: "val-tables" });
    for (const q of r.quarters) grid.append(table(q));
    out.append(grid);
  }

  function qLabel(q) { return t("quarter_label", { q: q.replace(" Q", " · Q") }); }

  function kpi(hits, of, label, key) {
    const pct = of ? Math.round((100 * hits) / of) : 0;
    return h("div", { class: `kpi ${key ? "key" : ""}` },
      h("div", { class: "kpi-n" }, h("b", { text: hits }), h("span", { text: ` / ${of}` })),
      h("div", { class: "kpi-l", text: label }),
      h("div", { class: "bar" }, h("i", { style: `width:${pct}%` })));
  }

  function openRuling(id, ev) {
    const href = `#/d/${encodeURIComponent(id)}`;
    if (ev && (ev.ctrlKey || ev.metaKey)) window.open(href, "_blank"); else location.hash = href;
  }

  function table(q) {
    const rows = view === "top" ? q.top : q.labelled;
    const tb = h("tbody", {}, rows.map((e) => h("tr", { class: view === "top" ? (e.listed ? "hit" : "") : (!e.rank || e.rank <= 50 ? "" : "miss"),
      // the case and title are real links (keyboard, new tab); a click anywhere else on the row opens it too
      onclick: (ev) => { if (ev.target.closest("a")) return; openRuling(e.id, ev); },
      onauxclick: (ev) => { if (ev.button === 1 && !ev.target.closest("a")) openRuling(e.id, { metaKey: true }); } },
      h("td", { class: "num-cell" }, e.rank ? h("b", { text: e.rank }) : h("span", { class: "muted", text: t("not_ranked") })),
      h("td", {}, scoreBadge(e.score, e.band)),
      h("td", {}, h("a", { class: "case", href: `#/d/${encodeURIComponent(e.id)}`, text: e.case_number }),
        h("div", { class: "muted small", text: fmtDate(e.decision_date) })),
      h("td", { class: "val-title" }, h("a", { class: "row-link", href: `#/d/${encodeURIComponent(e.id)}`, text: e.title || e.case_number })),
      h("td", {}, view === "top" ? (e.listed ? h("span", { class: "tag tag-lab", text: t("tag_labelled") }) : h("span", { class: "muted small", text: t("val_not_listed") }))
        : !e.rank || e.rank <= 50 ? null : h("span", { class: "tag tag-miss", text: t("missed") }),
      verdictBadge(e.override)))));
    return h("section", { class: "card val-table" },
      h("div", { class: "res-head" }, h("b", { text: qLabel(q.quarter) }),
        view === "top" ? h("span", { class: "muted small", text: t("val_top_hint", { n: q.top.filter((e) => e.listed).length }) }) : null),
      h("div", { class: "table-wrap flat" }, h("table", { class: "grid compact" },
        h("thead", {}, h("tr", {}, [t("rank"), t("col_score"), t("col_case"), t("col_subject_short"), ""].map((x) => h("th", { text: x })))), tb)));
  }

  // cumulative hits vs. list length; single series, so no legend — the card names it
  function curve(q) {
    const W = 660, H = 150, L = 30, B = 22, T = 10, R = 10;
    const n = q.curve.length, max = Math.max(1, q.listed);
    const x = (k) => L + ((k - 1) / Math.max(1, n - 1)) * (W - L - R);
    const y = (v) => T + (1 - v / max) * (H - T - B);
    const ns = "http://www.w3.org/2000/svg";
    const el = (tag, attrs, text) => { const e = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text != null) e.textContent = text; return e; };
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "curve", role: "img", "aria-label": t("curve_title") });
    for (const v of [0, max]) {
      svg.append(el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), class: "grid-l" }));
      svg.append(el("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end", class: "ax" }, String(v)));
    }
    for (const k of [30, 50]) if (k <= n) {
      svg.append(el("line", { x1: x(k), x2: x(k), y1: T, y2: H - B, class: "ref-l" }));
      svg.append(el("text", { x: x(k) + (k === 30 ? -3 : 3), y: H - B + 14, "text-anchor": k === 30 ? "end" : "start", class: "ax" }, String(k)));
    }
    svg.append(el("text", { x: W - R, y: H - B + 14, "text-anchor": "end", class: "ax" }, `${t("curve_x")} ${n}`));
    svg.append(el("path", { d: q.curve.map((v, i) => `${i ? "L" : "M"}${x(i + 1).toFixed(1)},${y(v).toFixed(1)}`).join(""), class: "line" }));
    const cross = el("line", { x1: 0, x2: 0, y1: T, y2: H - B, class: "cross", visibility: "hidden" });
    const dot = el("circle", { r: 4, class: "dot", visibility: "hidden" });
    svg.append(cross, dot);
    const tip = h("div", { class: "tip", hidden: true });
    svg.addEventListener("mousemove", (e) => {
      const box = svg.getBoundingClientRect();
      const px = ((e.clientX - box.left) / box.width) * W;
      const k = Math.min(n, Math.max(1, Math.round(1 + ((px - L) / (W - L - R)) * (n - 1))));
      const v = q.curve[k - 1];
      for (const a of ["x1", "x2"]) cross.setAttribute(a, x(k));
      cross.setAttribute("visibility", "visible");
      dot.setAttribute("cx", x(k)); dot.setAttribute("cy", y(v)); dot.setAttribute("visibility", "visible");
      tip.hidden = false; tip.textContent = t("curve_tip", { k, v, n: max });
      tip.style.left = `${(x(k) / W) * 100}%`; tip.style.top = `${(y(v) / H) * 100}%`;
    });
    svg.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); tip.hidden = true; });
    return h("div", { class: "curve-wrap" }, h("div", { class: "lbl", text: t("curve_title") }), svg, tip);
  }

  load();
}
