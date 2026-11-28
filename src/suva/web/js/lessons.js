// A lesson learned from a lawyer's edit: the change it came from, the rule, its scope, and the lawyer's decision.
// Used on the review page (lessonCard) and on the Learning page (lessonRow).
import { h, icon, api, fmtDate } from "./util.js";
import { t, num } from "./i18n.js";
import { toast, errText } from "./state.js";

export function patchLesson(lid, body) {
  return api(`/api/lessons/${lid}`, { method: "PATCH", body });
}

function change(l) {
  if (!l.old && !l.new) return null;
  return h("p", { class: "ls-change" },
    l.old ? h("del", { text: l.old }) : null, l.old && l.new ? h("span", { class: "ls-arrow", text: " → " }) : null, l.new ? h("ins", { text: l.new }) : null);
}

function scopeSeg(get, set) {
  const seg = h("div", { class: "seg mini", role: "group", "aria-label": t("ls_scope") });
  const draw = () => {
    seg.replaceChildren(...["de", "fr", "both"].map((v) => h("button", {
      type: "button", class: `seg-btn ${get() === v ? "on" : ""}`, "aria-pressed": String(get() === v),
      text: t("ls_scope_" + v), onclick: () => { set(v); draw(); } })));
  };
  draw();
  return seg;
}

// textareas grow with the rule so the whole rule stays readable
const fit = (ta) => { ta.style.height = "auto"; ta.style.height = ta.scrollHeight + 3 + "px"; };
function grow(ta) { requestAnimationFrame(() => fit(ta)); return ta; }

// The form: rule text per language the lesson applies to, and the scope. `actions(values)` builds the buttons.
function form(l, actions) {
  const v = { lang: l.lang || l.source_lang || "de", rule_de: l.rule_de || "", rule_fr: l.rule_fr || "" };
  const rules = h("div", { class: "ls-rules" });
  const area = (k) => h("label", { class: "ls-rule" }, h("span", { class: "lbl", text: t("ls_rule_" + k.slice(-2)) }),
    grow(h("textarea", { rows: 2, value: v[k], lang: k.slice(-2), oninput: (e) => { v[k] = e.target.value; fit(e.target); } })));
  const draw = () => rules.replaceChildren(...(v.lang === "both" ? [area("rule_de"), area("rule_fr")] : [area("rule_" + v.lang)]));
  draw();
  return h("div", { class: "ls-form" }, rules,
    h("div", { class: "ls-actions" },
      h("div", { class: "ls-scope" }, h("span", { class: "muted", text: t("ls_scope") }), scopeSeg(() => v.lang, (x) => { v.lang = x; draw(); })),
      h("div", { class: "ls-btns" }, actions(v))));
}

function body(v) {
  const out = { lang: v.lang };
  if (v.lang !== "fr") out.rule_de = v.rule_de.trim();
  if (v.lang !== "de") out.rule_fr = v.rule_fr.trim();
  return out;
}

function ruleText(l) {
  const one = (k) => h("p", { class: "ls-rule-text", lang: k },
    l.lang === "both" ? h("span", { class: "ls-lang", text: k.toUpperCase() }) : null, l["rule_" + k] || "");
  const out = l.lang === "both" ? [one("de"), one("fr")] : [one(l.lang === "fr" ? "fr" : "de")];
  if (l.why) out.push(h("p", { class: "small muted", text: t("ls_why", { w: l.why }) }));
  return out;
}

/**
 * lessonCard(lesson, { onSaved(updated), showSource, showChange, badge, statusTag })
 * candidate: editable form with Keep / Only this ruling; active: rule + Edit / Stop using; set aside: Use again.
 * badge: the change number on the review page; statusTag: say what was decided (review page).
 */
export function reviewHref(l) {
  return `#/review/${encodeURIComponent(l.source_id)}?lang=${l.source_lang || "de"}` + (l.source_fid ? `&fid=${l.source_fid}` : "");
}

