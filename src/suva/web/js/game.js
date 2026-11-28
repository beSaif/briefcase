// Lawyer or Apertus?: two briefs of the same ruling, one by Suva's legal service, one by Apertus
// (written without seeing Suva's). Pick Suva's; the highlighter shows whose was whose. Ten rulings a game.
import { h, add, clear, icon, api } from "./util.js";
import { t, sumLang } from "./i18n.js";
import { S, errText } from "./state.js";

const PER_GAME = 10;
const SIDES = ["A", "B"];
// The first game after loading opens with the rulings where Apertus's brief passed for Suva's in
// play-testing (no French leaks, dates or invented facts); "Play again" is fully random.
const LEAD = ["8C_450/2025", "8C_223/2025", "8C_72/2025", "8C_626/2024"];

function shuffle(xs) {
  const a = xs.slice();
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}

const words = (s) => (s.match(/\S+/g) || []).length;
const paras = (s) => s.split(/\n\s*\n/).map((p) => h("p", { text: p }));

export function mount(root) {
  const gen = S.gen;
  let pool = [];
  let game = [];      // [{ r, order: ["suva","apertus"] shuffled, pick: null | "suva" | "apertus" }]
  let i = 0;
  let lang = sumLang();

  const seg = h("div", { class: "seg", role: "group", "aria-label": t("game_brief_lang") });
  const body = h("div", { class: "gm-body" }, h("div", { class: "muted pad", text: t("loading") }));
  add(root, h("div", { class: "game" },
    h("div", { class: "gm-head" }, h("h2", { class: "view-h", text: t("game_title") }), seg),
    h("p", { class: "lead gm-lead", text: t("game_lead") }),
    body));

  let first = true;
  function newGame() {
    const lead = first ? LEAD.map((cn) => pool.find((r) => r.case_number === cn)).filter(Boolean) : [];
    first = false;
    const rest = shuffle(pool.filter((r) => !lead.includes(r)));
    game = lead.concat(rest).slice(0, PER_GAME).map((r) => ({ r, order: shuffle(["suva", "apertus"]), pick: null }));
    i = 0;
    draw();
  }

  const cur = () => game[i];
  const langOf = (g) => (g.r.briefs[lang] ? lang : Object.keys(g.r.briefs)[0]);
  const right = () => game.filter((g) => g.pick === "suva").length;
  const over = () => i >= game.length;

  function drawSeg() {
    clear(seg);
    for (const l of ["de", "fr"]) {
      seg.append(h("button", { type: "button", class: `seg-btn ${lang === l ? "on" : ""}`, "aria-pressed": String(lang === l),
        text: l.toUpperCase(), onclick: () => { if (lang !== l) { lang = l; draw(); } } }));
    }
  }

  function marks() {
    return h("ol", { class: "gm-marks", "aria-label": t("game_round", { i: Math.min(i + 1, game.length), n: game.length }) },
      game.map((g, k) => {
        const st = g.pick ? (g.pick === "suva" ? "right" : "wrong") : k === i ? "now" : "todo";
        return h("li", { class: `gm-mk gm-${st}`, title: g.r.case_number + (g.pick ? " " + t(st === "right" ? "game_mk_right" : "game_mk_wrong") : "") });
      }));
  }

  // one brief; once guessed, its head says who wrote it (Suva's name in highlighter)
  function sheet(g, who, side) {
    const l = langOf(g);
    const text = g.r.briefs[l][who];
    const head = h("div", { class: "gm-sheet-h" });
    if (!g.pick) head.append(h("span", { class: "gm-side", text: t("game_text", { x: side }) }));
    else {
      head.append(who === "suva"
        ? h("mark", { class: "gm-mark", text: t("game_by_suva", { name: g.r.author }) })
        : h("span", { class: "gm-ai", text: t("game_by_ai") }),
        h("span", { class: "muted small", text: t("game_words", { n: words(text) }) }));
    }
    return h("article", { class: `gm-sheet ${g.pick === who ? "picked" : ""}`, lang: l,
      "aria-label": t("game_text", { x: side }) }, head, h("div", { class: "gm-text" }, paras(text)));
  }

  // the floating bar: the choice, then the verdict and the way on
  function bar(g) {
    if (!g.pick) {
      return h("div", { class: "gm-bar" },
        h("b", { class: "gm-ask", text: t("game_ask") }),
        h("div", { class: "gm-btns" }, SIDES.map((x, k) =>
          h("button", { type: "button", class: "btn-pill gm-pick", "aria-keyshortcuts": x.toLowerCase(),
            onclick: () => choose(g.order[k]) }, t("game_text", { x })))));
    }
    const ok = g.pick === "suva";
    return h("div", { class: "gm-bar" },
      h("p", { class: `gm-verdict ${ok ? "ok" : "no"}`, role: "status" }, h("span", { class: "gm-verdict-ic" }, icon(ok ? "check" : "x")),
        t(ok ? "game_right" : "game_wrong")),
      h("div", { class: "gm-btns" },
        g.r.id ? h("a", { class: "link-under", href: `#/d/${encodeURIComponent(g.r.id)}`, text: t("game_open") }) : null,
        h("button", { type: "button", class: "btn-pill primary gm-go", onclick: next }, t(i === game.length - 1 ? "game_finish" : "game_next"))));
  }

  function drawRound() {
    const g = cur();
    return [
      h("div", { class: "gm-status" }, marks(),
        h("span", { class: "gm-count" }, t("game_round", { i: i + 1, n: game.length }), h("span", { class: "muted", text: t("game_score", { n: right() }) }))),
      h("div", { class: "gm-case" }, h("span", { class: "case", text: g.r.case_number }),
        g.r.title ? h("span", { class: "gm-subject", text: g.r.title }) : null),
      h("div", { class: `gm-pair ${g.pick ? "shown" : ""}` }, g.order.map((who, k) => sheet(g, who, SIDES[k]))),
      bar(g),
      h("p", { class: "small muted gm-keys", text: t("game_keys") }),
    ];
  }

  function drawEnd() {
    const k = right(), n = game.length, fooled = n - k;
    return h("section", { class: "gm-end" },
      h("h1", { class: "gm-final", text: t("game_end_score", { k, n }) }),
      h("p", { class: "lead-l", text: fooled === 0 ? t("game_end_none") : fooled === 1 ? t("game_end_one") : t("game_end_fooled", { n: fooled }) }),
      h("ol", { class: "gm-recap" }, game.map((g) => {
        const ok = g.pick === "suva";
        return h("li", { class: ok ? "ok" : "no" },
          h("span", { class: "gm-recap-ic" }, icon(ok ? "check" : "x")),
          g.r.id ? h("a", { class: "case", href: `#/d/${encodeURIComponent(g.r.id)}`, text: g.r.case_number }) : h("span", { class: "case", text: g.r.case_number }),
          h("span", { class: "gm-subject", text: g.r.title || "" }),
          h("span", { class: "muted", text: t(ok ? "game_mk_right" : "game_mk_wrong") }));
      })),
      h("div", { class: "gm-next" }, h("button", { type: "button", class: "btn-pill primary big gm-go", onclick: newGame }, t("game_again"))),
      h("p", { class: "small muted gm-note", text: t("game_note") }));
  }

  function draw(focus) {
    drawSeg();
    clear(body);
    if (!game.length) { body.append(h("div", { class: "empty", text: t("game_empty") })); return; }
    add(body, over() ? drawEnd() : drawRound());
    if (focus) { const b = body.querySelector(".gm-go"); if (b) b.focus({ preventScroll: true }); }
  }

  function choose(who) {
    const g = cur();
    if (!g || g.pick) return;
    g.pick = who;
    const y = window.scrollY;
    draw(true);
    window.scrollTo(0, y);   // the redraw must not move the page
    // the names sit at the top of the sheets: bring them into view so the highlighter is seen
    const top = body.querySelector(".gm-case");
    const hdr = document.getElementById("top");
    const under = hdr ? hdr.getBoundingClientRect().bottom : 0;
    if (top && top.getBoundingClientRect().top < under) {
      top.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }
  }

  function next() {
    if (over()) return;
    i++;
    draw();
    window.scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }

  function onKey(e) {
    if (e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
    const g = cur();
    const k = e.key.toLowerCase();
    if (g && !g.pick && (k === "a" || k === "b" || k === "1" || k === "2")) {
      e.preventDefault(); choose(g.order[k === "a" || k === "1" ? 0 : 1]);
    } else if (g && g.pick && k === "enter" && (!e.target.closest("a, button") || e.target.closest(".gm-go"))) {
      e.preventDefault(); next();
    }
  }
  document.addEventListener("keydown", onKey);

  api("/api/game").then((r) => {
    if (gen !== S.gen) return;
    pool = r.rounds || [];
    newGame();
  }).catch((e) => { if (gen === S.gen) add(clear(body), h("div", { class: "err pad", text: errText(e) })); });

  return () => document.removeEventListener("keydown", onKey);
}
