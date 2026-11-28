// DOM + fetch helpers. All text goes through textContent: judgement texts are untrusted input.

export function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  let value;
  if (props) {
    for (const [k, v] of Object.entries(props)) {
      if (v == null || v === false) continue;
      // `value` must be set as a property (a textarea ignores the attribute) and after the
      // children exist (a select needs its options first).
      if (k === "value") { value = v; continue; }
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else if (k === "dataset") Object.assign(el.dataset, v);
      else if (k === "style") el.style.cssText = v;
      else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
      else if (k in el && typeof v !== "string") el[k] = v;
      else el.setAttribute(k, v === true ? "" : v);
    }
  }
  append(el, kids);
  if (value !== undefined) el.value = value;
  return el;
}

function append(el, kids) {
  for (const k of kids) {
    if (k == null || k === false) continue;
    if (Array.isArray(k)) append(el, k);
    else el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
}

export function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }

// append children, skipping null/false (Element.append would print "null")
export function add(el, ...kids) { append(el, kids); return el; }

// SVG icons (inline, no external requests)
const ICONS = {
  back: "M15 18l-6-6 6-6", next: "M9 18l6-6-6-6", prev: "M15 18l-6-6 6-6",
  ext: "M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5",
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3",
  check: "M5 12l5 5L20 7", x: "M6 6l12 12M18 6L6 18", edit: "M4 20h4L19 9l-4-4L4 16zM14 6l4 4",
  spark: "M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6",
  download: "M12 4v11M7 10l5 5 5-5M5 20h14", copy: "M9 9h10v10H9zM5 15V5h10",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  plus: "M12 5v14M5 12h14", list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2", log: "M4 4h16v16H4zM8 9h8M8 13h8M8 17h5",
  up: "M6 15l6-6 6 6", down: "M6 9l6 6 6-6", refresh: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2", alert: "M12 9v4M12 17h.01M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
  pair: "M3 5h7v14H3zM14 5h7v14h-7zM5.5 9h2M5.5 12h2M16.5 9h2M16.5 12h2",
  arch: "M3 4h7v6H3zM14 14h7v6h-7zM6.5 10v3.5a2.5 2.5 0 0 0 2.5 2.5h5",
  book: "M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5zM4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5",
};
export function icon(name, cls = "ic") {
  const ns = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ns, "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", cls); s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", ICONS[name] || ""); s.append(p);
  return s;
}

export class ApiError extends Error {
  constructor(status, detail) { super(detail || `HTTP ${status}`); this.status = status; this.detail = detail; }
}

export async function api(path, { method = "GET", body, blob = false } = {}) {
  const opt = { method, headers: {} };
  if (body !== undefined) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  if (!r.ok) {
    let detail = "";
    try { const j = await r.json(); detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); }
    catch (_) { detail = r.statusText; }
    throw new ApiError(r.status, detail);
  }
  if (blob) return { blob: await r.blob(), name: filenameOf(r) };
  return r.json();
}

function filenameOf(r) {
  const cd = r.headers.get("Content-Disposition") || "";
  const m = cd.match(/filename="([^"]+)"/);
  return m ? m[1] : "download";
}

export function saveBlob({ blob, name }) {
  const url = URL.createObjectURL(blob);
  const a = h("a", { href: url, download: name, style: "display:none" });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

export function fmtDate(iso) {
  if (!iso || iso.length < 10) return "";
  return `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`;
}
export function fmtDateTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const p = (n) => String(n).padStart(2, "0");
  return `${p(d.getDate())}.${p(d.getMonth() + 1)}.${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

export function debounce(fn, ms) {
  let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

export function store(key, value) {
  try {
    if (value === undefined) { const v = localStorage.getItem("suva." + key); return v == null ? null : JSON.parse(v); }
    localStorage.setItem("suva." + key, JSON.stringify(value));
  } catch (_) { return null; }
  return value;
}

// Text with \x02..\x03 highlight markers (from the search API) -> nodes with <mark>
export function marked(text) {
  const frag = document.createDocumentFragment();
  const parts = String(text || "").split(/(\x02[^\x03]*\x03)/);
  for (const p of parts) {
    if (p.startsWith("\x02")) frag.append(h("mark", { text: p.slice(1, -1) }));
    else if (p) frag.append(document.createTextNode(p));
  }
  return frag;
}

// "8C_178/2025" -> sortable key: year, chamber, number
export function caseKey(c) {
  const m = /^(\d+)([A-Z])_(\d+)\/(\d{4})$/.exec(c || "");
  if (!m) return "~" + (c || "");
  return `${m[4]}-${m[1].padStart(2, "0")}${m[2]}-${m[3].padStart(5, "0")}`;
}

// The triage explanation opens with "8C_137/2025: ..."; the case number already sits next to it, so drop it.
export function dropCase(text, c) {
  if (!text || !c || !text.startsWith(c)) return text || "";
  return text.slice(c.length).replace(/^\s*[:–—-]\s*/, "");
}

// Word diff (LCS) for "changes vs. AI draft"
export function wordDiff(a, b) {
  const A = (a || "").split(/(\s+)/).filter((x) => x !== "");
  const B = (b || "").split(/(\s+)/).filter((x) => x !== "");
  const n = A.length, m = B.length;
  if (n * m > 4e6) return [{ op: "del", text: a }, { op: "add", text: b }];
  const L = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = []; let i = 0, j = 0;
  const push = (op, text) => { const last = out[out.length - 1]; if (last && last.op === op) last.text += text; else out.push({ op, text }); };
  while (i < n && j < m) {
    if (A[i] === B[j]) { push("eq", A[i]); i++; j++; }
    else if (L[i + 1][j] >= L[i][j + 1]) push("del", A[i++]);
    else push("add", B[j++]);
  }
  while (i < n) push("del", A[i++]);
  while (j < m) push("add", B[j++]);
  return out;
}

export function diffCounts(parts) {
  const words = (s) => (s.match(/\S+/g) || []).length;
  let a = 0, r = 0;
  for (const p of parts) { if (p.op === "add") a += words(p.text); if (p.op === "del") r += words(p.text); }
  return { a, r };
}
