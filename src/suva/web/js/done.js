// Shown after a ruling is approved in both languages: the case opens, then on to the next ruling.
import { h, add } from "./util.js";
import { t, num } from "./i18n.js";
import { S, loadList, defaultPool } from "./state.js";

export function mount(root, params) {
  const gen = S.gen;
  const ids = (S.order && S.order.ids) || [];
  const i = ids.indexOf(params.id || "");
  const next = i >= 0 && i < ids.length - 1 ? ids[i + 1] : null;
  const count = h("span", { class: "muted" });
  const bar = h("i", { style: "width:0%" });
  add(root, h("div", { class: "done" },
    h("video", { class: "done-case", src: "/static/assets/open.webm", poster: "/static/assets/case-open.webp",
      autoplay: true, muted: true, playsinline: true, "aria-label": "The briefcase opens and a page with a yellow highlight comes out" }),
    h("h1", { text: t("done_title") }),
    h("p", { class: "lead-l", text: t("done_sub") }),
    h("div", { class: "done-progress" }, h("span", { class: "bar" }, bar), count),
    next ? h("a", { class: "btn-pill primary big", href: `#/d/${encodeURIComponent(next)}`, text: t("done_next") }) : null,
    h("a", { class: "link-under", href: (S.order && S.order.route) || "#/", text: t("done_list") })));
  root.querySelector("video").muted = true;

  loadList(defaultPool()).then((l) => {
    if (gen !== S.gen) return;
    const high = l.items.filter((r) => r.band === "high");
    const a = high.filter((r) => r.summary_de === "approved" && r.summary_fr === "approved").length;
    count.textContent = t("head_done", { a: num(a), k: num(high.length) });
    bar.style.width = high.length ? `${(100 * a / high.length).toFixed(1)}%` : "0%";
  }).catch(() => {});
}
