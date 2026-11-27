"""Deterministic features for every train decision (all chambers, so the chamber gate can be tested too).

Output: analysis/output/features.csv
Run: uv run --no-project --with pandas python analysis/features.py
"""
import json
import os
import re

import pandas as pd

from common import OUT, PRIOR, WINDOW, iter_decisions, load_labels

SUVA = re.compile(r"\bSuva\b|\bSUVA\b|\bCNA\b|\bINSAI\b|Unfallversicherungsanstalt|Caisse nationale suisse d'assurance", re.I)
# Other UVG insurers (private insurers that also run mandatory accident insurance) + their FR/IT forms
OTHER_UVG = re.compile(r"AXA|Allianz|Zurich|Zürich Versicherung|Helsana|Generali|Bâloise|Baloise|Basler|Mobiliar|Mobilière|Visana|\bCSS\b|"
                       r"Vaudoise|SWICA|Sanitas|Groupe Mutuel|Helvetia|Sympany|Concordia|ÖKK|Atupri|EGK|Assura|Elvia|Winterthur|"
                       r"Unfallversicherer|assureur-accidents|assureur LAA")
UV_LAW = re.compile(r"\b(UVG|UVV|LAA|OLAA|LAINF|OAINF)\b")
MV_LAW = re.compile(r"\b(MVG|LAM)\b|Militärversicherung|assurance militaire")
IV_LAW = re.compile(r"\b(IVG|IVV|LAI|RAI)\b")
ATSG = re.compile(r"\b(ATSG|LPGA)\b")
BGE_CITE = re.compile(r"\b(BGE|ATF|DTF)\s+\d{3}\s+[IV]+\s+\d+")
NOVELTY = re.compile(
    r"Praxisänderung|Praxis (?:zu )?(?:ändern|präzisieren)|präzisier|bisher (?:noch )?nicht entschieden|noch nicht beurteilt|"
    r"offen ?gelassen|grundsätzliche Bedeutung|Rechtsfrage von grundsätzlicher|"
    r"changement de jurisprudence|précis(?:er|é) (?:la|sa) jurisprudence|pas encore tranché|laissé indécis|question juridique de principe|"
    r"questione di diritto di importanza fondamentale",
    re.I)
PUBLICATION = re.compile(r"zur Publikation|destiné à la publication|destinato alla pubblicazione")
# Core accident-insurance topics (from slide 12 "UV-Kernthemen" + example summaries)
TOPICS = {
    "kausalitaet": r"Kausal|causalit|nesso causale|statu quo",
    "unfallbegriff": r"Unfallbegriff|ungewöhnliche[rn]? äussere[rn]? Faktor|notion d'accident|facteur extérieur extraordinaire|unfallähnlich|lésion assimilée|Listenverletzung",
    "rente_invaliditaet": r"Invalidenrente|Invaliditätsgrad|rente d'invalidité|taux d'invalidité|rendita d'invalidità",
    "einkommensvergleich": r"Invalideneinkommen|Valideneinkommen|Tabellenl[oö]hn|LSE|revenu d'invalide|revenu sans invalidité|Parallelisierung|leidensbedingte",
    "integritaet": r"Integritätsentschädigung|indemnité pour atteinte à l'intégrité",
    "gutachten": r"Gutachten|Beweiswert|expertise|valeur probante|Art\.? 44 ATSG|art\.? 44 LPGA",
    "heilbehandlung_taggeld": r"Heilbehandlung|Taggeld|traitement médical|indemnité journalière|Fallabschluss|clôture du cas",
    "kuerzung_regress": r"Kürzung|Wagnis|Grobfahrlässig|réduction des prestations|entreprise téméraire|négligence grave|Regress|recours contre le tiers",
    "berufskrankheit": r"Berufskrankheit|maladie professionnelle",
    "praemien_unterstellung": r"Prämie|Unterstellung|Versicherungspflicht|prime|assujettissement",
    "hilflosen": r"Hilflosenentschädigung|allocation pour impotent",
    # markers that the court only reviewed facts / medical evidence (routine cases), not a legal question
    "fact_review": r"Beweiswürdigung|willkürlich|offensichtlich unrichtig|Art\.? 105 Abs\.? 2 BGG|Art\.? 97 Abs\.? 1 BGG|"
                   r"appréciation (?:anticipée )?des preuves|arbitraire|manifestement inexact|art\.? 105 al\.? 2 LTF|art\.? 97 al\.? 1 LTF",
    # markers of statutory interpretation (legal question with reach beyond the case)
    "interpretation": r"Auslegung|Wortlaut|Materialien|Botschaft|teleologisch|systematisch|Gesetzeslücke|"
                      r"interprétation|lettre de la loi|travaux préparatoires|message du Conseil fédéral|téléologique|lacune",
}
TOPIC_RE = {k: re.compile(v, re.I) for k, v in TOPICS.items()}

INADM = re.compile(r"nicht eingetreten|n'entre pas en matière|irrecevable|inammissibile|non entra nel merito", re.I)
WRITTEN_OFF = re.compile(r"abgeschrieben|rayée du rôle|stralciat", re.I)
UPHELD = re.compile(r"gutgeheissen|admis|accolto", re.I)
DISMISSED = re.compile(r"abgewiesen|rejeté|respinto", re.I)
JUDGES = re.compile(r"Bundesrichter(?:in)?|Bundesrichterinnen|Juges? fédéra(?:l|ux|les?)|giudic[ei] federal[ei]", re.I)


