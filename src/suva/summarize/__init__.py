"""DE + FR summaries of Federal Supreme Court judgements in Suva's house style.

Pipeline (pipeline.py, all LLM calls on Apertus v1.5 70B via suva.llm):
  1. source.py    deterministic reading of the judgement: parties, outcome from the dispositive, bench size,
                  publication flag, insurance branch, consideration numbers, cited articles, amounts, dates, the
                  verbatim procedural paragraphs (A./B./C.) and which considerations only restate the cantonal
                  court or a party
  2. analysis.py  case note (legal question, key holding, novelty, facts, the court's principles + application,
                  each with a verbatim quote and a consideration number); the quote is located in the judgement
                  and fixes the reference (works for Italian judgements too), invented quotes are dropped
  3. DE and FR writers in parallel from the same note: few-shots = most similar human summaries, preferring
                  those originally written in the target language and lawyer-approved UI summaries
                  (fewshot.py); terminology mined from the 55 parallel examples (style.py, terminology.json)
  4. deterministic post-editing (style.fixup: statute abbreviations into the summary's language incl. Italian
                  OAI/LAINF/OAINF, Swiss spelling, citation format), verification (verify.py: references, articles,
                  outcome, remand addressees, wrong-language abbreviations and terms, words carried over from the
                  judgement's language (lexicon.py), outcome told in the facts, passages copied from a few-shot,
                  length), targeted span-edit repair; an Apertus self-check (review.py) exists but is off
  5. store.upsert_summary with the verification report in meta

Public interface (used by the CLI and the web UI):
    summarize_decision(c, decision_id, langs=("de", "fr"), force=False, on_progress=None) -> dict
    main(argv)                                   # `suva summarize ...`
"""
from .pipeline import generate, main, summarize_decision

__all__ = ["summarize_decision", "main", "generate"]
