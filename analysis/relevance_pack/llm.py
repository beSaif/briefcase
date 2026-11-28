"""Apertus via the Keera gateway, traced in Langfuse: env loading, clients, prompt push, JSON parsing, experiments."""
import json
import os
import re
import sys

import config as C

_lf = _client = None


def load_env():
    """KEY=value lines from the repo .env into os.environ (existing env vars win). Values are never printed."""
    path = os.path.join(C.ROOT, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if os.environ.get("LANGFUSE_BASE_URL") and not os.environ.get("LANGFUSE_HOST"):
        os.environ["LANGFUSE_HOST"] = os.environ["LANGFUSE_BASE_URL"]
    missing = [k for k in ("LANGFUSE_BASE_URL", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "KEERA_ENDPOINT", "CSCS_API_KEY")
               if not os.environ.get(k)]
    if missing:
        sys.exit(f"missing in .env or environment: {', '.join(missing)}")


def clients():
    """(Langfuse client, async OpenAI-compatible Keera client). The async client matters: the experiment runner is
    asyncio-based, and a synchronous task would serialise all calls."""
    global _lf, _client
    if _lf is None:
        load_env()
        from langfuse import get_client
        from langfuse.openai import AsyncOpenAI
        _lf = get_client()
        _client = AsyncOpenAI(base_url=os.environ["KEERA_ENDPOINT"].rstrip("/"), api_key=os.environ["CSCS_API_KEY"],
                              max_retries=4, timeout=600)
    return _lf, _client


def push_prompts(prompts, names, commit):
    """Create a new Langfuse prompt version only when the text changed (compares role + content)."""
    lf, _ = clients()
    for lang, messages in prompts.items():
        name = names[lang]
        try:
            cur = lf.get_prompt(name, label=C.PROMPT_LABEL, type="chat", cache_ttl_seconds=0)
            if [{"role": m.get("role"), "content": m.get("content")} for m in cur.prompt] == messages:
                print(f"prompt {name}: unchanged (v{cur.version})")
                continue
        except Exception:  # prompt does not exist yet
            pass
        p = lf.create_prompt(name=name, type="chat", prompt=messages, labels=[C.PROMPT_LABEL],
                             tags=["suva-triage", lang], config={"temperature": 0.0}, commit_message=commit)
        print(f"prompt {name}: created v{p.version}")


def parse_last_json(text):
    """The last top-level JSON object in the text (reasoning before it, or <think> blocks, are ignored)."""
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


def to_bool(value):
    if isinstance(value, bool):
        return value
    v = str(value or "").strip().lower()
    return True if v in {"yes", "ja", "oui", "true", "1"} else False if v in {"no", "nein", "non", "false", "0"} else None


def run(experiment, run_name, data, task, evaluators, description, metadata):
    """Langfuse experiment on local items; returns the item results (each has .item, .output, .trace_id)."""
    lf, _ = clients()
    res = lf.run_experiment(name=experiment, run_name=run_name, data=data, task=task, evaluators=evaluators,
                            max_concurrency=C.CONCURRENCY, description=description, metadata=metadata)
    lf.flush()
    return res.item_results
