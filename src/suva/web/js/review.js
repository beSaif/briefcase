// Review one summary edit: the text with its numbered changes, beside the lessons proposed from them.
// Opened from the notice above a summary after saving, and from a rule's source on "What it learned".
import { h, add, clear, icon, api, fmtDateTime } from "./util.js";
import { t, num } from "./i18n.js";
import { S, on, toast, errText } from "./state.js";
import { lessonCard } from "./lessons.js";

export function mount(root, params) {
  const gen = S.gen;
  const alive = () => gen === S.gen;
  const id = params.id;
  const lang = params.lang === "fr" ? "fr" : "de";
  let fid = params.fid ? Number(params.fid) : null;
  let data = null;
  let show = "changes";   // 'changes' | 'final'
  let cur = null;         // number of the change whose lesson is open
  const offs = [];
  const els = {};

  root.append(h("div", { class: "muted pad", text: t("loading") }));

  async function load() {
    try {
      data = await api(`/api/decisions/${encodeURIComponent(id)}/review?lang=${lang}` + (fid ? `&fid=${fid}` : ""));
      fid = data.fid;
    } catch (e) {
      if (alive()) add(clear(root), h("div", { class: "empty err" }, errText(e), " ",
        h("a", { href: `#/d/${encodeURIComponent(id)}`, text: t("back") })));
      return;
    }
    if (alive()) render();
  }

  const lessonOf = (lid) => data.lessons.find((l) => l.lid === lid);
  const withLesson = () => data.changes.filter((c) => c.lid && lessonOf(c.lid));
  const backHref = () => `#/d/${encodeURIComponent(id)}?tab=${data.lang}`;

  function render() {
    document.title = `${data.case_number} · ${t("rv_title")} · Briefcase`;
    const open = withLesson();
    if (!open.some((c) => c.n === cur)) cur = (open.find((c) => lessonOf(c.lid).status === "candidate") || open[0] || {}).n ?? null;
    els.text = h("div", { class: "rv-text", lang: data.lang });
    els.side = h("aside", { class: "rv-side", "aria-label": t("rv_learned") });
    els.foot = h("div", { class: "rv-foot" });
    els.seg = h("div", { class: "seg rv-seg", role: "group", "aria-label": t("rv_show") });
    add(clear(root), h("div", { class: "rv" },
      h("a", { class: "rv-back", href: backHref() }, icon("back", "ic tiny"), t("rv_back"), " ",
        h("span", { class: "case", text: data.case_number })),
      h("div", { class: "rv-head" },
        h("div", {},
          h("h1", { text: t("rv_title") }),
          h("p", { class: "muted", text: t("rv_sum_" + data.lang) + " · " + t("rv_saved", { d: fmtDateTime(data.saved_at) }) })),
        els.seg),
      h("div", { class: "rv-grid" },
        h("section", { class: "rv-card", "aria-label": t("rv_your_edit") }, h("div", { class: "rv-lbl", text: t("rv_your_edit") }), els.text),
        els.side)),
      els.foot);
    drawSeg(); drawText(); drawSide(); drawFoot();
  }

  function drawSeg() {
    els.seg.replaceChildren(...["changes", "final"].map((k) => h("button", {
      type: "button", class: `seg-btn ${show === k ? "on" : ""}`, "aria-pressed": String(show === k),
      text: t("rv_show_" + k), onclick: () => { show = k; drawSeg(); drawText(); } })));
  }

  function drawText() {
    const kept = new Set(withLesson().map((c) => c.n));
    const out = [];
    for (const s of data.segments) {
      if (s.n == null) { out.push(s.text); continue; }
      if (show === "final") { out.push(s.new, s.new ? s.tail : ""); continue; }
      const les = kept.has(s.n);
      out.push(h("span", { class: `rv-mark ${les ? "les" : ""} ${s.n === cur ? "on" : ""}`, dataset: { n: String(s.n) } },
        les ? h("button", { type: "button", class: "rv-n", "aria-label": t("rv_lesson_n", { n: s.n }), text: String(s.n), onclick: () => go(s.n) })
          : h("span", { class: "rv-n", "aria-label": t("rv_change_n", { n: s.n }), text: String(s.n) }),
        s.old ? h("del", { text: s.old }) : null, s.old && s.new ? " " : null, s.new ? h("ins", { text: s.new }) : null), s.tail);
    }
    els.text.replaceChildren(h("p", { class: "pre" }, ...out));
  }

  function mark(n, on) {
    els.text.querySelectorAll(`.rv-mark[data-n="${n}"]`).forEach((m) => m.classList.toggle("on", on || n === cur));
  }

  // open the lesson of change n and bring its spot in the text into view
  function go(n, scroll = true) {
    cur = n;
    drawText(); drawSide();
    const m = scroll && els.text.querySelector(`.rv-mark[data-n="${n}"]`);
    if (m) {
      const r = m.getBoundingClientRect();
      if (r.top < 90 || r.bottom > innerHeight - 110) m.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }

  function stepper(list) {
    const i = list.findIndex((c) => c.n === cur);
    const arrow = (d, name, label) => h("button", { type: "button", class: "rv-step-arrow", "aria-label": t(label),
      disabled: i + d < 0 || i + d >= list.length, onclick: () => go(list[i + d].n) }, icon(name, "ic tiny"));
    return h("nav", { class: "rv-steps", "aria-label": t("rv_learned") },
      arrow(-1, "back", "rv_prev"),
      list.map((c) => {
        const st = lessonOf(c.lid).status;
        return h("button", { type: "button", class: `rv-step rv-step-${st} ${c.n === cur ? "cur" : ""}`,
          "aria-current": c.n === cur ? "true" : null,
          "aria-label": t("rv_lesson_n", { n: c.n }) + (st !== "candidate" ? " · " + t("ls_state_" + st) : ""),
          text: String(c.n), onclick: () => go(c.n) });
      }),
      arrow(1, "next", "rv_next"));
  }

  function drawSide() {
    const side = clear(els.side);
    side.append(h("div", { class: "rv-lbl", text: t("rv_learned") }));
    if (data.pending) side.append(h("p", { class: "small muted row gap", role: "status" }, h("i", { class: "spin" }), t("ls_scanning")));
    const list = withLesson();
    if (list.length > 1) side.append(stepper(list));
    const c = list.find((x) => x.n === cur);
    if (c) {
      const was = lessonOf(c.lid).status;   // the card updates the lesson before onSaved runs
      const card = lessonCard(lessonOf(c.lid), { showSource: false, showChange: true, badge: c.n, statusTag: true,
        onSaved: (r) => {
          Object.assign(lessonOf(c.lid), r);
          // after a decision, move on to the next lesson still open
          const next = was === "candidate" && r.status !== "candidate" && withLesson().find((x) => lessonOf(x.lid).status === "candidate");
          if (next) go(next.n); else { drawText(); drawSide(); }
          drawFoot();
        } });
      side.append(card);
    }
    const rest = data.changes.filter((c) => !c.lid || !lessonOf(c.lid));
    if (!data.pending && !withLesson().length) side.append(h("p", { class: "muted", text: t("ls_none") }));
    if (rest.length && !data.pending) {
      side.append(h("section", { class: "rv-kept" },
        h("b", { text: t("rv_kept_title") }),
        h("ul", {}, rest.map((c) => h("li", { onmouseenter: () => mark(c.n, true), onmouseleave: () => mark(c.n, false) },
          h("span", { class: "rv-n", text: String(c.n) }),
          h("span", { class: "grow" }, short(c.old) || "–", " → ", short(c.new) || "–",
            h("span", { class: "muted", text: " · " + t("rv_kind_" + (c.kind === "fact" ? "fact" : c.kind === "unchecked" ? "unchecked" : "other")) })),
          h("button", { type: "button", class: "link-btn small", text: t("rv_make_rule"), onclick: () => makeRule(c.n) }))))));
    }
  }

  const short = (s) => (s && s.length > 70 ? s.slice(0, 68) + "…" : s);

  async function makeRule(n) {
    try {
      const l = await api("/api/lessons", { method: "POST", body: { fid, n } });
      const c = data.changes.find((x) => x.n === n);
      c.lid = l.lid;
      if (!lessonOf(l.lid)) data.lessons.push(l);
      go(n); drawFoot();
    } catch (e) { toast(errText(e), "err"); }
  }

  function drawFoot() {
    const ls = withLesson().map((c) => lessonOf(c.lid));
    const done = ls.filter((l) => l.status !== "candidate").length;
    els.foot.replaceChildren(
      h("span", { class: "muted", text: ls.length ? t("rv_progress", { a: num(done), b: num(ls.length) }) : "" }),
      h("a", { class: "btn-pill dark", href: backHref(), text: t("rv_done") }));
  }

  // the scan may still be running when the page opens
  offs.push(on("job-finished", (j) => { if (j.kind === "lessons" && j.decision_id === id && alive()) load(); }));

  load();
  return () => offs.forEach((o) => o());
}
