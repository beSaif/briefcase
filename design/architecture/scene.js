// Lays out the architecture diagram as Excalidraw element skeletons. Runs in the browser (make.mjs),
// so text is measured in Excalifont itself and every box fits its words.

const C = {
  ink: "#1b2230", ink2: "#3d4757", muted: "#646e7d", line: "#b3a79a",
  cognac: "#8b3a12", cognacText: "#7a3a1c", cognacWeak: "#f6ebe3", panel: "#ffffff", paper: "#faf7f2",
};
const FONT = 5;   // Excalifont
const LH = 1.25;  // Excalidraw's line height for Excalifont

const COL = 330, GAP = 74, PAD = 18, INNER = COL - 2 * PAD, BOXPAD = 14, STEPGAP = 34;
const T_TITLE = 22, T_DETAIL = 17, T_STAGE = 32, T_WHEN = 18;

const ctx = document.createElement("canvas").getContext("2d");
function width(text, size) { ctx.font = `${size}px Excalifont`; return ctx.measureText(text).width; }
function wrap(text, size, max) {
  return text.split("\n").flatMap((para) => {
    const lines = [];
    let cur = "";
    for (const w of para.split(" ")) {
      const next = cur ? cur + " " + w : w;
      if (cur && width(next, size) > max) { lines.push(cur); cur = w; } else cur = next;
    }
    return [...lines, cur];
  }).join("\n");
}
const lines = (t) => t.split("\n").length;
const textH = (t, size) => lines(t) * size * LH;

const base = { roughness: 1, strokeWidth: 2, fillStyle: "solid" };
const rect = (x, y, w, h, o = {}) => ({ type: "rectangle", x, y, width: w, height: h, roundness: { type: 3 }, ...base, ...o });
const text = (x, y, t, size, color, o = {}) => ({ type: "text", x, y, text: t, fontSize: size, fontFamily: FONT, strokeColor: color, ...o });
const arrow = (x, y, pts, o = {}) => ({ type: "arrow", x, y, points: pts, roughness: 1, strokeWidth: 2, strokeColor: C.ink2,
  endArrowhead: "arrow", startArrowhead: null, roundness: null, ...o });

