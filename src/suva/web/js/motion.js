// Page changes between the list and a ruling, animated on the page's own elements with the Web
// Animations API. No view-transition snapshots: Firefox places and scales those wrong under the
// page's CSS zoom (app.css), and a snapshot freezes the page while the next one loads.
//
//   list -> ruling   the rest of the list fades; the clicked card opens into the "why it matters" box,
//                    its title, question and score fly to the heading, the box text and the importance
//                    pill; the page rises in around them
//   ruling -> list   the ruling fades; the box closes back into its card and the three fly home
//   ruling -> next   the content slides one step left (or right for previous); the toolbar stays put
//
// main.js calls plan() for each page change: out() before the swap, capture() just before it,
// enter() once the new page is drawn. stop() ends whatever is still running when the next change starts.
import { S } from "./state.js";

const EASE = "cubic-bezier(.2, .8, .2, 1)";   // quick start, soft landing
const OUT = 100;      // the old page fading
const MORPH = 340;    // a card opening into the page, or closing back
const HANDOVER = 200; // its second half: the ghost is nearly in place, the real element fades in under it
const RISE = 280;     // the rest of the new page coming in

let running = [];
let ghosts = [];

const view = () => document.getElementById("view");

export function plan(prev, r) {
  if (document.hidden || matchMedia("(prefers-reduced-motion: reduce)").matches || !Element.prototype.animate) return null;
  measureZoom();
  const move = prev.name + ">" + r.name;
  if (move === "inbox>decision") return openRuling(r.params.id);
  if (move === "decision>inbox") return backToList(prev.params.id);
  if (move === "decision>decision" && prev.params.id !== r.params.id) return nextRuling(prev.params.id, r.params.id);
  return null;
}

// a new page change started: put everything back as it would be without animation
export function stop() {
  for (const a of running) a.cancel();
  running = [];
  for (const g of ghosts) g.remove();
  ghosts = [];
  const v = view();
  if (v) v.style.opacity = "";
}

// ------------------------------------------------------------------ the three moves

// What carries over between a card in the list and the top of its ruling page:
// [in the card, on the ruling page, how it scales]. Each flies from one to the other, cross-fading on the way.
const PARTS = [
  [".rc-title", ".hero-title", "text"],      // the title grows into the heading
  [".rc-reason", ".rel-why .expl", "text"],  // the question moves into "Why it matters"
  [".score", ".imp-pill", "shape"],          // the score circle becomes the importance pill
];
const CARD = 0, PAGE = 1;

function openRuling(id) {
  const v = view();
  const card = v.querySelector(`.rcard[data-id="${CSS.escape(id)}"]`);
  const keep = card && onScreen(card) ? card : null;
  return {
    out: () => fadeOut(others(v, keep ? [keep] : [])),
    capture: () => keep && capture(keep, keep, CARD),
    enter: (from) => {
      const hero = v.querySelector(".hero-body");
      if (!from || !hero || !onScreen(hero)) return rise(others(v, []));
      // the card opens into "Why it matters"; title, question and score fly to their places
      const flying = land(from, hero, v, PAGE);
      // the rest of the page rises in around it; what sits next to the heading waits until it has landed
      const head = v.querySelector(".hero-head");
      const rest = others(v, [hero, ...flying]);
      rise(rest.filter((el) => !head || !head.contains(el)), 30);
      rise(rest.filter((el) => head && head.contains(el)), MORPH / 2);
    },
  };
}

function backToList(id) {
  const v = view();
  const hero = v.querySelector(".hero-body");
  const keep = hero && onScreen(hero) ? hero : null;
  const kept = () => [keep, ...PARTS.map((p) => v.querySelector(p[PAGE])).filter((el) => el && onScreen(el))];
  return {
    out: () => fadeOut(others(v, keep ? kept() : [])),
    capture: () => keep && capture(keep, v, PAGE),
    enter: (from) => {
      const card = v.querySelector(`.rcard[data-id="${CSS.escape(id)}"]`);
      if (!from || !card || !onScreen(card)) return fade(others(v, []));
      // "Why it matters" closes back into the card; heading, question and pill fly home
      land(from, card, card, CARD);
      fade(others(v, [card]));
    },
  };
}

