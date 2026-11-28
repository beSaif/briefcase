// Saving an edited summary: what changed, an instruction for Apertus, why; then what Apertus understood.
//
//   1. form     the lawyer's changes, an instruction (prefilled from a line they wrote under the summary)
//               and why they made the change (both optional)
//   2. working  the text is saved; Apertus applies the instruction and works out the intention (intent job)
//   3. result   the intention and the why, Apertus's revision as a diff (undo), the rule proposed (keep it or not)
import { h, icon, api, wordDiff, diffCounts } from "./util.js";
import { t } from "./i18n.js";
import { S, on, toast, errText } from "./state.js";

const REASONS = ["tone", "terms", "length", "structure", "facts"];

// A line the lawyer wrote under the summary, as a whole new last line: likely an instruction for Apertus.
export function splitInstruction(before, after) {
  const b = (before || "").trim(), a = (after || "").replace(/\s+$/, "");
  const cut = a.lastIndexOf("\n");
  if (!b || cut < 0) return null;
  const line = a.slice(cut + 1).trim(), rest = a.slice(0, cut).replace(/\s+$/, "");
  if (!line || !rest || line.length > 1000 || b.includes(line)) return null;
  const parts = wordDiff(b, a), last = parts[parts.length - 1];
  if (!last || last.op !== "add" || !last.text.includes(line)) return null;
  return { text: rest, instruction: line };
}

function diffBlock(a, b) {
  const parts = wordDiff(a, b);
  return h("div", { class: "sd-diff sum-text diff" },
    h("div", { class: "small muted", text: t("diff_stats", diffCounts(parts)) }),
    h("p", { class: "pre" }, parts.map((x) => x.op === "eq" ? x.text : h(x.op === "add" ? "ins" : "del", { text: x.text }))));
}

/**
 * Open the dialog. `commit({instruction, reason, text})` saves and returns the server's answer
 * (with edit_fid and intent_job); `onUpdated(summary)` is called when Apertus's revision is undone.
 */
export function openSaveDialog({ lang, before, after, approve, commit, onUpdated }) {
  const found = splitInstruction(before, after);
  let text = found ? found.text : after;
  const offs = [];
  const body = h("div", { class: "how-body sd-body" });
  const head = h("h2", { id: "sd-title", text: t("sd_title") });
  const dlg = h("dialog", { class: "how-dlg sd-dlg", "aria-labelledby": "sd-title" },
    h("div", { class: "how-top" }, head,
      h("button", { type: "button", class: "how-x", "aria-label": t("sd_close"), onclick: () => dlg.close() }, icon("x", "ic"))),
    body);
  dlg.addEventListener("close", () => { offs.forEach((o) => o()); dlg.remove(); });
  document.body.append(dlg);
  dlg.showModal();
  form();

  // ---------------------------------------------------------------- 1) form
  function form() {
    const changes = h("p", { class: "how-lead" });
    const showChanges = () => { changes.textContent = t("diff_stats", diffCounts(wordDiff(before, text))); };
    showChanges();

    const instr = h("textarea", { class: "sd-input", rows: 2, maxlength: 1000, lang, placeholder: t("sd_instr_ph"),
      "aria-labelledby": "sd-instr-l", value: found ? found.instruction : "", oninput: () => sync() });
    const foundNote = found ? h("p", { class: "sd-found small" }, icon("spark", "ic tiny"), h("span", { class: "grow", text: t("sd_instr_found") }),
      h("button", { type: "button", class: "link-btn small", text: t("sd_instr_keep"), onclick: () => {
        text = after; instr.value = ""; foundNote.remove(); showChanges(); sync(); } })) : null;

    const why = h("textarea", { class: "sd-input", rows: 2, maxlength: 1000, placeholder: t("sd_why_ph"), "aria-labelledby": "sd-why-l" });
    const chips = h("div", { class: "chips sd-chips" }, REASONS.map((k) => h("button", { type: "button", class: "chip", text: t("sd_r_" + k),
      onclick: () => { const w = t("sd_r_" + k); if (!why.value.includes(w)) why.value = why.value.trim() ? `${why.value.trim()}; ${w}` : w; why.focus(); } })));

    const wait = h("p", { class: "how-note small", text: t("sd_approve_wait") });
    const go = h("button", { type: "button", class: "btn-pill primary", onclick: () => submit() });
    const sync = () => {
      const ask = !!instr.value.trim();
      go.textContent = ask ? t("sd_save_ask") : approve ? t("save_approve") : t("save");
      wait.hidden = !(ask && approve);
    };
    sync();

    async function submit() {
      go.disabled = true;
      try {
        const r = await commit({ text, instruction: instr.value.trim(), reason: why.value.trim() });
        if (!r) { dlg.close(); return; }
        if (!r.intent_job) { dlg.close(); return; }
        working(r, !!instr.value.trim());
      } catch (e) { toast(errText(e), "err"); go.disabled = false; }
    }

    body.replaceChildren(
      changes,
      h("section", { class: "sd-group" },
        h("div", { class: "lbl", id: "sd-instr-l" }, t("sd_instr_label"), h("span", { class: "sd-opt", text: " · " + t("sd_optional") })),
        foundNote, instr),
      h("section", { class: "sd-group" },
        h("div", { class: "lbl", id: "sd-why-l" }, t("sd_why_label"), h("span", { class: "sd-opt", text: " · " + t("sd_optional") })),
        why, chips),
      wait,
      h("div", { class: "sd-foot" },
        h("button", { type: "button", class: "btn-pill ghost", text: t("sd_back"), onclick: () => dlg.close() }), go));
    setTimeout(() => (found ? instr : why).focus(), 0);
  }

  // ---------------------------------------------------------------- 2) working
  function working(r, asked) {
    head.textContent = t("sd_understood");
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
