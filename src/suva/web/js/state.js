// Shared client state: server meta, cached decision lists, background jobs, toasts, events.
import { api, h, icon, store } from "./util.js";
import { t } from "./i18n.js";

const listeners = new Map();
export function on(ev, fn) {
  if (!listeners.has(ev)) listeners.set(ev, new Set());
  listeners.get(ev).add(fn);
  return () => listeners.get(ev).delete(fn);
}
export function emit(ev, data) { for (const fn of listeners.get(ev) || []) { try { fn(data); } catch (e) { console.error(e); } } }

export const S = {
  meta: null,
  lists: new Map(),        // pool -> {items, version, byId}
  order: { ids: [], label: "", route: "#/" },  // current inbox order, for prev/next in the decision view
  jobs: [],
  gen: 0,                  // bumped on every route change; async view code checks it before touching the DOM
};

// ---------------------------------------------------------------- scoring method (Briefcase triage | relevance pack)
// The relevance pack is a second score (suva.relevance); the toggle switches the list and the assessment.
export function relevanceAvailable() { return !!(S.meta && S.meta.methods && S.meta.methods.relevance && S.meta.methods.relevance.available); }
export function getMethod() { return relevanceAvailable() && store("method") === "relevance" ? "relevance" : "triage"; }
export function setMethod(m) { store("method", m); emit("method-changed", m); }

// score / band / reason of a list row (or a decision's triage + relevance rows) under the current method.
// An expert override pins the shown score the same way in both methods (relevant >= 90, not relevant <= 5).
export function view(r, method = getMethod()) {
  if (method !== "relevance") return { score: r.score, band: r.score == null ? "none" : (r.band || "low"), tie: r.rule_score || 0, method };
  let score = r.rel_score, band = r.rel_score == null ? "outside" : (r.rel_band || "low");
  if (score != null && r.override === 1) { score = Math.max(score, 90); band = "high"; }
  if (score != null && r.override === 0) { score = Math.min(score, 5); band = "low"; }
  return { score, band, tie: r.rel_score || 0, method, verdict: r.rel_verdict, court_action: r.rel_court_action };
}

export function defaultPool() { return (S.meta && S.meta.default_pool) || "q2-2026-decided"; }

export async function loadMeta() {
  const m = await api("/api/meta");
  const changed = S.meta && S.meta.version !== m.version;
  S.meta = m;
  emit("meta", m);
  if (changed) emit("data-changed", m);
  return m;
}

export async function loadList(pool, { force = false } = {}) {
  const cached = S.lists.get(pool);
  if (cached && !force && S.meta && cached.version === S.meta.version) return cached;
  const r = await api(`/api/decisions?pool=${encodeURIComponent(pool)}`);
  const entry = { items: r.items, version: r.version, byId: new Map(r.items.map((x) => [x.id, x])) };
  S.lists.set(pool, entry);
  return entry;
}

export function invalidateLists() { S.lists.clear(); }

// A ruling starts loading when the pointer rests on its row (or the next one is due), so the click
// finds it ready and the page change runs at once. Kept briefly; the decision view refreshes itself after.
const prefetched = new Map();   // id -> { at, data, original }
const FRESH_MS = 20000;
export function prefetchDecision(id) {
  const hit = prefetched.get(id);
  if (!id || (hit && Date.now() - hit.at < FRESH_MS)) return;
  const enc = encodeURIComponent(id);
  const p = { at: Date.now(), data: api(`/api/decisions/${enc}`), original: api(`/api/decisions/${enc}/original`).then((r) => r.paras, () => null) };
  p.data.catch(() => prefetched.delete(id));
  prefetched.set(id, p);
}
export function takePrefetched(id) {
  const p = prefetched.get(id);
  prefetched.delete(id);
  return p && Date.now() - p.at < FRESH_MS ? p : null;
}

// ------------------------------------------------------------------ jobs
let jobTimer = null;
const seenDone = new Set();

export async function refreshJobs() {
  let jobs;
  try { jobs = await api("/api/jobs"); } catch (_) { return; }
  const before = new Map(S.jobs.map((j) => [j.id, j.status]));
  S.jobs = jobs;
  for (const j of jobs) {
    const was = before.get(j.id);
    if ((j.status === "done" || j.status === "error") && was && was !== j.status && !seenDone.has(j.id)) {
      seenDone.add(j.id);
      if (j.kind === "lessons" || j.kind === "intent") { emit("job-finished", j); continue; }   // shown in the decision view, not as a toast
      const kind = t("job_" + (j.kind === "summarize" || j.kind === "passages" ? j.kind : "score"));
      const flagged = j.kind === "passages" && j.result ? Object.values(j.result).reduce((n, r) => n + ((r && r.flagged) || 0), 0) : 0;
      if (j.status === "done" && flagged) toast(t("passages_flagged_toast", { n: flagged, c: j.case_number || j.decision_id }), "err");
      else if (j.status === "done") toast(t("job_done_toast", { kind, c: j.case_number || j.decision_id }), "ok");
      else toast(t("job_error_toast", { kind, c: j.case_number || j.decision_id }) + " " + t("err_" + (j.error_code || "failed")), "err");
      invalidateLists();
      emit("job-finished", j);
    }
  }
  emit("jobs", jobs);
  scheduleJobs();
}

export function activeJobs(decisionId) {
  return S.jobs.filter((j) => (j.status === "queued" || j.status === "running") && (!decisionId || j.decision_id === decisionId));
}

function scheduleJobs() {
  clearTimeout(jobTimer);
  jobTimer = setTimeout(refreshJobs, activeJobs().length ? 1500 : 15000);
}

export async function startJob(decisionId, kind = "summarize", opts = {}) {
  const j = await api(`/api/decisions/${encodeURIComponent(decisionId)}/jobs`, { method: "POST", body: { kind, ...opts } });
  S.jobs = [j, ...S.jobs.filter((x) => x.id !== j.id)];
  emit("jobs", S.jobs);
  scheduleJobs();
  return j;
}

// a job the server started on its own (e.g. the lessons scan after a summary edit)
export function trackJob(j) {
  if (!j || !j.id) return;
  S.jobs = [j, ...S.jobs.filter((x) => x.id !== j.id)];
  emit("jobs", S.jobs);
  scheduleJobs();
}

export async function startJobs(ids, kind = "summarize") {
  const js = await api("/api/jobs", { method: "POST", body: { kind, ids } });
  const known = new Set(js.map((j) => j.id));
  S.jobs = [...js, ...S.jobs.filter((x) => !known.has(x.id))];
  emit("jobs", S.jobs);
  scheduleJobs();
  return js;
}

// ------------------------------------------------------------------ toasts
export function toast(msg, kind = "info") {
  const box = document.getElementById("toasts");
  if (!box) return;
  const el = h("div", { class: `toast toast-${kind}`, role: "status" },
    icon(kind === "err" ? "alert" : kind === "ok" ? "check" : "spark"), h("span", { text: msg }));
  box.append(el);
  setTimeout(() => el.classList.add("gone"), kind === "err" ? 9000 : 3500);
  setTimeout(() => el.remove(), kind === "err" ? 9600 : 4100);
}

export function errText(e) {
  if (e && e.status === 409) return t("error") + ": " + (e.detail || "");
  return t("error") + ": " + ((e && (e.detail || e.message)) || "");
}
