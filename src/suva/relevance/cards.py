"""Step 1: one legal-point card per gated ruling (Apertus, prompt in the ruling's language).

The card records what the court decided and HOW: court_action (interpret | refine | extend | confirm_disputed |
apply_to_facts | arbitrariness_only | depart | procedural), standard of review, legal question, rule stated,
provisions, outcome ... Same prompt and text excerpts as analysis/relevance_pack/step1_cards.py.
Calls go through suva.llm.chat (cached in var/llm_cache.db).
"""
from __future__ import annotations

import json
import re

from .. import llm
from .prompts_card import CARD_PROMPTS, COURT_ACTIONS

HEAD_CHARS, FACTS_CHARS, DISP_CHARS = 2500, 3000, 1500
CONS_HEAD, CONS_TAIL = 12000, 8000
VERSION = "card-v1"


def prompt_lang(language: str | None) -> str:
    """French rulings get the French prompt; German and Italian rulings the German one."""
    return "fr" if language == "fr" else "de"


def compile_prompt(messages: list[dict], **values: str) -> list[dict]:
    """Fill {{name}} placeholders (the prompts were written as Langfuse mustache templates)."""
    def fill(text: str) -> str:
        return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values.get(m.group(1), "")), text)
    return [{"role": m["role"], "content": fill(m["content"])} for m in messages]


def parse_last_json(text: str):
    """The last top-level JSON object in the text (reasoning or <think> blocks before it are ignored)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    found, depth, start = None, 0, None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                try:
                    found = json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    pass
    return found


def excerpt(text: str) -> str:
    return text if len(text) <= CONS_HEAD + CONS_TAIL else text[:CONS_HEAD] + "\n[…]\n" + text[-CONS_TAIL:]


def card(d: dict, cache_only: bool = False) -> dict | None:
    """The card for one decisions row, or None if the reply is not a JSON object."""
    lang = prompt_lang(d.get("language"))
    messages = compile_prompt(
        CARD_PROMPTS[lang], fall=d["case_number"], sachgebiet=d.get("subject_area") or "", titel=d.get("title") or "",
        kopf=(d.get("header") or "")[:HEAD_CHARS], sachverhalt=(d.get("facts") or "")[:FACTS_CHARS],
        erwaegungen=excerpt(d.get("considerations") or ""), dispositiv=(d.get("dispositive") or "")[:DISP_CHARS])
    out = parse_last_json(llm.chat(messages, max_tokens=1500, temperature=0.0, cache_only=cache_only))
    if not isinstance(out, dict):
        return None
    ca = str(out.get("court_action") or "").strip().lower()
    out["court_action"] = ca if ca in COURT_ACTIONS else None  # e.g. "remanded" written into court_action
    return out
