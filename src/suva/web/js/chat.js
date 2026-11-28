// Ask Briefcase: a labelled button in the header, with the little briefcase whose lid cracks open on hover
// and the red Apertus A peeks out (30 Blender frames in one strip, played by a CSS transition, backwards on
// leave). A click opens a chat about the rulings: on a ruling page it answers from that ruling first, on the
// list it searches the period. Answers stream in; case numbers become links to the rulings.
import { h, clear, icon } from "./util.js";
import { t, getLang, num } from "./i18n.js";
import { S } from "./state.js";

const KEY = "suva.chat";
const CASE_RE = /\b\d{1,2}[A-Z]_\d{1,4}\/\d{4}\b/g;
let fab, panel, log, input, sendBtn, sub, chips, note, newBtn, titleEl, closeBtn;
let msgs = load();
let busy = false;
let ctx = { name: "", id: null };

function load() {
  try { return JSON.parse(sessionStorage.getItem(KEY)) || []; } catch (_) { return []; }
}
function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify(msgs.slice(-30))); } catch (_) { /* storage full or blocked */ }
}

// "08-04-2026-8C_137-2025" -> "8C_137/2025"
function caseOf(id) {
  const m = /(\d+[A-Z])_(\d+)-(\d{4})$/.exec(id || "");
  return m ? `${m[1]}_${m[2]}/${m[3]}` : id;
}

// The red A from the HackApertus logo
function markA(size = 22) {
  const ns = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ns, "svg");
  s.setAttribute("viewBox", "0 0 69 89.5"); s.setAttribute("width", String(size * 0.77)); s.setAttribute("height", String(size));
  s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ns, "polygon");
  p.setAttribute("points", "34.5,0 69,89.5 59,89.5 34.5,26 10,89.5 0,89.5");
  p.setAttribute("fill", "#D12E26");
  s.append(p);
  return s;
}

// The header is drawn again on every page change (main.js), so it asks for a fresh button each time.
export function askButton() {
  const open = !!panel && !panel.hidden;
  fab = h("button", { class: `ask-btn ${open ? "on" : ""}`, type: "button", "aria-haspopup": "dialog", "aria-expanded": String(open),
    onclick: (e) => { e.stopPropagation(); toggle(); } }, h("span", { class: "ask-case", "aria-hidden": "true" }), h("span", { class: "ask-label", text: t("ask_btn") }));
  return fab;
}

export function init() {
  titleEl = h("span", { class: "chat-title" });
  sub = h("span", { class: "chat-sub" });
  newBtn = h("button", { class: "chat-new", type: "button", onclick: () => { msgs = []; save(); render(); input.focus(); } });
  closeBtn = h("button", { class: "chat-x", type: "button", onclick: () => toggle(false) }, icon("x"));
  log = h("div", { class: "chat-log", role: "log", "aria-live": "polite" });
  chips = h("div", { class: "chat-chips" });
  input = h("textarea", { class: "chat-input", rows: 1, id: "chat-input",
    oninput: grow,
    onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } } });
  sendBtn = h("button", { class: "chat-send", type: "submit" }, sendIcon());
  note = h("p", { class: "chat-note" });
  panel = h("section", { class: "chat-panel", role: "dialog", "aria-labelledby": "chat-title", hidden: true,
    onkeydown: (e) => { if (e.key === "Escape") { e.stopPropagation(); toggle(false); } } },
    h("header", { class: "chat-head" },
      h("span", { class: "chat-badge" }, markA()),
      h("span", { class: "chat-names", id: "chat-title" }, titleEl, sub),
      newBtn, closeBtn),
    log, chips,
    h("form", { class: "chat-form", onsubmit: (e) => { e.preventDefault(); send(); } },
      h("label", { class: "sr-only", for: "chat-input", id: "chat-input-label" }), input, sendBtn),
    note);
  document.body.append(panel);
  // Escape closes the chat from anywhere, also when the input is off and focus never got into the panel
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) toggle(false); });
  labels();
  render();
}

function sendIcon() {
  const ns = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ns, "svg");
  s.setAttribute("viewBox", "0 0 20 20"); s.setAttribute("class", "ic"); s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", "M10 16V4M4.5 9.5L10 4l5.5 5.5");
  s.append(p);
  return s;
}

function labels() {
  if (fab) fab.setAttribute("aria-label", t("ask_btn"));
  titleEl.textContent = t("ask_btn");
  sub.textContent = ctx.id ? t("chat_sub_ruling", { c: caseOf(ctx.id) }) : t("chat_sub_list");
  newBtn.textContent = t("chat_new");
  closeBtn.setAttribute("aria-label", t("chat_close"));
  input.placeholder = t("chat_ph");
  document.getElementById("chat-input-label").textContent = t("chat_ph");
  sendBtn.setAttribute("aria-label", t("chat_send"));
  const off = S.meta && S.meta.llm && !S.meta.llm.configured;
  note.textContent = off ? t("chat_off") : t("chat_note");
  input.disabled = !!off;
}

// Called on every route change (and on a language switch, which re-routes).
export function setRoute(r) {
  if (!panel) return;
  ctx = { name: r.name, id: r.name === "decision" ? r.params.id : null };
  if (r.name === "start" || r.name === "reading") toggle(false);   // no header there, so no button
  labels();
  render();
}

