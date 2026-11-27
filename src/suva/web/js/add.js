// Add a judgement that is not in the list: from the local data by case number, or by pasting its text.
import { h, add, clear, icon, api, fmtDate } from "./util.js";
import { t, poolLabel } from "./i18n.js";
import { S, toast, errText, invalidateLists, refreshJobs } from "./state.js";
import { scoreBadge, sumPills, opt } from "./inbox.js";

export function mount(root, params) {
  // ---- 1) local lookup
  const caseIn = h("input", { type: "text", class: "case-in", value: params.case || "", placeholder: t("add_local_ph"), "aria-label": t("add_local") });
  const found = h("div", { class: "found" });
  const lookup = async () => {
    const q = caseIn.value.trim();
    if (!q) return;
    clear(found).append(h("div", { class: "muted small", text: t("loading") }));
    try {
      const r = await api(`/api/lookup?case=${encodeURIComponent(q)}`);
      clear(found);
      if (!r.items.length) {
        const n = r.case_number || q;
        found.append(h("p", { class: "muted", text: t("lookup_none") }),
          h("a", { class: "btn small", target: "_blank", rel: "noopener noreferrer",
            href: "https://search.bger.ch/ext/eurospider/live/de/php/aza/http/index.php?lang=de&type=simple_query&top_subcollection_aza=all&query_words=" + encodeURIComponent(n) },
            icon("ext"), t("search_bger", { n })));
        return;
      }
      for (const it of r.items) found.append(h("div", { class: "found-row" },
        scoreBadge(it.score, it.band), h("b", { class: "case", text: it.case_number }),
        h("div", { class: "grow" }, h("div", { text: it.title || "" }),
          h("div", { class: "muted small", text: [fmtDate(it.decision_date), it.chamber, (it.language || "").toUpperCase(),
            t("in_pools", { p: it.pools.map(poolLabel).join(", ") })].join(" · ") })),
        sumPills(it),
        h("a", { class: "btn", href: `#/d/${encodeURIComponent(it.id)}` }, t("open")),
        h("button", { type: "button", class: "btn primary", onclick: () => addLocal(it) }, icon("spark"), t("add_and_sum"))));
    } catch (e) { clear(found).append(h("p", { class: "err", text: errText(e) })); }
  };
  caseIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); lookup(); } });

  async function addLocal(it) {
    try {
      const r = await api("/api/decisions/manual", { method: "POST", body: { decision_id: it.id, score: it.score == null, summarize: !it.summary_de || !it.summary_fr } });
      done(r);
    } catch (e) { toast(errText(e), "err"); }
  }

  // ---- 2) paste text
  const paste = h("textarea", { class: "paste", rows: 14, placeholder: t("paste_ph"), "aria-label": t("add_paste") });
  const pCase = h("input", { type: "text", placeholder: "8C_123/2026" });
  const pDate = h("input", { type: "date" });
  const pLang = h("select", {}, opt("", t("auto")), opt("de", "Deutsch"), opt("fr", "Français"), opt("it", "Italiano"));
  const doScore = h("input", { type: "checkbox", checked: true });
  const doSum = h("input", { type: "checkbox", checked: true });
  const addBtn = h("button", { type: "button", class: "btn primary", onclick: async () => {
    if (paste.value.trim().length < 200) { toast(t("paste_too_short"), "err"); return; }
    addBtn.disabled = true;
    try {
      const r = await api("/api/decisions/manual", { method: "POST", body: {
        text: paste.value, case_number: pCase.value || null, decision_date: pDate.value || null, language: pLang.value || null,
        score: doScore.checked, summarize: doSum.checked } });
      done(r);
    } catch (e) { toast(errText(e), "err"); }
    addBtn.disabled = false;
  } }, icon("plus"), t("add_btn"));

  function done(r) {
    invalidateLists(); refreshJobs();
    toast(`${t("added")}: ${r.decision.case_number}`, "ok");
    location.hash = `#/d/${encodeURIComponent(r.id)}`;
  }

  const modOff = !!(S.meta && S.meta.modules && !S.meta.modules.summarize);
  add(root,
    h("h2", { class: "view-h", text: t("add_title") }),
    h("p", { class: "muted lead", text: t("add_intro") }),
    modOff ? h("p", { class: "notice small", text: t("module_off_summarize") }) : null,
    h("div", { class: "add-grid" },
      h("section", { class: "card pad-l" },
        h("h3", { text: t("add_local") }),
        h("div", { class: "row gap" }, caseIn, h("button", { type: "button", class: "btn", onclick: lookup }, icon("search"), t("lookup"))),
        found),
      h("section", { class: "card pad-l" },
        h("h3", { text: t("add_paste") }),
        h("p", { class: "small muted", text: t("add_paste_hint") }),
        paste,
        h("div", { class: "row gap wrap form-row" },
          h("label", { class: "field" }, h("span", { class: "small muted", text: t("case_opt") }), pCase),
          h("label", { class: "field" }, h("span", { class: "small muted", text: t("date_opt") }), pDate),
          h("label", { class: "field" }, h("span", { class: "small muted", text: t("lang_opt") }), pLang)),
        h("div", { class: "row gap wrap form-row" },
          h("label", { class: "check" }, doScore, t("do_score")),
          h("label", { class: "check" }, doSum, t("do_sum")),
          h("div", { class: "grow" }), addBtn))));
  if (params.case) lookup();
}
