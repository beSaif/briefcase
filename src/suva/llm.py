"""Thin OpenAI-compatible chat client for Apertus v1.5 with disk cache + retries.

    from suva import llm
    text = llm.chat([{"role": "user", "content": "..."}], max_tokens=400)
    obj  = llm.chat_json(messages, max_tokens=400)          # parsed JSON object
    outs = llm.pmap(fn, items, workers=8)                    # ordered thread map

Every request is cached in var/llm_cache.db keyed by the full request, so
re-running a pipeline stage is free and deterministic (temperature 0 default).
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Iterable

import httpx

from . import config

_client_lock = threading.Lock()
_client: httpx.Client | None = None
_sem = threading.BoundedSemaphore(config.LLM_CONCURRENCY)
usage = {"calls": 0, "cache_hits": 0, "prompt_tokens": 0, "completion_tokens": 0}
_usage_lock = threading.Lock()


class LLMError(RuntimeError):
    pass


def _http() -> httpx.Client:
    global _client
    with _client_lock:
        if _client is None:
            _client = httpx.Client(timeout=httpx.Timeout(300.0, connect=20.0))
        return _client


def _cache() -> sqlite3.Connection:
    config.VAR_DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(config.LLM_CACHE_PATH, timeout=60)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, model TEXT, response TEXT, created REAL)")
    return c


def chat(
    messages: list[dict],
    *,
    model: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = 1024,
    json_mode: bool = False,
    cache: bool = True,
    retries: int = 6,
    extra: dict | None = None,
    cache_only: bool = False,
) -> str:
    """Return the assistant message content. Raises LLMError after retries.
    cache_only: answer from var/llm_cache.db or raise LLMError, never call the endpoint (offline re-runs)."""
    model = model or config.LLM_NAME
    body: dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if extra:
        body.update(extra)
    key = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if cache:
        with _cache() as c:
            row = c.execute("SELECT response FROM cache WHERE key=?", (key,)).fetchone()
        if row:
            with _usage_lock:
                usage["cache_hits"] += 1
            return row[0]
    if cache_only:
        raise LLMError("not in the LLM cache (cache-only run)")
    if not config.LLM_API_KEY:
        raise LLMError("LLM_API_KEY is not set (see README: LLM_NAME, LLM_BASE_URL, LLM_API_KEY)")
    last = ""
    for attempt in range(retries):
        try:
            with _sem:
                r = _http().post(
                    f"{config.LLM_BASE_URL}/chat/completions",
                    headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                    json=body,
                )
            if r.status_code == 200:
                data = r.json()
                msg = data["choices"][0]["message"]
                content = msg.get("content") or ""
                u = data.get("usage") or {}
                with _usage_lock:
                    usage["calls"] += 1
                    usage["prompt_tokens"] += u.get("prompt_tokens") or 0
                    usage["completion_tokens"] += u.get("completion_tokens") or 0
                if content.strip():
                    if cache:
                        with _cache() as c:
                            c.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?,?)", (key, model, content, time.time()))
                    return content
                last = "empty completion"
            else:
                last = f"HTTP {r.status_code}: {r.text[:300]}"
                if r.status_code in (400, 401, 403, 404, 422):
                    raise LLMError(last)
        except (httpx.HTTPError, KeyError, ValueError) as e:  # network / malformed payload
            last = f"{type(e).__name__}: {e}"
        time.sleep(min(60, 2 ** attempt) + random.random())
    raise LLMError(f"LLM call failed after {retries} attempts: {last}")


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def parse_json(text: str) -> Any:
    """Parse a JSON object out of a model reply (tolerates fences / prose around it)."""
    t = _FENCE.sub("", text.strip())
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start = t.find("{")
    if start < 0:
        raise ValueError(f"no JSON object in reply: {text[:200]!r}")
    depth, in_str, esc = 0, False, False
    for i in range(start, len(t)):
        ch = t[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(t[start : i + 1])
    raise ValueError(f"unterminated JSON object in reply: {text[:200]!r}")


def chat_json(messages: list[dict], *, attempts: int = 3, **kw) -> Any:
    """chat() + parse_json(); retries (bypassing the cache) when the reply is not valid JSON."""
    kw.setdefault("json_mode", True)
    err: Exception | None = None
    for i in range(attempts):
        if i > 0 and kw.get("cache_only"):
            break  # a cached reply that does not parse cannot be retried without the endpoint
        text = chat(messages, **{**kw, "cache": kw.get("cache", True) and i == 0})
        try:
            obj = parse_json(text)
            if i > 0 and kw.get("cache", True):  # store the good reply under the original key
                chat_cache_put(messages, text, **kw)
            return obj
        except ValueError as e:
            err = e
    raise LLMError(f"model did not return valid JSON: {err}")


def chat_cache_put(messages: list[dict], content: str, *, model: str | None = None, temperature: float = 0.0,
                   max_tokens: int = 1024, json_mode: bool = False, extra: dict | None = None, **_) -> None:
    model = model or config.LLM_NAME
    body: dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if extra:
        body.update(extra)
    key = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    with _cache() as c:
        c.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?,?)", (key, model, content, time.time()))


def pmap(fn: Callable[[Any], Any], items: Iterable[Any], workers: int | None = None, progress: str | None = None) -> list:
    """Ordered thread map. Exceptions are returned in place (check isinstance(x, Exception))."""
    items = list(items)
    done = [0]
    lock = threading.Lock()

    def run(x):
        try:
            out = fn(x)
        except Exception as e:  # noqa: BLE001 - surfaced to the caller per item
            out = e
        if progress:
            with lock:
                done[0] += 1
                if done[0] % 25 == 0 or done[0] == len(items):
                    print(f"[{progress}] {done[0]}/{len(items)}", flush=True)
        return out

    with ThreadPoolExecutor(max_workers=workers or config.LLM_CONCURRENCY) as ex:
        return list(ex.map(run, items))


def chat_stream(messages: list[dict], *, model: str | None = None, temperature: float = 0.0, max_tokens: int = 1024,
                cache: bool = True) -> Iterable[str]:
    """Like chat(), but yields the reply in pieces as the server writes it (OpenAI-style SSE).
    A cached reply comes back as one piece; a finished reply is cached under the same key as chat()."""
    model = model or config.LLM_NAME
    body: dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    key = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if cache:
        with _cache() as c:
            row = c.execute("SELECT response FROM cache WHERE key=?", (key,)).fetchone()
        if row:
            with _usage_lock:
                usage["cache_hits"] += 1
            yield row[0]
            return
    if not config.LLM_API_KEY:
        raise LLMError("LLM_API_KEY is not set (see README: LLM_NAME, LLM_BASE_URL, LLM_API_KEY)")
    parts: list[str] = []
    try:
        with _sem, _http().stream("POST", f"{config.LLM_BASE_URL}/chat/completions",
                                  headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                                  json={**body, "stream": True}) as r:
            if r.status_code != 200:
                raise LLMError(f"HTTP {r.status_code}: {r.read()[:300]!r}")
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    delta = json.loads(data)["choices"][0].get("delta", {}).get("content") or ""
                except (ValueError, KeyError, IndexError):
                    continue
                if delta:
                    parts.append(delta)
                    yield delta
    except httpx.HTTPError as e:
        raise LLMError(f"{type(e).__name__}: {e}") from e
    text = "".join(parts)
    with _usage_lock:
        usage["calls"] += 1
    if cache and text.strip():
        with _cache() as c:
            c.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?,?)", (key, model, text, time.time()))
