// Learning: what Briefcase picked up from lawyers. A header with three numbers, then one tab at a time:
// rules in use, lessons to review, and every call, edit and approval.
import { h, add, clear, api, fmtDateTime, wordDiff, diffCounts } from "./util.js";
import { t, num } from "./i18n.js";
import { S, errText } from "./state.js";
import { lessonRow } from "./lessons.js";

const TABS = ["rules", "review", "activity"];   // lessons set aside or stopped are not listed

export function mount(root) {
  const gen = S.gen;
  const out = h("div", { class: "learnpage" }, h("div", { class: "muted pad", text: t("loading") }));
  add(root, out);
  let tab = null;

  async function load() {
    let r, ls;
    try {
      [r, ls] = await Promise.all([api("/api/feedback?limit=300"), api("/api/lessons")]);
    } catch (e) { if (gen === S.gen) add(clear(out), h("div", { class: "err", text: errText(e) })); return; }
    if (gen !== S.gen) return;

    const rules = () => ls.items.filter((l) => l.status === "active");
    const waiting = () => ls.items.filter((l) => l.status === "candidate");
    if (!tab) tab = rules().length ? "rules" : waiting().length ? "review" : "activity";

    const lessonById = new Map(ls.items.map((l) => [l.lid, l]));
    const swap = (o, n) => h("span", { class: "ev-swap" }, o ? h("del", { text: o }) : null, o && n ? " → " : null, n ? h("ins", { text: n }) : null);
    const detailOf = (f) => {
      const p = f.payload || {};
      if (f.kind === "override") return (p.relevant === true ? t("rel_yes") : p.relevant === false ? t("rel_no") : t("verdict_cleared")) + (p.note ? ` – «${p.note}»` : "");
      if (f.kind === "summary_edit" && p.after) return `${(p.lang || "").toUpperCase()} · ${t("diff_stats", diffCounts(wordDiff(p.before ? p.before.text : "", p.after.text)))}`;
      if (f.kind.startsWith("lesson_")) {
        const l = lessonById.get(p.lid) || {};
        const o = (p.now && p.now.old) || l.old, n = (p.now && p.now.new) || l.new;
        return o || n ? swap(o, n) : (p.lang ? t("ls_scope_" + p.lang) : "");
      }
      if (f.kind === "summary_replaced" && p.before) return `${(p.lang || "").toUpperCase()} · «${p.before.text.slice(0, 90)}…»`;
      if (p.lang) return p.lang.toUpperCase();
      if (p.how) return t("how_" + p.how);
      return "";
    };
    const evRow = (f) => {
      const d = detailOf(f);
      return h("div", { class: "ev" },
        h("div", { class: "ev-main" },
          h("p", { class: "ev-what" }, h("b", { text: t("ev_" + f.kind) }), d ? h("span", { class: "ev-detail" }, d) : null),
          h("div", { class: "ev-meta" },
            f.id ? h("a", { class: "case", href: `#/d/${encodeURIComponent(f.id)}`, text: f.case_number || f.id }) : null,
            h("span", { text: fmtDateTime(f.created_at) }))));
    };
    // nothing learned yet: say where rules come from, and where to start (#8)
    const empty = (key) => h("p", { class: "learn-empty" }, t(key), " ", h("a", { href: "#/", text: t("go_inbox") + "\u00a0→" }));
    const head = h("section", { class: "learn-head" });
    const tabs = h("div", { class: "seg learn-tabs", role: "tablist", "aria-label": t("log_title") });
    const panel = h("div", { role: "tabpanel" });
    const STEP = 10;
    let shown = STEP;

    function drawHead() {
      const n = rules().length, uses = rules().reduce((a, l) => a + (l.used || 0), 0);
      const stat = (v, label) => h("div", { class: `learn-stat ${v ? "" : "zero"}` }, h("b", { text: num(v) }), h("span", { text: t(label) }));
      head.replaceChildren(
        h("div", { class: "learn-title" }, h("h1", { text: t("log_title") }),
          h("p", { text: n ? t(n === 1 ? "learn_sub_1" : "learn_sub", { n: num(n) }) : t("learn_sub_0") })),
        h("div", { class: "learn-stats" },
          stat(uses, "learn_uses"), stat(r.learn.expert_summaries, "learn_approved"), stat(r.learn.overrides, "learn_calls")));
    }

    function drawTabs() {
      const label = { rules: [t("lt_rules"), " · ", num(rules().length)], review: [t("ls_tab_candidate")], activity: [t("lt_activity")] };
      tabs.replaceChildren(...TABS.map((k) => h("button", {
        type: "button", role: "tab", class: `seg-btn ${tab === k ? "on" : ""}`, "aria-selected": String(tab === k),
        onclick: () => { tab = k; shown = STEP; drawTabs(); drawPanel(); } },
        ...label[k], k === "review" && waiting().length ? h("span", { class: "learn-badge", text: num(waiting().length) }) : null)));
    }

    function drawPanel() {
      const saved = () => { drawHead(); drawTabs(); drawPanel(); };
      if (tab === "activity") {
        if (!r.items.length) return panel.replaceChildren(empty("log_empty_hint"));
        const left = r.items.length - shown;
        return panel.replaceChildren(h("div", { class: "ev-list" }, ...r.items.slice(0, shown).map(evRow)),
          left > 0 ? h("div", { class: "ev-more" }, h("button", { type: "button", class: "btn-pill small soft",
            text: t("ev_more", { n: num(Math.min(STEP, left)) }), onclick: () => { shown += STEP; drawPanel(); } })) : null);
      }
      const items = tab === "rules" ? rules() : waiting();
      panel.replaceChildren(items.length
        ? h("div", { class: "ls-list" }, ...items.map((l) => lessonRow(l, { onSaved: saved })))
        : tab === "rules" ? empty("ls_empty_hint") : h("p", { class: "learn-empty", text: t("ls_empty_candidate") }));
    }

    drawHead(); drawTabs(); drawPanel();
    add(clear(out), head, tabs, panel);
  }
  load();
}