export function lessonCard(l, { onSaved, showSource = true, showChange = true, badge = null, statusTag = false } = {}) {
  const card = h("article", { class: `ls-card ls-${l.status}` });
  let editing = false;

  async function send(b, okMsg) {
    try {
      const r = await patchLesson(l.lid, b);
      Object.assign(l, r);
      if (okMsg) toast(okMsg, "ok");
      editing = false;
      if (onSaved) onSaved(r); else draw();
    } catch (e) { toast(errText(e), "err"); }
  }
  const valid = (v) => {
    const ok = (v.lang === "fr" || v.rule_de.trim()) && (v.lang === "de" || v.rule_fr.trim());
    if (!ok) toast(t("ls_rule_empty"), "err");
    return ok;
  };

  const dot = () => h("span", { class: "ls-dot", "aria-hidden": "true", text: "·" });
  const join = (xs) => xs.filter(Boolean).flatMap((x, i) => (i ? [dot(), x] : [x]));

  function draw() {
    card.className = `ls-card ls-${l.status}`;
    const meta = h("div", { class: "ls-meta" },
      badge != null ? h("span", { class: "ls-badge", text: String(badge) }) : null,
      ...join([
        h("span", { class: "ls-kind", text: t("ls_kind_" + l.kind) }),
        l.status !== "candidate" ? h("span", { text: t("ls_scope_" + l.lang) }) : null,
        showSource && l.source_id ? h("span", {}, t("ls_from", { c: "" }),
          h("a", { class: "case", href: reviewHref(l), title: t("ls_see_edit"), text: l.case_number || l.source_id })) : null,
        showSource && l.created_at ? h("span", { text: fmtDate(l.created_at) }) : null,
        l.seen > 1 ? h("span", { text: t("ls_seen", { n: num(l.seen) }) }) : null]),
      statusTag && l.status !== "candidate" ? h("span", { class: `ls-state ls-state-${l.status}` },
        icon(l.status === "active" ? "check" : "x", "ic tiny"), t("ls_state_" + l.status)) : null);
    const parts = [meta];
    if (l.status === "candidate" || editing) {
      if (showChange) parts.push(change(l));
      parts.push(form(l, (v) => l.status === "candidate"
        ? [h("button", { type: "button", class: "btn-pill small", text: t("ls_only_this"),
             onclick: () => send({ status: "dismissed" }) }),
           h("button", { type: "button", class: "btn-pill small primary", onclick: () => { if (valid(v)) send({ ...body(v), status: "active" }, t("ls_kept_toast")); } },
             t("ls_keep"))]
        : [h("button", { type: "button", class: "btn-pill small ghost", text: t("cancel"), onclick: () => { editing = false; draw(); } }),
           h("button", { type: "button", class: "btn-pill small primary", text: t("ls_save"), onclick: () => { if (valid(v)) send(body(v)); } })]));
    } else {
      parts.push(h("div", { class: "ls-rules-read" }, ...ruleText(l)));
      if (showChange) parts.push(change(l));
      const foot = h("div", { class: "ls-foot" },
        h("span", { class: "muted", text: [
          l.status === "active" ? (l.used ? t("ls_used", { n: num(l.used) }) : t("ls_used_0")) : null,
          l.status === "active" && l.kind === "terminology" && l.term_old ? t("ls_term_auto") : null].filter(Boolean).join(" · ") }),
        h("div", { class: "ls-links" }, ...(l.status === "active" ? [
          h("button", { type: "button", class: "link-btn", onclick: () => { editing = true; draw(); } }, t("ls_edit")),
          h("button", { type: "button", class: "link-btn", text: t("ls_retire"), onclick: () => send({ status: "retired" }) })]
          : [h("button", { type: "button", class: "link-btn", text: t("ls_reuse"), onclick: () => send({ status: "active" }, t("ls_kept_toast")) })])));
      parts.push(foot);
    }
    card.replaceChildren(...parts.filter(Boolean));
  }
  draw();
  return card;
}

