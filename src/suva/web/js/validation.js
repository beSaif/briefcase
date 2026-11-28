// "Nothing missed?": per labelled quarter, how many of Suva's listed decisions are in our top 30 / 50 / 100?
// The curve shows every quarter as its own line; stats and the table are for the quarter picked (toggle or legend).
import { h, add, clear, api, fmtDate } from "./util.js";
import { t, num } from "./i18n.js";
import { S, errText } from "./state.js";
import { scoreBadge, verdictBadge } from "./inbox.js";

const CUTS = [30, 50, 100];
const SERIES = ["#8b3a12", "#d4a017"];   // per quarter in date order: the app's cognac, then a deeper shade of its marker yellow
                                         // (#ffd23f itself is 1.4:1 on white; checked with the dataviz palette validator)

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
        CUTS.map((k) => stat(at[k], q.listed, k, color(q))),
        q.not_in_pool.length ? h("p", { class: "small muted", text: t("val_not_bger", { n: q.not_in_pool.length, x: q.not_in_pool.join("; ") }) }) : null),
      data.quarters.some((x) => x.curve.length && x.scored) ? h("div", { class: "val-curve" }, curve(q)) : null));

    const vseg = h("div", { class: "seg mini", role: "group" },
      [["listed", t("val_view_listed")], ["top", t("val_view_top")]].map(([k, label]) =>
        h("button", { type: "button", class: `seg-btn ${view === k ? "on" : ""}`, "aria-pressed": String(view === k), text: label,
          onclick: () => { if (view !== k) { view = k; setHash(); render(); } } })));
    out.append(h("div", { class: "val-switch" }, h("h3", { text: t("val_detail") }), vseg), table(q));
  }

  function color(q) { return SERIES[data.quarters.indexOf(q) % SERIES.length]; }
  function qLabel(q) { const [y, n] = q.split(" "); return `${n} ${y}`; }

  function stat(hits, of, k, c) {
    const pct = of ? Math.round((100 * hits) / of) : 0;
    return h("div", { class: `val-stat ${k === 30 ? "key" : ""}` },
      h("div", { class: "val-stat-top" },
        h("span", { class: "val-stat-l", text: t("val_in_top", { k }) }),
        h("span", { class: "val-stat-n" }, h("b", { text: hits }), h("span", { text: ` / ${of}` }))),
      h("div", { class: "bar" }, h("i", { style: `width:${pct}%;background:${c}` })));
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

  // share of Suva's picks found vs. list length, one line per quarter (shares: the quarters list 28 and 31 rulings),
  // the 30 / 50 / 100 cut-offs marked; dots and counts on the quarter shown below
  function curve(sel) {
    const qs = data.quarters.filter((q) => q.curve.length && q.scored && q.listed);
    const W = 640, H = 240, L = 40, B = 30, T = 14, R = 74;
    const lastRank = Math.max(0, ...qs.flatMap((q) => q.labelled.map((e) => e.rank || 0)));
    const n = Math.min(Math.max(...qs.map((q) => q.curve.length)), Math.max(150, lastRank + 10));
    const x = (k) => L + ((k - 1) / Math.max(1, n - 1)) * (W - L - R);
    const y = (pct) => T + (1 - pct / 100) * (H - T - B);
    const pct = (q, k) => (100 * q.curve[Math.min(k, q.curve.length) - 1]) / q.listed;
    const ns = "http://www.w3.org/2000/svg";
    const el = (tag, attrs, text) => { const e = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text != null) e.textContent = text; return e; };
    const atOf = (q) => Object.fromEntries(q.at_k.map((v) => [v.k, v.hits]));
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "curve", role: "img",
      "aria-label": qs.map((q) => { const at = atOf(q); return `${qLabel(q.quarter)}: ` + t("curve_aria", { a: at[30], b: at[50], c: at[100], n: q.listed }); }).join(". ") });
    for (const v of [0, 50, 100]) {
      svg.append(el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), class: "grid-l" }));
      svg.append(el("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end", class: "ax" }, `${v} %`));
    }
    for (const k of CUTS) if (k <= n) {
      svg.append(el("line", { x1: x(k), x2: x(k), y1: T, y2: H - B, class: "ref-l" }));
      svg.append(el("text", { x: x(k), y: H - B + 18, "text-anchor": "middle", class: "ax strong" }, t("val_caught", { k })));
    }
    svg.append(el("text", { x: W - R, y: H - B + 18, "text-anchor": "end", class: "ax" }, t("curve_end", { n })));
    // the shown quarter last, so it is drawn on top
    const order = [...qs.filter((q) => q !== sel), ...qs.filter((q) => q === sel)];
    for (const q of order) {
      const d = Array.from({ length: n }, (_, i) => `${i ? "L" : "M"}${x(i + 1).toFixed(1)},${y(pct(q, i + 1)).toFixed(1)}`).join("");
      svg.append(el("path", { d, class: `line ${q === sel ? "sel" : ""}`, style: `stroke:${color(q)}` }));
    }
    if (sel && qs.includes(sel)) {
      const at = atOf(sel);
      for (const k of CUTS) if (k <= n) {
        svg.append(el("circle", { cx: x(k), cy: y((100 * at[k]) / sel.listed), r: 5, class: "dot", style: `fill:${color(sel)}` }));
        svg.append(el("text", { x: x(k) + 8, y: y((100 * at[k]) / sel.listed) + 18, class: "ax hits" }, `${at[k]}/${sel.listed}`));
      }
    }
    // direct labels at the line ends, nudged apart when the lines end close together
    const ends = qs.map((q) => ({ q, y: y(pct(q, n)) })).sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 15);
    for (const e of ends) {
      svg.append(el("text", { x: W - R + 8, y: e.y + 4, class: `ax end ${e.q === sel ? "strong" : ""}` }, qLabel(e.q.quarter)));
    }
    const cross = el("line", { x1: 0, x2: 0, y1: T, y2: H - B, class: "cross", visibility: "hidden" });
    const hov = qs.map((q) => el("circle", { r: 4, class: "dot", style: `fill:${color(q)}`, visibility: "hidden" }));
    svg.append(cross, ...hov);
    const tip = h("div", { class: "tip", hidden: true });
    svg.addEventListener("mousemove", (e) => {
      const box = svg.getBoundingClientRect();
      const px = ((e.clientX - box.left) / box.width) * W;
      const k = Math.min(n, Math.max(1, Math.round(1 + ((px - L) / (W - L - R)) * (n - 1))));
      for (const a of ["x1", "x2"]) cross.setAttribute(a, x(k));
      cross.setAttribute("visibility", "visible");
      qs.forEach((q, i) => { hov[i].setAttribute("cx", x(k)); hov[i].setAttribute("cy", y(pct(q, k))); hov[i].setAttribute("visibility", "visible"); });
      tip.hidden = false;
      tip.replaceChildren(h("b", { text: t("val_caught", { k }) }), ...qs.map((q) => h("div", { class: "tip-row" },
        h("i", { class: "tip-sw", style: `background:${color(q)}` }),
        `${qLabel(q.quarter)}: ${t("curve_tip_q", { v: q.curve[Math.min(k, q.curve.length) - 1], n: q.listed })}`)));
      tip.style.left = `${(x(k) / W) * 100}%`;
      tip.style.top = `${(Math.min(...qs.map((q) => y(pct(q, k)))) / H) * 100}%`;
    });
    svg.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); hov.forEach((c) => c.setAttribute("visibility", "hidden")); tip.hidden = true; });
    // legend: also picks the quarter shown below
    const legend = h("div", { class: "curve-legend", role: "group", "aria-label": t("quarter") }, qs.map((q) =>
      h("button", { type: "button", class: `lg ${q === sel ? "on" : ""}`, "aria-pressed": String(q === sel),
        onclick: () => { if (q !== sel) { quarter = q.quarter; setHash(); render(); } } },
        h("i", { class: "lg-sw", style: `background:${color(q)}` }), qLabel(q.quarter))));
    return h("div", { class: "curve-wrap" },
      h("div", { class: "curve-head" }, h("div", { class: "lbl", text: t("curve_title") }), legend), svg, tip);
  }

  load();
}