function toggle(force) {
  const open = force === undefined ? panel.hidden : force;
  if (open === !panel.hidden) return;
  panel.hidden = !open;
  if (fab) { fab.classList.toggle("on", open); fab.setAttribute("aria-expanded", String(open)); }
  if (open) { render(); input.focus(); log.scrollTop = log.scrollHeight; }
  else if (fab && fab.isConnected && (panel.contains(document.activeElement) || document.activeElement === document.body)) fab.focus();
}

function grow() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 96) + "px";
}

function suggestions() {
  return ctx.id ? [t("chat_q_sum"), t("chat_q_why"), t("chat_q_cons")] : [t("chat_q_party"), t("chat_q_causal"), t("chat_q_remand")];
}

// Answer text -> paragraphs and "- " lists, with case numbers as links when the server confirmed them.
function formatted(text, cites) {
  const ids = Object.fromEntries((cites || []).map((c) => [c.case_number, c.id]));
  const inline = (s) => {
    const out = [];
    let last = 0;
    for (const m of s.matchAll(CASE_RE)) {
      if (m.index > last) out.push(s.slice(last, m.index));
      const id = ids[m[0]];
      out.push(id ? h("a", { class: "chat-case", href: `#/d/${encodeURIComponent(id)}`, text: m[0] })
        : h("span", { class: "chat-case", text: m[0] }));
      last = m.index + m[0].length;
    }
    if (last < s.length) out.push(s.slice(last));
    return out;
  };
  const frag = document.createDocumentFragment();
  for (const block of String(text).replace(/\*\*/g, "").split(/\n\s*\n/)) {
    const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);
    let ul = null, p = null;
    for (const l of lines) {
      const item = /^[-•*]\s+(.*)$/.exec(l);
      if (item) {
        p = null;
        if (!ul) { ul = h("ul"); frag.append(ul); }
        ul.append(h("li", null, inline(item[1])));
      } else {
        ul = null;
        if (!p) { p = h("p"); frag.append(p); } else p.append(h("br"));
        p.append(...inline(l));
      }
    }
  }
  return frag;
}

function bubble(m, i) {
  if (m.role === "user") return h("div", { class: "chat-msg me", text: m.content });
  if (m.error) {
    return h("div", { class: "chat-msg bot err" },
      h("p", { text: t("chat_err") }),
      i === msgs.length - 1 ? h("button", { class: "link-under", type: "button", text: t("chat_retry"),
        onclick: () => { msgs.pop(); ask(); } }) : null);
  }
  if (!m.content) {
    return h("div", { class: "chat-msg bot wait", "aria-label": t("chat_reading") },
      h("span", { class: "chat-dots", "aria-hidden": "true" }, h("i"), h("i"), h("i")),
      h("span", { class: "chat-wait", text: t("chat_reading") }));
  }
  const el = h("div", { class: "chat-msg bot" + (m.streaming ? " streaming" : "") }, formatted(m.content, m.cites));
  if (!m.streaming && m.meta && m.meta.searched) {
    el.append(h("p", { class: "chat-meta", text: t("chat_meta", { n: num(m.meta.searched), m: num(m.meta.matched) }) }));
  }
  return el;
}

function render() {
  if (!log) return;
  clear(log);
  msgs.forEach((m, i) => log.append(bubble(m, i)));
  clear(chips);
  chips.hidden = msgs.length > 0;
  if (!msgs.length) {
    for (const q of suggestions()) chips.append(h("button", { class: "chat-chip", type: "button", text: q,
      disabled: input.disabled, onclick: () => { input.value = q; send(); } }));
  }
  newBtn.hidden = !msgs.length;
  sendBtn.disabled = busy || input.disabled;
  log.scrollTop = log.scrollHeight;
}

function updateLast() {
  const last = log.lastElementChild;
  const fresh = bubble(msgs[msgs.length - 1], msgs.length - 1);
  if (last) last.replaceWith(fresh); else log.append(fresh);
  const near = log.scrollHeight - log.scrollTop - log.clientHeight < 120;
  if (near) log.scrollTop = log.scrollHeight;
}

function send() {
  const q = input.value.trim();
  if (!q || busy || input.disabled) return;
  msgs.push({ role: "user", content: q });
  input.value = ""; grow();
  ask();
}

async function ask() {
  busy = true;
  const history = msgs.filter((m) => !m.error && m.content).map((m) => ({ role: m.role, content: m.content })).slice(-12);
  const bot = { role: "assistant", content: "", streaming: true };
  msgs.push(bot);
  render();
  try {
    const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history, decision_id: ctx.id, lang: getLang() }) });
    if (!r.ok || !r.body) throw new Error(`HTTP ${r.status}`);
    const reader = r.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let nl;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl).trim();
        buf = buf.slice(nl + 1);
        if (!line) continue;
        const ev = JSON.parse(line);
        if (ev.type === "meta") bot.meta = { searched: ev.searched, matched: ev.matched };
        else if (ev.type === "delta") { bot.content += ev.text; updateLast(); }
        else if (ev.type === "done") { bot.content = ev.answer; bot.cites = ev.cites; }
        else if (ev.type === "error") throw new Error(ev.detail);
      }
    }
    if (!bot.content) throw new Error("empty answer");
    delete bot.streaming;
  } catch (e) {
    console.error(e);
    msgs[msgs.length - 1] = { role: "assistant", content: "", error: String(e.message || e) };
  }
  busy = false;
  save();
  render();
  if (!panel.hidden) input.focus();
}
