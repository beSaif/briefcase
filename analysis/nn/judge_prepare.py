"""Assemble the grounded-judge inputs for every gated train ruling (one JSON object per case).

Per ruling: its own statement of the dispute, and for its 2 best-matching picked rulings (train_match.py):
the matching paragraph of the new ruling, the matching paragraph of the picked ruling, shared articles,
and Suva's own summary of the picked ruling in the prompt language (when Suva wrote one).
Output: analysis/output/nn_train/judge_inputs.json  {case_number: {"titel", "streitfrage", "referenzen"}}
Run: uv run --no-project --with pandas python analysis/nn/judge_prepare.py
"""
import json
import os

import nn_common as N

DIR = os.path.join(N.OUT, "nn_train")
TOP = 2
PARA_CHARS, SUMMARY_CHARS = 1500, 1500

HEAD = {
    "de": ("Referenz {n}: Urteil {case}, das die Suva in ihre Sammlung aufgenommen hat",
           "Zusammenfassung der Suva", "keine Zusammenfassung vorhanden",
           "Passende Erwägung im Referenzurteil ({label})", "Passende Erwägung im neuen Urteil ({label})",
           "Gemeinsam zitierte Artikel"),
    "fr": ("Référence {n} : arrêt {case}, retenu par la Suva dans son recueil",
           "Résumé de la Suva", "pas de résumé disponible",
           "Considérant correspondant de l'arrêt de référence ({label})", "Considérant correspondant du nouvel arrêt ({label})",
           "Articles cités en commun"),
}


def main():
    ev = json.load(open(os.path.join(DIR, "evidence.json"), encoding="utf-8"))
    summaries = {(s["case_number"], s["lang"]): s["text"] for s in N.summary_anchors()}
    tr = N.train_cases().set_index("case_number")
    out = {}
    for cn, refs in ev.items():
        r = tr.loc[cn]
        d = N.load_decision("train", r.json_file)
        lang = "fr" if d.get("language") == "fr" else "de"
        h = HEAD[lang]
        blocks = []
        for n, ref in enumerate(refs[:TOP], start=1):
            summ = summaries.get((ref["anchor"], lang)) or summaries.get((ref["anchor"], "fr" if lang == "de" else "de"))
            blocks.append("\n".join([
                f"### {h[0].format(n=n, case=ref['anchor'])}",
                f"{h[1]}: {summ[:SUMMARY_CHARS] if summ else h[2]}",
                f"{h[3].format(label=ref['anchor_passage']['label'])}:\n{ref['anchor_passage']['text'][:PARA_CHARS]}",
                f"{h[4].format(label=ref['query_passage']['label'])}:\n{ref['query_passage']['text'][:PARA_CHARS]}",
                f"{h[5]}: {', '.join(ref['shared_articles']) or '–'}",
            ]))
        issue, _ = N.issue_text(d)
        out[cn] = {"lang": lang, "titel": f"{d['index'].get('subject_area') or ''} · {d['index'].get('title') or ''}",
                   "streitfrage": issue, "referenzen": "\n\n".join(blocks),
                   "references": [ref["anchor"] for ref in refs[:TOP]]}
    path = os.path.join(DIR, "judge_inputs.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    with_summary = sum(1 for v in out.values() if HEAD[v["lang"]][2] not in v["referenzen"])
    print(f"{len(out)} rulings; {with_summary} have a Suva summary for every reference → {path}")


if __name__ == "__main__":
    main()
