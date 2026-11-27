// Learning log: every verdict, edit and approval, and what the system does with them.
import { h, add, clear, api, fmtDateTime, wordDiff, diffCounts } from "./util.js";
import { t, num } from "./i18n.js";
import { S, errText } from "./state.js";

export function mount(root) {
  const gen = S.gen;
  const out = h("div", {}, h("div", { class: "muted pad", text: t("loading") }));
  add(root, h("h2", { class: "view-h", text: t("log_title") }), h("p", { class: "muted lead", text: t("log_intro") }), out);

  async function load() {
    let r;
    try { r = await api("/api/feedback?limit=300"); } catch (e) { if (gen === S.gen) add(clear(out), h("div", { class: "err", text: errText(e) })); return; }
    if (gen !== S.gen) return;
    clear(out);
    out.append(h("div", { class: "learn-grid" },
      h("section", { class: "card pad-l learn" },
        h("div", { class: "learn-n", text: num(r.learn.expert_summaries) }),
        h("div", {}, h("b", { text: t("learn_sum_title") }), h("p", { class: "small muted", text: t("learn_sum_body") }))),
      h("section", { class: "card pad-l learn" },
        h("div", { class: "learn-n", text: num(r.learn.overrides) }),
        h("div", {}, h("b", { text: t("learn_rel_title") }), h("p", { class: "small muted", text: t("learn_rel_body") })))));

    const kinds = Object.entries(r.kinds);
    add(out, h("h3", {}, t("events"), " ", h("span", { class: "muted small", text: kinds.map(([k, n]) => `${t("ev_" + k)}: ${num(n)}`).join(" · ") })));
    if (!r.items.length) { out.append(h("p", { class: "muted", text: t("log_empty") })); return; }
    out.append(h("div", { class: "table-wrap" }, h("table", { class: "grid compact log-grid" },
      h("thead", {}, h("tr", {}, [t("log_when"), t("col_case"), t("log_what"), t("log_detail")].map((x) => h("th", { text: x })))),
      h("tbody", {}, r.items.map((f) => {
        const p = f.payload || {};
        let detail = "";
        if (f.kind === "override") detail = (p.relevant === true ? t("rel_yes") : p.relevant === false ? t("rel_no") : t("verdict_cleared")) + (p.note ? ` – «${p.note}»` : "") + (p.model_score != null ? ` (${t("model_score")} ${Math.round(p.model_score)})` : "");
        else if (f.kind === "summary_edit" && p.after) detail = `${(p.lang || "").toUpperCase()} · ${t("diff_stats", diffCounts(wordDiff(p.before ? p.before.text : "", p.after.text)))}`;
        else if (p.lang) detail = p.lang.toUpperCase();
        else if (p.how) detail = t("how_" + p.how);
        return h("tr", { onclick: () => { if (f.id) location.hash = `#/d/${encodeURIComponent(f.id)}`; } },
          h("td", { class: "muted small nowrap", text: fmtDateTime(f.created_at) }),
          h("td", {}, f.id ? h("a", { class: "case", href: `#/d/${encodeURIComponent(f.id)}`, text: f.case_number || f.id }) : null),
          h("td", { text: t("ev_" + f.kind) }),
          h("td", { class: "small", text: detail }));
      })))));
  }
  load();
}
