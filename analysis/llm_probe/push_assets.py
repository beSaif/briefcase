"""Push the triage prompts and the gated-train dataset to the self-hosted Langfuse (idempotent).

- Prompts suva-triage-relevance-de / -fr (chat, label "latest"). A new version is created only when the text changed.
- Dataset suva-triage-train-h2: one item per gated train case, stable item ids so re-runs upsert instead of duplicating.
  The decision text is NOT stored in the dataset; the task loads it from data/train/decisions.
Run: uv run --no-project --with langfuse==5.2.0 --with openai==3.60.0 --with pandas python analysis/llm_probe/push_assets.py
"""
import probe_common as C

C.load_env()

from langfuse import get_client  # noqa: E402  (after load_env, so the SDK sees the credentials)

from judge_prompts import JUDGE_PROMPTS  # noqa: E402
from prompts import CLASSIFY_PROMPTS, CLASSIFY_V2_PROMPTS, PROMPTS  # noqa: E402

PROMPT_SETS = [  # (prompt texts, Langfuse names, commit message for a new version)
    (PROMPTS, C.PROMPT_NAMES, "relevance triage v1: zero-shot, legal question vs fact assessment"),
    (CLASSIFY_PROMPTS, C.CLASSIFY_PROMPT_NAMES, "classify v1: yes/no with reasons for/against, if in doubt yes"),
    (CLASSIFY_V2_PROMPTS, C.CLASSIFY_V2_PROMPT_NAMES,
     "classify v2 p3: condition 3 softened, hard clarifies_rule gate removed, include on clear hook in doubt, IV passes with ATSG hook; FR rewritten cleanly"),
    (JUDGE_PROMPTS, C.JUDGE_PROMPT_NAMES, "judge v1: grounded in picked rulings + Suva summaries; own_legal_point + verdict"),
]


def push_prompts(lf):
    for texts, names, commit in PROMPT_SETS:
        for lang, messages in texts.items():
            push_one(lf, names[lang], lang, messages, commit)


def push_one(lf, name, lang, messages, commit):
    """Create a new prompt version only when the text differs from the current 'latest' version."""
    try:
        current = lf.get_prompt(name, label=C.PROMPT_LABEL, type="chat", cache_ttl_seconds=0)
        # Langfuse stores chat messages with an extra "type": "message" key; compare role and content only
        stored = [{"role": m.get("role"), "content": m.get("content")} for m in current.prompt]
        if stored == messages:
            print(f"prompt {name}: unchanged (v{current.version})")
            return
    except Exception:  # prompt does not exist yet
        pass
    p = lf.create_prompt(name=name, type="chat", prompt=messages, labels=[C.PROMPT_LABEL],
                         tags=["suva-triage", lang], config={"temperature": 0.0}, commit_message=commit)
    print(f"prompt {name}: created v{p.version}")


def push_dataset(lf):
    g = C.gated_train()
    try:
        lf.create_dataset(name=C.DATASET,
                          description="Train decisions dated 2025-10-01..2026-03-31 that pass the H2 gate "
                                      "(8C/9C, UV/MV or IV, not procedural). expected_output.relevant = in Suva's xlsx.",
                          metadata={"source": "analysis/output/features.csv", "gate": "H2"})
    except Exception as e:  # already exists
        print(f"dataset {C.DATASET}: exists ({type(e).__name__})")
    for r in g.itertuples():
        lf.create_dataset_item(
            dataset_name=C.DATASET,
            id=f"h2-{r.case_number.replace('/', '-')}",
            input={"case_number": r.case_number, "json_file": C.json_file_for(r.case_number, r.decision_date),
                   "language": r.language, "area": r.area},
            expected_output={"relevant": bool(r.in_xlsx)},
            metadata={"quarter": r.quarter, "area": r.area, "outcome": r.outcome, "chars": int(r.chars),
                      "suva_party": bool(r.suva_party), "subtopic": r.subtopic if isinstance(r.subtopic, str) else "",
                      "subject_area": r.subject_area},
        )
    print(f"dataset {C.DATASET}: {len(g)} items upserted ({int(g.in_xlsx.sum())} relevant)")


if __name__ == "__main__":
    lf = get_client()
    push_prompts(lf)
    push_dataset(lf)
    lf.flush()