/**
 * lessonRow(lesson, { onSaved }): one quiet row on the Learning page.
 * The change is the headline, where it came from underneath, and how often new summaries used it as a big number.
 * The rule text shows only when editing; lessons still open are decided on the review page.
 */
export function lessonRow(l, { onSaved } = {}) {
  const row = h("article", { class: `lr lr-${l.status}` });
  let editing = false;

  async function send(b, okMsg) {
    try {
      const r = await patchLesson(l.lid, b);
      Object.assign(l, r);
      if (okMsg) toast(okMsg, "ok");
      editing = false;
      if (onSaved) onSaved(r); else draw();
    } catch (e) { toast(errText(e), "err"); }
  }

  function headline() {
    if (l.kind === "intention") return h("div", {},
      h("p", { class: "lr-change lr-rule", text: l["rule_" + (l.lang === "fr" ? "fr" : "de")] || l.rule_de || "" }),
      l.why ? h("p", { class: "lr-why small muted", text: t("ls_why", { w: l.why }) }) : null);
    if (l.old || l.new) return h("p", { class: "lr-change" },
      l.old ? h("del", { text: l.old }) : null, l.old && l.new ? h("span", { class: "lr-arrow", "aria-hidden": "true", text: "→" }) : null,
      l.new ? h("ins", { text: l.new }) : null);
    return h("p", { class: "lr-change lr-rule", text: l["rule_" + (l.lang === "fr" ? "fr" : "de")] || "" });
  }

  function draw() {
    const meta = h("div", { class: "lr-meta" },
      h("span", { class: "lr-kind", text: t("ls_kind_" + l.kind) }),
      h("span", { text: t("ls_scope_" + l.lang) }),
      l.source_id ? h("a", { class: "case", href: reviewHref(l), title: t("ls_see_edit"), text: l.case_number || l.source_id }) : null);
    let side;
    if (l.status === "active") {
      side = h("div", { class: `lr-used ${l.used ? "" : "zero"}` },
        h("b", { text: num(l.used || 0) }), h("span", { text: t(l.used === 1 ? "ls_used_label_1" : "ls_used_label") }));
      meta.append(h("span", { class: "lr-tools" },
        h("button", { type: "button", class: "icon-btn small", title: t("ls_edit"), "aria-label": t("ls_edit"),
          "aria-expanded": String(editing), onclick: () => { editing = !editing; draw(); } }, icon("edit", "ic tiny")),
        h("button", { type: "button", class: "icon-btn small", title: t("ls_retire"), "aria-label": t("ls_retire"),
          onclick: () => send({ status: "retired" }) }, icon("x", "ic tiny"))));
    } else if (l.kind === "intention" && l.status === "candidate") {   // decided here: it has no change on the review page
      side = h("div", { class: "row gap wrap" },
        h("button", { type: "button", class: "btn-pill small", text: t("ls_only_this"), onclick: () => send({ status: "dismissed" }) }),
        h("button", { type: "button", class: "btn-pill small primary", text: t("ls_keep"), onclick: () => send({ status: "active" }, t("ls_kept_toast")) }));
    } else {
      side = h("a", { class: "btn-pill small", href: reviewHref(l), text: t("ls_review") });
    }
    const main = h("div", { class: "lr-main" }, headline(), meta);
    if (editing) {
      main.append(form(l, (v) => [
        h("button", { type: "button", class: "btn-pill small ghost", text: t("cancel"), onclick: () => { editing = false; draw(); } }),
        h("button", { type: "button", class: "btn-pill small primary", text: t("ls_save"), onclick: () => {
          const ok = (v.lang === "fr" || v.rule_de.trim()) && (v.lang === "de" || v.rule_fr.trim());
          if (!ok) return toast(t("ls_rule_empty"), "err");
          send(body(v));
        } })]));
    }
    row.replaceChildren(main, h("div", { class: "lr-side" }, side));
  }
  draw();
  return row;
}
