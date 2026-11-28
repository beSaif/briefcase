// What it learned: the rules lawyers kept from their edits, then every verdict, edit and approval.
import { h, add, clear, api, fmtDateTime, wordDiff, diffCounts } from "./util.js";
import { t, num } from "./i18n.js";
import { S, errText } from "./state.js";
import { lessonRow } from "./lessons.js";

const GROUPS = { active: ["active"], candidate: ["candidate"], off: ["dismissed", "retired"] };

export function mount(root) {
  const gen = S.gen;
  const out = h("div", {}, h("div", { class: "muted pad", text: t("loading") }));
  add(root, h("h2", { class: "view-h", text: t("log_title") }), h("p", { class: "muted lead", text: t("log_intro") }), out);
  let group = "active";

  async function load() {
    let r, ls;
    try {
      [r, ls] = await Promise.all([api("/api/feedback?limit=300"), api("/api/lessons")]);
    } catch (e) { if (gen === S.gen) add(clear(out), h("div", { class: "err", text: errText(e) })); return; }
    if (gen !== S.gen) return;
    if (!ls.counts.active && ls.counts.candidate) group = "candidate";
    clear(out);
    const card = (n, title, body) => h("section", { class: "card pad-l learn" },
      h("div", { class: "learn-n", text: num(n) }), h("div", {}, h("b", { text: title }), h("p", { class: "small muted", text: body })));
    out.append(h("div", { class: "learn-grid" },
      card(r.learn.lessons, t("learn_les_title"), t("learn_les_body")),
      card(r.learn.expert_summaries, t("learn_sum_title"), t("learn_sum_body")),
      card(r.learn.overrides, t("learn_rel_title"), t("learn_rel_body"))));

    // ---- rules from edits
    const list = h("div", { class: "ls-list" });
    const tabs = h("div", { class: "seg ls-tabs", role: "group", "aria-label": t("ls_title") });
    const count = (g) => GROUPS[g].reduce((a, s) => a + (ls.counts[s] || 0), 0);
    const draw = () => {
      tabs.replaceChildren(...Object.keys(GROUPS).map((g) => h("button", {
        type: "button", class: `seg-btn ${group === g ? "on" : ""}`, "aria-pressed": String(group === g),
        onclick: () => { group = g; draw(); } }, t("ls_tab_" + g), " ", h("span", { class: "n", text: num(count(g)) }))));
      const items = ls.items.filter((l) => GROUPS[group].includes(l.status));
      list.replaceChildren(...(items.length ? items.map((l) => lessonRow(l, { onSaved: () => { recount(); draw(); } }))
        : [h("p", { class: "muted", text: t("ls_empty_" + group) })]));
    };
    const recount = () => {
      ls.counts = { candidate: 0, active: 0, dismissed: 0, retired: 0 };
      for (const l of ls.items) ls.counts[l.status] = (ls.counts[l.status] || 0) + 1;
    };
    add(out, h("h3", { text: t("ls_title") }), h("p", { class: "small muted lead", text: t("ls_intro") }), tabs, list);
    draw();

    // ---- every event
    add(out, h("h3", { text: t("events") }));
    if (!r.items.length) { out.append(h("p", { class: "muted", text: t("log_empty") })); return; }
    out.append(h("div", { class: "table-wrap" }, h("table", { class: "grid compact log-grid" },
      h("thead", {}, h("tr", {}, [t("log_when"), t("col_case"), t("log_what"), t("log_detail")].map((x) => h("th", { text: x })))),
      h("tbody", {}, r.items.map((f) => {
        const p = f.payload || {};
        let detail = "";
        if (f.kind === "override") detail = (p.relevant === true ? t("rel_yes") : p.relevant === false ? t("rel_no") : t("verdict_cleared")) + (p.note ? ` – «${p.note}»` : "") + (p.model_score != null ? ` (${t("model_score")} ${Math.round(p.model_score)})` : "");
        else if (f.kind === "summary_edit" && p.after) detail = `${(p.lang || "").toUpperCase()} · ${t("diff_stats", diffCounts(wordDiff(p.before ? p.before.text : "", p.after.text)))}`;
        else if (f.kind.startsWith("lesson_")) {
          const now = p.now || {};
          detail = [p.lang ? t("ls_scope_" + p.lang) : "", now.rule_de || now.rule_fr || ""].filter(Boolean).join(" · ");
        }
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
