// App shell: header, hash router, polling for new results and background jobs.
import { h, clear, icon, fmtDateTime } from "./util.js";
import { t, getLang, setLang, langs } from "./i18n.js";
import { S, on, loadMeta, refreshJobs, toast, prefetchDecision } from "./state.js";
import * as motion from "./motion.js";
import * as inbox from "./inbox.js";
import * as decision from "./decision.js";
import * as search from "./search.js";
import * as validation from "./validation.js";
import * as log from "./log.js";
import * as start from "./start.js";
import * as done from "./done.js";
import * as reading from "./reading.js";
import * as review from "./review.js";
import * as chat from "./chat.js";

const header = document.getElementById("top");
const view = document.getElementById("view");
let cleanup = null;
let current = { name: "", params: {} };

const NAV = [
  ["inbox", "#/", "nav_inbox", "list"],
  ["validation", "#/validation", "nav_validation", "chart"],
  ["log", "#/log", "nav_log", "log"],
  ["search", "#/search", "nav_search", "search"],
];

function parseHash() {
  const raw = location.hash.replace(/^#/, "") || "/";
  const [path, qs] = raw.split("?");
  const params = Object.fromEntries(new URLSearchParams(qs || ""));
  const parts = path.split("/").filter(Boolean);
  if (parts[0] === "add") return { name: "search", params: { q: params.case || "" } };   // the old add page
  if (parts[0] === "d" && parts[1]) return { name: "decision", params: { ...params, id: decodeURIComponent(parts[1]) } };
  if (parts[0] === "review" && parts[1]) return { name: "review", params: { ...params, id: decodeURIComponent(parts[1]) } };
  const name = { search: "search", validation: "validation", log: "log", start: "start", done: "done", reading: "reading" }[parts[0]] || "inbox";
  return { name, params };
}

const VIEWS = { inbox, decision, search, validation, log, start, done, reading, review };

let lastHash = location.hash;
function route() {
  const r = parseHash();
  // unsaved summary edits: ask before leaving the view (nav links, back button, language switch)
  if (S.leaveGuard && current.name && !S.leaveGuard()) {
    history.replaceState(null, "", lastHash);
    return;
  }
  lastHash = location.hash;
  // the inbox keeps its own state in the hash; avoid a full re-render when only its filters change
  if (r.name === current.name && r.name === "inbox" && inbox.handlesHash && inbox.handlesHash(r.params)) {
    current = r; return;
  }
  changePage(current, r);
}

// List -> ruling, ruling -> list and ruling -> next ruling animate (motion.js); everything else swaps
// at once. A newer page change (fast clicks, J held down) cuts the running one short.
let seq = 0;
async function changePage(prev, r) {
  const my = ++seq;
  motion.stop();
  const move = motion.plan(prev, r);
  if (!move) { swap(prev, r); return; }
  if (r.name === "decision") prefetchDecision(r.params.id);   // loads while the old page fades
  await move.out();
  if (my !== seq) return;
  const from = move.capture();
  view.style.opacity = "0";   // the new page shows once drawn, not as "Loading…"
  await swap(prev, r);
  if (my !== seq) return;
  view.style.opacity = "";
  move.enter(from);
}

// Views that load data first (list, ruling) say when they have drawn it, so an animated change
// lands on the finished page. Capped, so a slow load shows its own "Loading…" instead of nothing.
function swap(prev, r) {
  if (typeof cleanup === "function") cleanup();
  cleanup = null;
  S.leaveGuard = null;
  current = r;
  S.gen++;
  renderHeader();
  // Start and the reading screen fill the window on their own, without the header
  const full = r.name === "start" || r.name === "reading";
  header.hidden = full;
  document.body.classList.toggle("is-start", full);
  clear(view);
  view.className = "view view-" + r.name;
  let ready;
  const drawn = new Promise((res) => { ready = res; setTimeout(res, 350); });
  const V = VIEWS[r.name];
  try {
    cleanup = V.mount(view, r.params, ready) || null;
  } catch (e) {
    console.error(e);
    view.append(h("div", { class: "empty err" }, t("error") + ": " + e.message));
  }
  if (!V.waitsForReady) ready();
  // paging J/K between rulings keeps the reading position; arriving from anywhere else starts at the top
  if (r.name !== "decision" || prev.name !== "decision") window.scrollTo(0, 0);
  chat.setRoute(r);
  return drawn;
}

function renderHeader() {
  clear(header);
  // the label says what runs right now ("Idle", "Summarising 8C_256/2025", "2 jobs · …"), see renderJobs
  const jobsBtn = h("button", { class: "jobs-btn", type: "button", "aria-haspopup": "true", title: t("jobs_title"),
    onclick: (e) => { e.stopPropagation(); toggleJobs(); } }, icon("clock"), h("span", { class: "jobs-label", id: "jobs-label", text: t("jobs_idle") }));
  const nav = h("nav", { class: "nav", "aria-label": "Navigation" },
    NAV.map(([name, href, key, ic]) => h("a", { href, class: current.name === name ? "on" : "", title: t(key),
      "aria-current": current.name === name ? "page" : null }, icon(ic), h("span", { text: t(key) }))));
  const langSeg = h("div", { class: "lang-seg", role: "group", "aria-label": t("lang_switch") },
    langs().map((l) => h("button", { type: "button", class: getLang() === l ? "on" : "", "aria-pressed": String(getLang() === l), text: l.toUpperCase(),
      onclick: () => {
        if (getLang() === l) return;
        if (S.leaveGuard && !S.leaveGuard()) return;
        S.leaveGuard = null;
        setLang(l); current.name = ""; route();
      } })));
  header.append(
    h("a", { class: "brand", href: "#/start", "aria-label": "Briefcase" }, h("img", { class: "brand-logo", src: "/static/assets/brand-case.webp", alt: "Briefcase", width: 185, height: 160 })),
    nav,
    h("div", { class: "top-right" }, chat.askButton(), jobsBtn, langSeg),
    h("div", { class: "jobs-panel", id: "jobs-panel", hidden: true }),
    h("div", { class: "banner", id: "banner", hidden: true }),
  );
  renderJobs(); renderBanner();
}

function renderBanner() {
  const b = document.getElementById("banner");
  if (!b || !S.meta) return;
  const off = !S.meta.llm.configured;
  b.hidden = !off;
  b.textContent = off ? t("llm_off") : "";
}

function toggleJobs(force) {
  const p = document.getElementById("jobs-panel");
  if (!p) return;
  p.hidden = force === undefined ? !p.hidden : !force;
  if (!p.hidden) renderJobs();
}
document.addEventListener("click", (e) => {
  const p = document.getElementById("jobs-panel");
  if (p && !p.hidden && !p.contains(e.target)) p.hidden = true;
});

function renderJobs() {
  const active = S.jobs.filter((j) => j.status === "queued" || j.status === "running");
  const label = document.getElementById("jobs-label");
  if (label) {
    const lead = active.find((j) => j.status === "running") || active[0];
    const doing = lead ? t("job_doing_" + lead.kind, { c: lead.case_number || lead.decision_id }) : "";
    label.textContent = !active.length ? t("jobs_idle") : active.length === 1 ? doing : t("jobs_n", { n: active.length }) + " · " + doing;
  }
  const btn = header.querySelector(".jobs-btn");
  if (btn) btn.classList.toggle("busy", active.length > 0);
  const p = document.getElementById("jobs-panel");
  if (!p || p.hidden) return;
  clear(p);
  p.append(h("div", { class: "jobs-head", text: t("jobs_title") }));
  if (!S.jobs.length) { p.append(h("div", { class: "muted pad", text: t("jobs_none") })); return; }
  for (const j of S.jobs.slice(0, 15)) {
    p.append(h("a", { class: `job job-${j.status}`, href: `#/d/${encodeURIComponent(j.decision_id)}` },
      h("div", { class: "job-row" },
        h("b", { class: "case", text: j.case_number || j.decision_id }),
        h("span", { text: t({ summarize: "job_summarize", score: "job_score", passages: "job_passages" }[j.kind] || "log_title") }),
        h("span", { class: `pill st-${j.status}`, text: t("job_" + j.status) }),
        j.elapsed != null ? h("span", { class: "muted", text: t("elapsed", { s: Math.round(j.elapsed) }) }) : null),
      j.status === "running" && j.step ? h("div", { class: "job-step", text: j.step_key ? t(j.step_key, j.step_args) : j.step }) : null,
      j.status === "error" ? h("div", { class: "job-err", text: t("err_" + (j.error_code || "failed")) + (j.error ? " — " + j.error : "") }) : null,
      j.finished_at ? h("div", { class: "muted small", text: fmtDateTime(new Date(j.finished_at * 1000).toISOString()) }) : null));
  }
}

on("jobs", renderJobs);
on("meta", renderBanner);
on("data-changed", () => { if (current.name === "inbox") toast(t("data_updated")); });

window.addEventListener("hashchange", route);

async function boot() {
  if (!location.hash) history.replaceState(null, "", "#/start");
  try { await loadMeta(); } catch (e) { console.error(e); }
  chat.init();
  route();
  refreshJobs();
  setInterval(() => { if (!document.hidden) loadMeta().catch(() => {}); }, 20000);
}
boot();
