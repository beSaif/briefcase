// Start screen: the briefcase drops in, its tag falls off and lands as the title, then the tagline and one button.
import { h, add } from "./util.js";
import { t } from "./i18n.js";

export function mount(root) {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const label = "A brown briefcase drops in; its luggage tag falls off and lands in front of it, reading briefcase";
  const tag = h("p", { class: "start-tag start-wait", text: t("app_sub") });
  const btn = h("a", { class: "btn-pill primary big start-wait", href: "#/reading", text: t("start_btn") });
  // Team credit; the "Ctrl-Free" wordmark is the team's logo.
  const team = h("p", { class: "start-team start-wait" },
    h("span", { text: t("start_team") }),
    h("b", { text: "Ctrl-Free" }));
  let timer;
  const reveal = () => {
    clearTimeout(timer);
    tag.classList.replace("start-wait", "start-in");
    btn.classList.replace("start-wait", "start-in");
    team.classList.replace("start-wait", "start-in");
  };

  let caseEl;
  if (still) {
    caseEl = h("img", { class: "start-case", src: "/static/assets/drop-end.webp", alt: label });
  } else {
    caseEl = h("video", { class: "start-case", src: "/static/assets/drop.mp4", autoplay: true, muted: true, playsinline: true,
      "aria-label": label, title: t("rd_again"), onended: reveal });
    caseEl.muted = true;
    // Clicking the case plays the drop again (handy in rehearsal).
    caseEl.addEventListener("click", () => { caseEl.currentTime = 0; caseEl.play(); });
  }

  add(root, h("div", { class: "start" },
    h("h1", { class: "sr-only", text: "Briefcase" }),
    caseEl, tag, btn, team));

  if (still) reveal();
  // If the video can't autoplay, the tagline and the button still come in.
  else timer = setTimeout(reveal, 3600);
}
