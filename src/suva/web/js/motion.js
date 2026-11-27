// Page changes between the list and a ruling, animated on the page's own elements with the Web
// Animations API. No view-transition snapshots: Firefox places and scales those wrong under the
// page's CSS zoom (app.css), and a snapshot freezes the page while the next one loads.
//
//   list -> ruling   the rest of the list fades; the clicked card opens into the "why it matters" box
//                    while its title flies up and grows into the page heading; the page rises in around it
//   ruling -> list   the ruling fades; the "why it matters" box closes back into its card in the list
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

function openRuling(id) {
  const v = view();
  const card = v.querySelector(`.rcard[data-id="${CSS.escape(id)}"]`);
  const keep = card && onScreen(card) ? card : null;
  return {
    out: () => fadeOut(others(v, keep ? [keep] : [])),
    capture: () => {
      if (!keep) return null;
      const title = keep.querySelector(".rc-title");
      const cs = getComputedStyle(keep);
      return { box: rectOf(keep), radius: cs.borderRadius, bg: cs.backgroundColor, border: cs.borderColor,
        title: title && rectOf(title), font: title && fontPx(title), ghost: keep.cloneNode(true) };
    },
    enter: (from) => {
      const hero = v.querySelector(".hero-body");
      const h1 = v.querySelector(".hero-title");
      if (!from || !hero || !h1 || !onScreen(hero)) return rise(others(v, []));
      // the card itself, lifted off the old page, grows into the box; its text fades as it goes
      const g = ghost(from.ghost, from.box);
      g.querySelectorAll(".rc-title").forEach((el) => { el.style.visibility = "hidden"; });   // the heading takes over
      for (const c of g.children) play(c, [{ opacity: 1 }, { opacity: 0 }], { duration: 110, easing: "linear", fill: "forwards" });
      morph(g, from, hero);
      // the real box appears under the ghost as it lands
      play(hero, [{ opacity: 0 }, { opacity: 1 }], { duration: HANDOVER, delay: MORPH - HANDOVER, easing: "linear", fill: "backwards" });
      // the card title becomes the page heading
      if (from.title) {
        const to = rectOf(h1);
        const s = from.font / fontPx(h1);
        play(h1, [
          { transformOrigin: "0 0", transform: `translate(${from.title.x - to.x}px, ${from.title.y - to.y}px) scale(${s})` },
          { transformOrigin: "0 0", transform: "none" },
        ], { duration: MORPH, fill: "backwards" });
      }
      // the score pill sits right under the heading: it comes in once the heading has nearly landed
      const pills = v.querySelector(".hero-pills");
      rise(others(v, [hero, h1]).filter((el) => el !== pills), 30);
      if (pills) rise([pills], MORPH / 2);
    },
  };
}

function backToList(id) {
  const v = view();
  const hero = v.querySelector(".hero-body");
  const keep = hero && onScreen(hero) ? hero : null;
  return {
    out: () => fadeOut(others(v, keep ? [keep] : [])),
    capture: () => {
      if (!keep) return null;
      const cs = getComputedStyle(keep);
      return { box: rectOf(keep), radius: cs.borderRadius, bg: cs.backgroundColor, border: "transparent" };
    },
    enter: (from) => {
      const card = v.querySelector(`.rcard[data-id="${CSS.escape(id)}"]`);
      if (!from || !card || !onScreen(card)) return fade(others(v, []));
      // an empty box the shape of "why it matters" shrinks into the card, which fills in as it lands
      const g = ghost(document.createElement("div"), from.box);
      g.style.border = "1.5px solid transparent";
      morph(g, from, card);
      play(card, [{ opacity: 0 }, { opacity: 1 }], { duration: HANDOVER, delay: MORPH - HANDOVER, easing: "linear", fill: "backwards" });
      fade(others(v, [card]));
    },
  };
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

// a fixed box behind the page (z-index -1: page text, like the flying heading, passes over it)
function ghost(el, box) {
  el.setAttribute("aria-hidden", "true");
  el.inert = true;
  Object.assign(el.style, { position: "fixed", zIndex: "-1", margin: "0", overflow: "hidden", pointerEvents: "none", transition: "none",
    left: box.x + "px", top: box.y + "px", width: box.w + "px", height: box.h + "px" });
  document.body.append(el);
  ghosts.push(el);
  return el;
}

// grow or shrink a ghost from one box to where `target` sits, taking on its look, then let it go
function morph(g, from, target) {
  const to = rectOf(target);
  const cs = getComputedStyle(target);
  const border = parseFloat(cs.borderTopWidth) ? cs.borderColor : "transparent";   // no border: don't fade to currentColor
  const a = play(g, [
    { left: from.box.x + "px", top: from.box.y + "px", width: from.box.w + "px", height: from.box.h + "px",
      borderRadius: from.radius, backgroundColor: from.bg, borderColor: from.border },
    { left: to.x + "px", top: to.y + "px", width: to.w + "px", height: to.h + "px",
      borderRadius: cs.borderRadius, backgroundColor: cs.backgroundColor, borderColor: border },
  ], { duration: MORPH, fill: "forwards" });
  play(g, [{ opacity: 1 }, { opacity: 0 }], { duration: HANDOVER, delay: MORPH - HANDOVER, easing: "linear", fill: "forwards" });
  a.finished.then(() => setTimeout(() => { g.remove(); ghosts = ghosts.filter((x) => x !== g); }, 80), () => {});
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
