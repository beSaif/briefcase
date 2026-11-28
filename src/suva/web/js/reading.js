// Reading screen, between Start and the list: a desk of ruling sheets in 3D sorts itself into the
// list's own bands, next to a step log. It replays the batch run with the real counts, and loads the
// list meanwhile so the inbox opens instantly.
import { h, add } from "./util.js";
import { t, num } from "./i18n.js";
import { S, loadList, defaultPool } from "./state.js";

const COLS = 20, ROWS = 14, N = COLS * ROWS;
// [ms from start, phase]: 1 sheets land, 2 scan, 3 set aside, 4 maybes lift, 5 important rise, 6 done
const TIMELINE = [[60, 1], [1700, 2], [2700, 3], [3800, 4], [4700, 5], [5800, 6]];

export function mount(root) {
  const gen = S.gen;
  const timers = [];
  let raf = 0;

  // A fixed shuffle, so the same sheets light up every time.
  let seed = 7;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
  const order = Array.from({ length: N }, (_, i) => i);
  for (let i = N - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }

  const plane = h("div", { class: "rd-plane" }, h("div", { class: "rd-beam" }));
  const sheets = [], shades = [];
  for (let i = 0; i < N; i++) {
    const c = i % COLS, r = Math.floor(i / COLS);
    const shade = h("div", { class: "rd-shade", style: `--c:${c};--r:${r}` });
    const sheet = h("div", { class: "rd-sheet aside", style: `--c:${c};--r:${r};--j:${rnd().toFixed(3)}` });
    shades.push(shade); sheets.push(sheet);
  }
  plane.append(...shades, ...sheets);

  const bar = h("div", { class: "rd-bar-fill" });
  const stepDefs = ["rd_s1", "rd_s2", "rd_s3", "rd_s4", "rd_s5"];
  const counts = stepDefs.map(() => h("span", { class: "rd-count" }));
  const steps = stepDefs.map((k, i) => h("li", { class: "rd-step is-todo" },
    h("span", { class: "rd-ic", "aria-hidden": "true" }), h("span", { class: "rd-title", text: t(k) }), counts[i]));
  counts[2].classList.add("muted"); counts[3].classList.add("muted"); counts[4].classList.add("key");
  const eyebrow = h("p", { class: "rd-eyebrow", text: t("rd_eyebrow") });
  const matter = h("p", { class: "rd-matter" });
  const showBtn = h("a", { class: "btn-pill primary big", href: "#/" });
  const doneBox = h("div", { class: "rd-done", hidden: true, "aria-live": "polite" },
    matter, showBtn, h("button", { type: "button", class: "rd-again", text: t("rd_again"), onclick: () => play() }));
  const skip = h("a", { class: "rd-skip", href: "#/", text: t("rd_skip") });

  add(root, h("div", { class: "rd" },
    h("a", { class: "rd-logo", href: "#/start", "aria-label": "Briefcase" },
      h("img", { src: "/static/assets/brand-case.webp", alt: "Briefcase", width: 185, height: 160 })),
    h("div", { class: "rd-main" },
      h("div", { class: "rd-stage", "aria-hidden": "true" }, plane),
      h("aside", { class: "rd-card" },
        eyebrow,
        h("p", { class: "rd-period", text: t("rd_period") }),
        h("div", { class: "rd-bar" }, bar),
        h("ol", { class: "rd-steps" }, steps),
        doneBox, skip))));

  // The real counts, from the same list the inbox shows (and now cached for it).
  const data = loadList(defaultPool()).then((list) => {
    const n = { all: list.items.length, high: 0, medium: 0, low: 0 };
    for (const r of list.items) if (r.score != null) n[r.band || "low"]++;
    // sheets in the same shares as the bands, at least a few of each so they show
    const key = Math.max(3, Math.round(N * n.high / n.all)), maybe = Math.max(5, Math.round(N * n.medium / n.all));
    let k = 0;
    order.forEach((idx, i) => {
      const kind = i < key ? "key" : i < key + maybe ? "maybe" : "aside";
      sheets[idx].className = "rd-sheet " + kind;
      shades[idx].className = "rd-shade " + kind;
      if (kind === "key") sheets[idx].style.setProperty("--k", k++);
    });
    return n;
  });

  const progress = [0, 10, 30, 52, 74, 92, 100];
  function setPhase(p, n) {
    if (S.gen !== gen) return;
    // phase 0 snaps the sheets back up without animating, so a replay starts clean
    plane.className = "rd-plane" + (p === 0 ? " rd-reset" : "") + Array.from({ length: p }, (_, i) => " p" + (i + 1)).join("");
    bar.style.width = progress[p] + "%";
    steps.forEach((li, i) => { li.className = "rd-step " + (p > i + 1 ? "is-done" : p === i + 1 ? "is-doing" : "is-todo"); });
    if (p >= 3) counts[2].textContent = "−" + num(n.low);
    if (p >= 4) counts[3].textContent = num(n.medium);
    if (p >= 5) counts[4].textContent = num(n.high);
    const done = p >= 6;
    eyebrow.textContent = t(done ? "rd_done" : "rd_eyebrow");
    doneBox.hidden = !done;
    skip.hidden = done;
    if (done) {
      matter.replaceChildren(h("mark", { text: num(n.high) }), " " + t("rd_matter"));
      showBtn.textContent = t("rd_show", { k: num(n.high) });
    }
  }

  function countUp(to) {
    const t0 = performance.now(), dur = 1300;
    const tick = () => {
      const p = Math.min(1, (performance.now() - t0) / dur);
      counts[0].textContent = num(Math.round(to * (1 - Math.pow(1 - p, 3))));
      if (p < 1 && S.gen === gen) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }

  function stop() { timers.forEach(clearTimeout); timers.length = 0; cancelAnimationFrame(raf); }

  async function play() {
    stop();
    for (const c of counts) c.textContent = "";
    setPhase(0, {});
    let n;
    try { n = await data; } catch (e) { console.error(e); location.hash = "#/"; return; }
    if (S.gen !== gen) return;
    timers.push(setTimeout(() => countUp(n.all), 200));
    for (const [ms, p] of TIMELINE) timers.push(setTimeout(() => setPhase(p, n), ms));
  }

  play();
  return stop;
}
