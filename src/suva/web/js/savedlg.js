// Re-prompting Apertus from the editor, and what it understood.
//
// A sentence the lawyer adds at the very end of the summary (on a new line, or after the last sentence) is an
// instruction for Apertus: the editor says so while they type (instructionHint), the save sends it apart from
// the text, and the dialog opens on its own:
//   1. working  the text is saved; Apertus applies the instruction and works out the intention (intent job)
//   2. result   the intention and the why, Apertus's revision (changes on request, undo), the rule proposed
import { h, icon, api, wordDiff, diffCounts } from "./util.js";
import { t } from "./i18n.js";
import { S, on, toast, errText } from "./state.js";

const SENT_END = /[.!?…»"“]\s+/g;

// The sentence(s) added at the very end of the text: {text, instruction} or null. On its own last line, or
// appended after the last sentence of the last paragraph. Not when the last sentence was rewritten.
export function splitInstruction(before, after) {
  const b = (before || "").trim(), a = (after || "").replace(/\s+$/, "");
  if (!b || !a || a === b) return null;
  const parts = wordDiff(b, a), last = parts[parts.length - 1];
  if (!last || last.op !== "add") return null;
  const added = last.text.trimEnd();
  const lineStart = a.lastIndexOf("\n") + 1;
  const starts = [lineStart];
  SENT_END.lastIndex = lineStart;
  for (let m; (m = SENT_END.exec(a));) starts.push(m.index + m[0].length);
  for (const at of starts) {   // the longest tail that is new as a whole
    const cand = a.slice(at).trim(), rest = a.slice(0, at).replace(/\s+$/, "");
    if (!cand || !rest || !added.endsWith(cand)) continue;
    if (cand.length > 1000 || (cand.match(/\S+/g) || []).length < 2 || b.includes(cand)) return null;
    // the whole addition replaces removed words: the last sentence was rewritten, not an instruction added
    if (added.trim() === cand && parts.length > 1 && parts[parts.length - 2].op === "del") return null;
    return { text: rest, instruction: cand };
  }
  return null;
}

// The line under the editor: what Apertus will get on save, or how to ask it. keep(): the tail the lawyer
// said belongs to the summary. Returns {el, update(before, after)}.
export function instructionHint(keep) {
  const el = h("p", { class: "ed-instr small", "aria-live": "polite" });
  function update(before, after) {
    const cut = splitInstruction(before, after);
    if (!cut) {
      el.className = "ed-instr small muted";
      el.replaceChildren(icon("spark", "ic tiny"), h("span", { text: t("ed_instr_tip") }));
    } else if (keep.value === cut.instruction) {
      el.className = "ed-instr small muted";
      el.replaceChildren(h("span", { class: "grow" }, "«", cut.instruction, "» ", t("ed_instr_kept")),
        h("button", { type: "button", class: "link-btn small", text: t("ed_instr_send"), onclick: () => { keep.value = ""; update(before, after); } }));
    } else {
      el.className = "ed-instr small on";
      el.replaceChildren(icon("spark", "ic tiny"), h("span", { class: "grow" }, t("ed_instr_will"), " ", h("b", { text: `«${cut.instruction}»` })),
        h("button", { type: "button", class: "link-btn small", text: t("ed_instr_keep"), onclick: () => { keep.value = cut.instruction; update(before, after); } }));
    }
  }
  return { el, update };
}

function diffBlock(a, b) {
  const parts = wordDiff(a, b);
  return h("div", { class: "sd-diff sum-text diff" },
    h("div", { class: "small muted", text: t("diff_stats", diffCounts(parts)) }),
    h("p", { class: "pre" }, parts.map((x) => x.op === "eq" ? x.text : h(x.op === "add" ? "ins" : "del", { text: x.text }))));
}

/**
 * Open after a save whose answer `r` started an intent job (r.intent_job, r.edit_fid). asked: an instruction
 * went with it. `onUpdated(summary)` is called when Apertus's revision is undone.
 */
export function openIntentDialog({ r, asked, onUpdated }) {
  const offs = [];
  const body = h("div", { class: "how-body sd-body" });
  const dlg = h("dialog", { class: "how-dlg sd-dlg", "aria-labelledby": "sd-title" },
    h("div", { class: "how-top" }, h("h2", { id: "sd-title", text: t("sd_understood") }),
      h("button", { type: "button", class: "how-x", "aria-label": t("sd_close"), onclick: () => dlg.close() }, icon("x", "ic"))),
    body);
  dlg.addEventListener("close", () => { offs.forEach((o) => o()); dlg.remove(); });
  document.body.append(dlg);
  dlg.showModal();
  working(r, asked);

  // ---------------------------------------------------------------- 2) working
  function working(r, asked) {
    body.replaceChildren(
      h("div", { class: "sd-working", role: "status" }, h("i", { class: "spin" }), h("b", { text: t(asked ? "sd_working_rev" : "sd_working") })),
      h("p", { class: "how-lead small", text: t("sd_working_note") }),
      h("div", { class: "sd-foot" }, h("button", { type: "button", class: "btn-pill", text: t("sd_close"), onclick: () => dlg.close() })));
    const jid = r.intent_job.id;
    const check = (j) => { if (j.id === jid && dlg.isConnected) load(r.edit_fid); };
    offs.push(on("job-finished", check));
    const now = S.jobs.find((j) => j.id === jid);   // it may be over before we listen
    if (now && (now.status === "done" || now.status === "error")) load(r.edit_fid);
  }

  async function load(fid) {
    try { result(await api(`/api/edits/${fid}/intent`)); }
    catch (e) { body.replaceChildren(h("p", { class: "err", text: errText(e) })); }
  }

  // ---------------------------------------------------------------- 3) result
  function result(it) {
    const out = [];
    if (it.intention) {
      out.push(h("section", { class: "sd-understood" },
        h("div", { class: "lbl", text: t("sd_intention") }),
        h("p", { class: "sd-intent", lang: it.lang, text: it.intention }),
        h("div", { class: "lbl", text: t("sd_why") }),
        h("p", { class: it.why ? "" : "muted", lang: it.why ? it.lang : null, text: it.why || t("sd_why_none") }),
        it.how === "rules" ? h("p", { class: "small muted", text: t("sd_from_words") }) : null));
    }
    if (it.revised && it.base) {
      const sec = h("section", { class: "sd-group" }, h("div", { class: "lbl", text: t(it.undone ? "sd_undone" : "sd_updated") }));
      if (!it.undone) {   // a rewrite as a word diff is hard to read: the new text first, the changes on request
        const view = h("div", {});
        let diff = false;
        const btns = ["rv_show_final", "rv_show_changes"].map((k, i) => h("button", { type: "button", class: "seg-btn", text: t(k),
          onclick: () => { diff = i === 1; show(); } }));
        const show = () => {
          btns.forEach((b, i) => { b.classList.toggle("on", diff === (i === 1)); b.setAttribute("aria-pressed", String(diff === (i === 1))); });
          view.replaceChildren(diff ? diffBlock(it.base.text, it.revised.text)
            : h("div", { class: "sd-diff sum-text" }, h("p", { class: "pre", lang: it.lang, text: it.revised.text })));
        };
        show();
        sec.append(h("div", { class: "seg mini sd-seg", role: "group" }, btns), view);
      }
      if (it.can_undo) sec.append(h("button", { type: "button", class: "btn-pill small soft", onclick: async (e) => {
        e.currentTarget.disabled = true;
        try { const u = await api(`/api/edits/${it.fid}/intent/undo`, { method: "POST" }); onUpdated && onUpdated(u.summary); result(u); toast(t("sd_undone"), "ok"); }
        catch (err) { toast(errText(err), "err"); e.currentTarget.disabled = false; }
      } }, icon("back", "ic tiny"), t("sd_undo")));
      out.push(sec);
    } else if (it.instruction && it.revise_error) {
      out.push(h("p", { class: "how-note small", text: t("sd_rev_err_" + it.revise_error) }));
    }
    out.push(it.lesson ? rule(it.lesson, it.lang) : it.intention ? h("p", { class: "small muted", text: t("sd_rule_only") }) : null);
    if (!it.intention && !it.revised) out.push(h("p", { class: "muted", text: t("sd_nothing") }));
    out.push(h("div", { class: "sd-foot" }, h("button", { type: "button", class: "btn-pill primary", text: t("sd_done"), onclick: () => dlg.close() })));
    body.replaceChildren(...out.filter(Boolean));
  }

  function rule(l, lang) {
    const sec = h("section", { class: "sd-rule" });
    const draw = () => {
      const txt = (lang === "fr" ? l.rule_fr : l.rule_de) || l.rule_de || l.rule_fr;
      const send = async (status) => {
        try { Object.assign(l, await api(`/api/lessons/${l.lid}`, { method: "PATCH", body: { status } }));
          if (status === "active") toast(t("ls_kept_toast"), "ok"); draw(); }
        catch (e) { toast(errText(e), "err"); }
      };
      sec.replaceChildren(
        h("div", { class: "lbl" }, t("sd_rule"), l.seen > 1 ? h("span", { class: "sd-opt", text: " · " + t("ls_seen", { n: l.seen }) }) : null),
        h("p", { class: "sd-rule-text", lang, text: txt }),
        l.status === "candidate"
          ? h("div", { class: "row gap wrap" },
            h("button", { type: "button", class: "btn-pill small", text: t("ls_only_this"), onclick: () => send("dismissed") }),
            h("button", { type: "button", class: "btn-pill small primary", text: t("ls_keep"), onclick: () => send("active") }))
          : h("p", { class: `ls-state ls-state-${l.status}` }, icon(l.status === "active" ? "check" : "x", "ic tiny"), t("ls_state_" + l.status)));
    };
    draw();
    return sec;
  }
}