// Before the swap: where the box and each carried part sit, how they look, and copies to fly.
function capture(box, scope, side) {
  const cs = getComputedStyle(box);
  const parts = PARTS.map((p) => {
    const el = scope.querySelector(p[side]);
    return el && onScreen(el) ? { rect: rectOf(el), font: fontPx(el), copy: copyOf(el) } : null;
  });
  const shell = box.cloneNode(true);   // the box with its other contents, which fade as it moves
  for (const p of PARTS) shell.querySelectorAll(p[side]).forEach((el) => { el.style.visibility = "hidden"; });
  return { box: rectOf(box), look: lookOf(cs), parts, shell };
}

// After the swap: the old box (a ghost behind the page) morphs into `box`, each captured part flies
// to its counterpart under `scope`, and the rest of `box` fills in as the ghost lands. Returns the
// elements that flew, so the caller leaves them out of its own animation.
function land(from, box, scope, side) {
  const g = ghost(from.shell, from.box);
  for (const c of g.children) play(c, [{ opacity: 1 }, { opacity: 0 }], { duration: 110, easing: "linear", fill: "forwards" });
  morph(g, from, box);
  // the real box takes over its own background as the ghost fades
  const end = lookOf(getComputedStyle(box));
  play(box, [{ backgroundColor: "transparent", borderColor: "transparent", boxShadow: "none" },
    { backgroundColor: end.backgroundColor, borderColor: end.borderColor, boxShadow: getComputedStyle(box).boxShadow }],
    { duration: HANDOVER, delay: MORPH - HANDOVER, easing: "linear", fill: "backwards" });
  const flying = [];
  PARTS.forEach((p, i) => {
    const el = scope.querySelector(p[side]);
    if (!from.parts[i] || !el || !onScreen(el)) return;
    fly(from.parts[i], el, p[2]);
    flying.push(el);
  });
  // whatever else is in the box (labels, chips, buttons, dates) comes in at the end
  fade(others(box, flying), MORPH * 0.35);
  return flying;
}

// The old element (a copy) and the new one travel the same path, scaled to each other's size;
// the swap happens early (old gone by a third of the way): two wrappings of one text side by side read as a smear.
function fly(from, el, mode) {
  const to = rectOf(el);
  const text = mode === "text";
  const k = text ? fontPx(el) / from.font : to.h / from.rect.h;
  const [ox, oy] = text ? [from.rect.x, from.rect.y] : [from.rect.x + from.rect.w / 2, from.rect.y + from.rect.h / 2];
  const [nx, ny] = text ? [to.x, to.y] : [to.x + to.w / 2, to.y + to.h / 2];
  const origin = text ? "0 0" : "50% 50%";
  const c = ghost(from.copy, from.rect, 1);
  c.style.transformOrigin = origin;
  play(c, [{ transform: "none" }, { transform: `translate(${nx - ox}px, ${ny - oy}px) scale(${k})` }], { duration: MORPH, fill: "forwards" });
  play(c, [{ opacity: 1 }, { opacity: 0, offset: 0.35 }, { opacity: 0 }], { duration: MORPH, easing: "linear", fill: "forwards" });
  el.style.transformOrigin = origin;
  const a = play(el, [{ transform: `translate(${ox - nx}px, ${oy - ny}px) scale(${1 / k})` }, { transform: "none" }], { duration: MORPH, fill: "backwards" });
  play(el, [{ opacity: 0 }, { opacity: 0, offset: 0.1 }, { opacity: 1, offset: 0.45 }, { opacity: 1 }], { duration: MORPH, easing: "linear", fill: "backwards" });
  a.finished.then(() => setTimeout(() => c.remove(), 0), () => {}).finally(() => { el.style.transformOrigin = ""; });
}

function nextRuling(fromId, toId) {
  const v = view();
  const ids = S.order.ids || [];
  const dir = ids.indexOf(toId) < ids.indexOf(fromId) ? -1 : 1;
  // the toolbar (back, export, prev/next) and the action bar are the same on both pages
  const moving = () => others(v, [...v.querySelectorAll(":scope > .dec-top, :scope > .action-bar")]);
  return {
    out: () => fadeOut(moving(), { transform: `translateX(${-dir * 28}px)` }),
    capture: () => null,
    enter: () => {
      for (const el of moving()) {
        play(el, [{ opacity: 0, transform: `translateX(${dir * 36}px)` }, { opacity: 1, transform: "none" }],
          { duration: RISE, fill: "backwards" });
      }
    },
  };
}

// ------------------------------------------------------------------ building blocks

function play(el, frames, opts) {
  const a = el.animate(frames, { easing: EASE, ...opts });
  running.push(a);
  a.finished.then(() => { running = running.filter((x) => x !== a); }, () => {});
  return a;
}