export function build(L, vars) {
  const fill = (s) => s.replace(/\{(\w)\}/g, (_, k) => vars[k] ?? "");
  const out = [];
  const top = 76;   // stage frames start below the stage headers

  // one step box: title and detail stacked; Apertus steps in cognac
  function stepBox(x, y, w, title, detail, ai) {
    const tt = wrap(fill(title), T_TITLE, w - 2 * BOXPAD);
    const dt = wrap(fill(detail), T_DETAIL, w - 2 * BOXPAD);
    const h = BOXPAD + textH(tt, T_TITLE) + 6 + textH(dt, T_DETAIL) + BOXPAD;
    out.push(rect(x, y, w, h, ai
      ? { strokeColor: C.cognac, backgroundColor: C.cognacWeak, strokeWidth: 2.5 }
      : { strokeColor: C.ink2, backgroundColor: C.panel }));
    out.push(text(x + BOXPAD, y + BOXPAD, tt, T_TITLE, ai ? C.cognac : C.ink));
    out.push(text(x + BOXPAD, y + BOXPAD + textH(tt, T_TITLE) + 6, dt, T_DETAIL, ai ? C.cognacText : C.muted));
    return h;
  }
  const down = (cx, y0, y1, color = C.ink2) => out.push(arrow(cx, y0 + 4, [[0, 0], [0, y1 - y0 - 8]], { strokeColor: color }));

  // stages: lay out the contents first, then draw the frames at one shared height
  const frames = [];
  L.stages.forEach((st, i) => {
    const x = i * (COL + GAP);
    out.push({ type: "ellipse", x, y: 4, width: 44, height: 44, ...base, strokeColor: C.ink, backgroundColor: C.ink,
      label: { text: String(i + 1), fontSize: 22, fontFamily: FONT, strokeColor: "#ffffff" } });
    out.push(text(x + 58, 0, st.title, T_STAGE, C.ink));
    out.push(text(x + 60, 40, st.when, T_WHEN, C.muted));

    let y = top + PAD + 4, afterFork = false;
    const cx = x + COL / 2;
    st.steps.forEach((s, j) => {
      if (j && !afterFork) down(cx, y - STEPGAP, y);
      afterFork = false;
      if (Array.isArray(s)) { y += stepBox(x + PAD, y, INNER, s[0], s[1], s[2]) + STEPGAP; return; }
      // the fork: a diamond, then Apertus (left) and rules (right) side by side, joining again below
      const dh = 118;
      out.push({ type: "diamond", x: x + PAD + 20, y, width: INNER - 40, height: dh, ...base, strokeColor: C.ink2, backgroundColor: C.paper,
        label: { text: s.fork, fontSize: T_DETAIL + 1, fontFamily: FONT, strokeColor: C.ink } });
      const by = y + dh + 44, bw = (INNER - 14) / 2;
      const lx = x + PAD, rx = x + PAD + bw + 14;
      const bt = [wrap(s.yes, T_DETAIL, bw - 2 * BOXPAD), wrap(s.no, T_DETAIL, bw - 2 * BOXPAD)];
      const bh = Math.max(...bt.map((t) => textH(t, T_DETAIL))) + 2 * BOXPAD;
      out.push(rect(lx, by, bw, bh, { strokeColor: C.cognac, backgroundColor: C.cognacWeak, strokeWidth: 2.5 }));
      out.push(text(lx + BOXPAD, by + BOXPAD, bt[0], T_DETAIL, C.cognac));
      out.push(rect(rx, by, bw, bh, { strokeColor: C.ink2, backgroundColor: C.panel }));
      out.push(text(rx + BOXPAD, by + BOXPAD, bt[1], T_DETAIL, C.ink));
      // from the diamond's lower edges to each branch
      out.push(arrow(x + PAD + 20 + (INNER - 40) * 0.25, y + dh * 0.75, [[0, 0], [lx + bw / 2 - (x + PAD + 20 + (INNER - 40) * 0.25), by - y - dh * 0.75 - 6]], { strokeColor: C.cognac }));
      out.push(arrow(x + PAD + 20 + (INNER - 40) * 0.75, y + dh * 0.75, [[0, 0], [rx + bw / 2 - (x + PAD + 20 + (INNER - 40) * 0.75), by - y - dh * 0.75 - 6]]));
      out.push(text(lx + 2, y + dh - 8, s.y, T_DETAIL - 1, C.cognac));
      out.push(text(rx + bw - width(s.n, T_DETAIL - 1) - 2, y + dh - 8, s.n, T_DETAIL - 1, C.muted));
      // both branches join on the next step, which then needs no down-arrow of its own
      out.push(arrow(lx + bw / 2, by + bh + 4, [[0, 0], [cx - lx - bw / 2, STEPGAP - 8]], { strokeColor: C.cognac }));
      out.push(arrow(rx + bw / 2, by + bh + 4, [[0, 0], [cx - rx - bw / 2, STEPGAP - 8]]));
      y = by + bh + STEPGAP;
      afterFork = true;
    });
    frames.push({ x, bottom: y - STEPGAP + PAD });
  });

  const H = Math.max(...frames.map((f) => f.bottom)) - top + 6;
  const frameEls = frames.map((f) => rect(f.x, top, COL, H, { strokeColor: C.line, backgroundColor: C.paper, strokeWidth: 1.5, roughness: 0.8 }));
  out.unshift(...frameEls);   // frames under everything else

  // arrows between stages, at the height of the headers
  for (let i = 0; i < 3; i++) {
    const x0 = i * (COL + GAP) + COL + 10;
    out.push(arrow(x0, top + 40, [[0, 0], [GAP - 20, 0]], { strokeColor: C.ink, strokeWidth: 3 }));
  }

  // what comes back from Review: two dashed lanes under the frames
  const fb = top + H;
  const xs = (i) => i * (COL + GAP);
  const lane = (from, to, y, label, lw) => {
    out.push(arrow(from, fb + 6, [[0, 0], [0, y - fb - 6], [to - from, y - fb - 6], [to - from, 10]],
      { strokeColor: C.cognac, strokeStyle: "dashed", strokeWidth: 2.5 }));
    const t = wrap(label, T_DETAIL + 1, lw);
    out.push(text(to + 18, y - 12 - textH(t, T_DETAIL + 1), t, T_DETAIL + 1, C.cognacText));
  };
  const briefX = xs(2) + COL / 2, rankX = xs(1) + COL / 2;
  lane(xs(3) + 70, briefX, fb + 150, L.loop_brief, xs(3) + 70 - briefX - 36);
  lane(xs(3) + 150, rankX, fb + 250, L.loop_rank, xs(3) + 150 - rankX - 36);

  // left of the lanes: the heading, the model, the legend
  const hx = xs(0);
  out.push(text(hx, fb + 34, L.loops_h, 24, C.cognac));
  const ay = fb + 34 + textH(L.loops_h, 24) + 34;
  const ad = wrap(L.apertus[1], T_DETAIL, COL - 2 * BOXPAD);
  const ah = BOXPAD + textH(L.apertus[0], T_TITLE) + 6 + textH(ad, T_DETAIL) + BOXPAD;
  out.push(rect(hx, ay, COL, ah, { strokeColor: C.cognac, backgroundColor: C.cognacWeak, strokeWidth: 2.5 }));
  out.push(text(hx + BOXPAD, ay + BOXPAD, L.apertus[0], T_TITLE, C.cognac));
  out.push(text(hx + BOXPAD, ay + BOXPAD + textH(L.apertus[0], T_TITLE) + 6, ad, T_DETAIL, C.cognacText));

  const ly = Math.max(ay + ah, fb + 250) + 40;
  out.push(rect(hx, ly, 34, 24, { strokeColor: C.cognac, backgroundColor: C.cognacWeak, strokeWidth: 2.5 }));
  out.push(text(hx + 46, ly + 1, L.legend_ai, T_DETAIL + 1, C.ink2));
  const lx2 = hx + 46 + width(L.legend_ai, T_DETAIL + 1) + 44;
  out.push(rect(lx2, ly, 34, 24, { strokeColor: C.ink2, backgroundColor: C.panel }));
  out.push(text(lx2 + 46, ly + 1, L.legend_rule, T_DETAIL + 1, C.ink2));

  return out;
}