def outcome(disp):
    head = disp[:600]
    if INADM.search(head) and not (UPHELD.search(head) or DISMISSED.search(head)):
        return "inadmissible"
    if WRITTEN_OFF.search(head) and not (UPHELD.search(head) or DISMISSED.search(head)):
        return "written_off"
    if re.search(r"teilweise gutgeheissen|partiellement admis|parzialmente accolto", head, re.I):
        return "partly_upheld"
    if UPHELD.search(head):
        return "upheld"
    if DISMISSED.search(head):
        return "dismissed"
    return "other"


def judge_count(header):
    # Composition block sits between "Besetzung/Composition" and "Gerichtsschreiber/Greffier"
    m = re.search(r"(Besetzung|Composition|Composizione)(.*?)(Gerichtsschreiber|Greffi|Cancellier|Verfahrensbeteiligte|Participants|Parti)",
                  header, re.S | re.I)
    if not m:
        return None
    block = re.sub(r"(nebenamtliche[rn]? )?Bundesrichter(in|innen)?|Abteilungspräsident(in)?|Präsident(in)?|Juges? fédéra(l|ux|les?)|"
                   r"juges? suppléant(e)?s?|Présidente?|Mmes?|MM\.|M\.|\bles\b|\bla\b|\ble\b|giudic[ei] federal[ei]|Presidente|"
                   r"Giudic[ei]|Juge", "", m.group(2))
    names = [n.strip(" .\n") for n in re.split(r",|\bund\b|\bet\b|\be\b", block)]
    return sum(1 for n in names if re.match(r"[A-ZÄÖÜÉ][\wäöüéèà'\- ]+$", n))


def parties(header):
    m = re.search(r"(Verfahrensbeteiligte|Participants à la procédure|Parti nel procedimento)(.*?)(Gegenstand|Objet|Oggetto)", header, re.S)
    return m.group(2) if m else header


def subtopic(title):
    m = re.search(r"\(([^)]+)\)", title or "")
    return m.group(1).strip() if m else ""


def main():
    labels = load_labels()
    pos = set(labels.case_number)
    xlsx = set(labels[labels.in_xlsx].case_number)
    llm = {}
    lp = os.path.join(PRIOR, "llm_labels.jsonl")
    if os.path.exists(lp):
        for line in open(lp, encoding="utf-8"):
            r = json.loads(line)
            if r.get("ok") and isinstance(r.get("label"), dict):
                llm[r["case_number"]] = r["label"]
    clusters = {}
    cp = os.path.join(PRIOR, "cases_enriched.csv")
    if os.path.exists(cp):
        ce = pd.read_csv(cp, usecols=["case_number", "cluster", "cluster_name_en"])
        # the labelling run is resumable and may append a case twice; keep the latest row
        clusters = ce.drop_duplicates("case_number", keep="last").set_index("case_number").to_dict("index")

    rows = []
    for d in iter_decisions("train"):
        ix = d["index"]
        hdr, txt, disp = d.get("header") or "", d.get("full_text") or "", d.get("dispositive") or ""
        cons = d.get("considerations") or ""
        par = parties(hdr)
        cn = d["case_number"]
        lab = llm.get(cn, {})
        row = dict(
            case_number=cn, chamber=ix.get("chamber"), subject_area=ix.get("subject_area"), title=ix.get("title"),
            subtopic=subtopic(ix.get("title")), starred=bool(ix.get("starred")), language=d.get("language"),
            decision_date=ix.get("decision_date"), published_date=ix.get("published_date"),
            chars=len(txt), outcome=outcome(disp), judges=judge_count(hdr),
            suva_party=bool(SUVA.search(par)), suva_text=bool(SUVA.search(txt)), other_uvg_party=bool(OTHER_UVG.search(par)),
            n_uv_law=len(UV_LAW.findall(txt)), n_mv_law=len(MV_LAW.findall(txt)), n_iv_law=len(IV_LAW.findall(txt)),
            n_atsg=len(ATSG.findall(txt)), n_bge=len(BGE_CITE.findall(cons)), novelty=bool(NOVELTY.search(cons)),
            publication_marker=bool(PUBLICATION.search(hdr + txt[:3000])),
            llm_relevance=lab.get("accident_insurance_relevance"), llm_issue=lab.get("legal_issue"),
            cluster=clusters.get(cn, {}).get("cluster"), cluster_name=clusters.get(cn, {}).get("cluster_name_en"),
            positive=cn in pos, in_xlsx=cn in xlsx,
            in_window=WINDOW[0] <= (ix.get("decision_date") or "") <= WINDOW[1],
        )
        for k, rx in TOPIC_RE.items():
            row[f"t_{k}"] = len(rx.findall(cons))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "features.csv"), index=False)
    print(f"{len(df)} decisions, {df.positive.sum()} positives ({df.in_xlsx.sum()} xlsx), "
          f"{df.in_window.sum()} in window, llm labels for {df.llm_relevance.notna().sum()}")


if __name__ == "__main__":
    main()
