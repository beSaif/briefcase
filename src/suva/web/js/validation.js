// "Nothing missed?": per labelled quarter, how many of Suva's listed decisions are in our top 30 / 50 / 100?
// One quarter at a time: a stats + curve card, then one full-width table (Suva's picks, or our top 50).
import { h, add, clear, api, fmtDate } from "./util.js";
import { t, num } from "./i18n.js";
import { S, errText } from "./state.js";
import { scoreBadge, verdictBadge } from "./inbox.js";

const CUTS = [30, 50, 100];

export function mount(root, params) {
  const gen = S.gen;
  let view = params.view === "top" ? "top" : "listed";
  let quarter = params.q || "";
  let data = null;

  const seg = h("div", { class: "seg", role: "group", "aria-label": t("quarter") });
  const intro = h("p", { class: "muted val-intro" });
  const out = h("div", { class: "val" }, h("div", { class: "muted pad", text: t("loading") }));
  add(root, h("div", { class: "val-head" }, h("h2", { class: "view-h", text: t("val_title") }), seg), intro, out);

  async function load() {
    let r;
    try { r = await api("/api/validation?pool=train"); }
    catch (e) { if (gen === S.gen) add(clear(out), h("div", { class: "err pad", text: errText(e) })); return; }
    if (gen !== S.gen) return;
    data = r;
    if (!r.quarters.some((q) => q.quarter === quarter)) quarter = r.quarters.length ? r.quarters[0].quarter : "";
    render();
  }

  function setHash() {
    const qs = new URLSearchParams();
    if (quarter && data && quarter !== data.quarters[0].quarter) qs.set("q", quarter);
    if (view === "top") qs.set("view", "top");
    const s = qs.toString();
    history.replaceState(null, "", "#/validation" + (s ? "?" + s : ""));
  }

  function render() {
    clear(out); clear(seg);
    if (!data.quarters.length) { out.append(h("p", { class: "muted", text: t("val_none") })); intro.textContent = ""; return; }
    for (const q of data.quarters) {
      const on = q.quarter === quarter;
      seg.append(h("button", { type: "button", class: `seg-btn ${on ? "on" : ""}`, "aria-pressed": String(on), text: qLabel(q.quarter),
        onclick: () => { if (!on) { quarter = q.quarter; setHash(); render(); } } }));
    }
    const q = data.quarters.find((x) => x.quarter === quarter);
    intro.textContent = t("val_intro", { n: num(q.candidates) });
    if (!q.scored) out.append(h("div", { class: "notice", text: t("val_unscored") }));

    const at = Object.fromEntries(q.at_k.map((x) => [x.k, x.hits]));
    out.append(h("section", { class: "card val-sum" },
      h("div", { class: "val-stats" },
        CUTS.map((k) => stat(at[k], q.listed, k)),
        q.not_in_pool.length ? h("p", { class: "small muted", text: t("val_not_bger", { n: q.not_in_pool.length, x: q.not_in_pool.join("; ") }) }) : null),
      q.curve.length && q.scored ? h("div", { class: "val-curve" }, curve(q, at)) : null));

    const vseg = h("div", { class: "seg mini", role: "group" },
      [["listed", t("val_view_listed")], ["top", t("val_view_top")]].map(([k, label]) =>
        h("button", { type: "button", class: `seg-btn ${view === k ? "on" : ""}`, "aria-pressed": String(view === k), text: label,
          onclick: () => { if (view !== k) { view = k; setHash(); render(); } } })));
    out.append(h("div", { class: "val-switch" }, h("h3", { text: t("val_detail") }), vseg), table(q));
  }

  function qLabel(q) { const [y, n] = q.split(" "); return `${n} ${y}`; }

  function stat(hits, of, k) {
    const pct = of ? Math.round((100 * hits) / of) : 0;
    return h("div", { class: `val-stat ${k === 30 ? "key" : ""}` },
      h("div", { class: "val-stat-top" },
        h("span", { class: "val-stat-l", text: t("val_in_top", { k }) }),
        h("span", { class: "val-stat-n" }, h("b", { text: hits }), h("span", { text: ` / ${of}` }))),
      h("div", { class: "bar" }, h("i", { style: `width:${pct}%` })));
  }

  function caught(rank) {
    const k = rank ? CUTS.find((c) => rank <= c) : null;
    return k ? h("span", { class: `tag caught c${k}`, text: t("val_caught", { k }) })
      : h("span", { class: "tag caught miss", text: rank ? t("missed") : t("not_ranked") });
  }

  function table(q) {
    const rows = view === "top" ? q.top : q.labelled;
    const tb = h("tbody", {}, rows.map((e) => h("tr", { onclick: () => { location.hash = `#/d/${encodeURIComponent(e.id)}`; } },
      h("td", { class: "num-cell" }, e.rank ? h("b", { text: e.rank }) : h("span", { class: "muted", text: "–" })),
      h("td", {}, scoreBadge(e.score, e.band)),
      h("td", {}, h("a", { class: "case", href: `#/d/${encodeURIComponent(e.id)}`, text: e.case_number }),
        h("div", { class: "muted small", text: fmtDate(e.decision_date) })),
      h("td", { class: "val-title", text: e.title || "" }),
      h("td", {}, view === "top"
        ? (e.listed ? h("span", { class: "tag tag-lab", text: t("tag_labelled") }) : h("span", { class: "muted small", text: t("val_not_listed") }))
        : caught(e.rank), verdictBadge(e.override)))));
    const last = view === "top" ? t("val_col_suva") : t("val_col_caught");
    return h("div", { class: "table-wrap val-table" }, h("table", { class: "grid" },
      h("thead", {}, h("tr", {}, [t("rank"), t("col_score"), t("col_case"), t("col_subject_short"), last].map((x) => h("th", { text: x })))), tb));
  }

  // cumulative hits vs. list length, with the 30 / 50 / 100 cut-offs marked; single series, so no legend
  function curve(q, at) {
    const W = 640, H = 230, L = 34, B = 30, T = 14, R = 12;
    const lastRank = Math.max(0, ...q.labelled.map((e) => e.rank || 0));
    const n = Math.min(q.curve.length, Math.max(150, lastRank + 10));
    const max = Math.max(1, q.listed);
    const x = (k) => L + ((k - 1) / Math.max(1, n - 1)) * (W - L - R);
    const y = (v) => T + (1 - v / max) * (H - T - B);
    const ns = "http://www.w3.org/2000/svg";
    const el = (tag, attrs, text) => { const e = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text != null) e.textContent = text; return e; };
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "curve", role: "img",
      "aria-label": t("curve_aria", { a: at[30], b: at[50], c: at[100], n: max }) });
    for (const v of [0, max]) {
      svg.append(el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), class: "grid-l" }));
      svg.append(el("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end", class: "ax" }, String(v)));
    }
    for (const k of CUTS) if (k <= n) {
      svg.append(el("line", { x1: x(k), x2: x(k), y1: T, y2: H - B, class: "ref-l" }));
      svg.append(el("text", { x: x(k), y: H - B + 18, "text-anchor": "middle", class: "ax strong" }, t("val_caught", { k })));
    }
    svg.append(el("text", { x: W - R, y: H - B + 18, "text-anchor": "end", class: "ax" }, t("curve_end", { n })));
    svg.append(el("path", { d: q.curve.slice(0, n).map((v, i) => `${i ? "L" : "M"}${x(i + 1).toFixed(1)},${y(v).toFixed(1)}`).join(""), class: "line" }));
    for (const k of CUTS) if (k <= n) {
      svg.append(el("circle", { cx: x(k), cy: y(at[k]), r: 5, class: "dot" }));
      svg.append(el("text", { x: x(k) + 8, y: y(at[k]) + 18, class: "ax hits" }, String(at[k])));
    }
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
