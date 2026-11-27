// Start screen: the briefcase intro, the logo tag, one sentence and one button.
import { h, add } from "./util.js";
import { t, num } from "./i18n.js";
import { S, loadList, defaultPool } from "./state.js";
import { logoTag } from "./brand.js";

export function mount(root) {
  const gen = S.gen;
  const stat = h("p", { class: "start-stat" });
  const video = h("video", { class: "start-case", src: "/static/assets/intro.webm", poster: "/static/assets/case-closed.webp",
    autoplay: true, muted: true, playsinline: true, "aria-label": "Pages drop into an open briefcase, then it snaps shut" });
  video.muted = true;
  add(root, h("div", { class: "start" },
    video,
    logoTag("start-logo"),
    h("p", { class: "start-tag", text: t("app_sub") }),
    stat,
    h("a", { class: "btn-pill primary big", href: "#/", text: t("start_btn") })));

  const pool = defaultPool();
  const p = ((S.meta && S.meta.pools) || []).find((x) => x.pool === pool);
  loadList(pool).then((l) => {
    if (gen !== S.gen) return;
    const k = l.items.filter((r) => r.band === "high").length;
    setStat(p ? p.n : l.items.length, k);
  }).catch(() => {});
  function setStat(n, k) {
    // the string carries <b> markers; build nodes instead of using innerHTML
    const parts = t("start_stat", { n: num(n), k: num(k) }).split(/(<b>[^<]*<\/b>)/);
    stat.replaceChildren(...parts.filter(Boolean).map((x) => x.startsWith("<b>") ? h("b", { text: x.slice(3, -4) }) : document.createTextNode(x)));
  }
}