// fade (and optionally move) the old page's elements; resolves when they are gone
function fadeOut(els, to = {}) {
  const anims = els.filter(onScreen).map((el) =>
    play(el, [{ opacity: 1 }, { opacity: 0, ...to }], { duration: OUT, easing: "cubic-bezier(.4, 0, 1, 1)", fill: "forwards" }));
  return Promise.all(anims.map((a) => a.finished.catch(() => {})));
}

function rise(els, delay = 0) {
  els.filter(onScreen).forEach((el, i) =>
    play(el, [{ opacity: 0, transform: "translateY(16px)" }, { opacity: 1, transform: "none" }],
      { duration: RISE, delay: delay + Math.min(i, 5) * 25, fill: "backwards" }));
}

function fade(els, delay = 0) {
  els.filter(onScreen).forEach((el) =>
    play(el, [{ opacity: 0 }, { opacity: 1 }], { duration: 200, delay, easing: "linear", fill: "backwards" }));
}

// a fixed copy over the page's place: a box behind the page (z -1: the flying text passes over it),
// or flying text above it (z 1, still under the sticky header)
function ghost(el, box, z = -1) {
  el.setAttribute("aria-hidden", "true");
  el.inert = true;
  Object.assign(el.style, { position: "fixed", zIndex: String(z), margin: "0", boxSizing: "border-box", overflow: "hidden", pointerEvents: "none", transition: "none",
    left: box.x + "px", top: box.y + "px", width: box.w + "px", height: box.h + "px" });
  document.body.append(el);
  ghosts.push(el);
  return el;
}

// grow or shrink a ghost from one box to where `target` sits, taking on its look, then let it go
function morph(g, from, target) {
  const to = rectOf(target);
  const a = play(g, [
    { left: from.box.x + "px", top: from.box.y + "px", width: from.box.w + "px", height: from.box.h + "px", ...from.look },
    { left: to.x + "px", top: to.y + "px", width: to.w + "px", height: to.h + "px", ...lookOf(getComputedStyle(target)) },
  ], { duration: MORPH, fill: "forwards" });
  play(g, [{ opacity: 1 }, { opacity: 0 }], { duration: HANDOVER, delay: MORPH - HANDOVER, easing: "linear", fill: "forwards" });
  a.finished.then(() => setTimeout(() => { g.remove(); ghosts = ghosts.filter((x) => x !== g); }, 80), () => {});
}

// a box's surface: background, border colour, corners
function lookOf(cs) {
  return { backgroundColor: cs.backgroundColor, borderRadius: cs.borderRadius,
    borderColor: parseFloat(cs.borderTopWidth) ? cs.borderColor : "transparent" };   // no border: not currentColor
}

// a detached copy of an element that looks the same outside its page (its styles can depend on its parents)
const KEEP = ["fontFamily", "fontSize", "fontWeight", "fontStyle", "lineHeight", "color", "letterSpacing", "textAlign", "textWrap", "whiteSpace", "display", "webkitLineClamp",
  "webkitBoxOrient", "overflow", "backgroundColor", "borderRadius", "padding"];
function copyOf(el) {
  const c = el.cloneNode(true);
  const cs = getComputedStyle(el);
  for (const p of KEEP) if (cs[p] !== undefined) c.style[p] = cs[p];
  c.removeAttribute("href");
  return c;
}

// everything under root except `keep` and the elements that contain them
function others(root, keep) {
  const out = [];
  (function walk(el) {
    for (const c of el.children) {
      if (keep.includes(c)) continue;
      if (keep.some((k) => c.contains(k))) walk(c);
      else out.push(c);
    }
  })(root);
  return out;
}

function onScreen(el) {
  const r = el.getBoundingClientRect();
  return r.bottom > 0 && r.top < innerHeight && r.width > 0;
}

// html has CSS zoom; getBoundingClientRect and CSS pixels can disagree by that factor depending on
// the browser. plan() measures it for each page change; boxes are handed out in CSS pixels.
let k = 1;
function measureZoom() {
  const d = document.createElement("div");
  d.style.cssText = "position:fixed;left:0;top:0;width:100px;height:1px;visibility:hidden;pointer-events:none";
  document.body.append(d);
  k = d.getBoundingClientRect().width / 100 || 1;
  d.remove();
}
function rectOf(el) {
  const r = el.getBoundingClientRect();
  return { x: r.left / k, y: r.top / k, w: r.width / k, h: r.height / k };
}
const fontPx = (el) => parseFloat(getComputedStyle(el).fontSize) || 16;
