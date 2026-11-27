// Start screen: the briefcase intro, the logo tag, the tagline and one button.
import { h, add } from "./util.js";
import { t } from "./i18n.js";
import { logoTag } from "./brand.js";

export function mount(root) {
  const video = h("video", { class: "start-case", src: "/static/assets/intro.mp4", poster: "/static/assets/intro-poster.webp",
    autoplay: true, muted: true, playsinline: true, "aria-label": "Pages drop into an open briefcase, then it snaps shut" });
  video.muted = true;
  add(root, h("div", { class: "start" },
    video,
    logoTag("start-logo"),
    h("p", { class: "start-tag", text: t("app_sub") }),
    h("a", { class: "btn-pill primary big", href: "#/", text: t("start_btn") })));
}
