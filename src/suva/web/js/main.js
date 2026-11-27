// App shell: header, hash router, polling for new results and background jobs.
import { h, clear, icon, fmtDateTime } from "./util.js";
import { t, getLang, setLang, langs } from "./i18n.js";
import { S, on, loadMeta, refreshJobs, toast } from "./state.js";
import * as inbox from "./inbox.js";
import * as decision from "./decision.js";
import * as search from "./search.js";
import * as validation from "./validation.js";
import * as log from "./log.js";
import * as start from "./start.js";
import * as done from "./done.js";
import * as reading from "./reading.js";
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
  const name = { search: "search", validation: "validation", log: "log", start: "start", done: "done", reading: "reading" }[parts[0]] || "inbox";
  return { name, params };
}

const VIEWS = { inbox, decision, search, validation, log, start, done, reading };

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
  try {
    cleanup = VIEWS[r.name].mount(view, r.params) || null;
  } catch (e) {
    console.error(e);
    view.append(h("div", { class: "empty err" }, t("error") + ": " + e.message));
  }
  if (r.name !== "decision") window.scrollTo(0, 0);
  chat.setRoute(r);
}

function renderHeader() {
  clear(header);
  const jobsBtn = h("button", { class: "jobs-btn", type: "button", "aria-haspopup": "true", title: t("jobs"),
    onclick: (e) => { e.stopPropagation(); toggleJobs(); } }, icon("clock"), h("span", { class: "jobs-label", text: t("jobs") }),
    h("span", { class: "badge", id: "jobs-count", hidden: true }));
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
    h("div", { class: "top-right" }, jobsBtn, langSeg),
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
  const badge = document.getElementById("jobs-count");
  const active = S.jobs.filter((j) => j.status === "queued" || j.status === "running");
  if (badge) { badge.hidden = !active.length; badge.textContent = active.length; }
  const btn = header.querySelector(".jobs-btn");
  if (btn) btn.classList.toggle("busy", active.length > 0);
  const p = document.getElementById("jobs-panel");
  if (!p || p.hidden) return;
  clear(p);
  p.append(h("div", { class: "jobs-head", text: t("jobs") }));
  if (!S.jobs.length) { p.append(h("div", { class: "muted pad", text: t("jobs_none") })); return; }
  for (const j of S.jobs.slice(0, 15)) {
    p.append(h("a", { class: `job job-${j.status}`, href: `#/d/${encodeURIComponent(j.decision_id)}` },
      h("div", { class: "job-row" },
        h("b", { class: "case", text: j.case_number || j.decision_id }),
        h("span", { text: t(j.kind === "summarize" ? "job_summarize" : "job_score") }),
        h("span", { class: `pill st-${j.status}`, text: t("job_" + j.status) }),
        j.elapsed != null ? h("span", { class: "muted", text: t("elapsed", { s: Math.round(j.elapsed) }) }) : null),
      j.status === "running" && j.step ? h("div", { class: "job-step", text: j.step }) : null,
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
