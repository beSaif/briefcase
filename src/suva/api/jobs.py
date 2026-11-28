"""Background jobs for slow LLM work (scoring, summarising) with visible progress.

A summary takes a minute or more on Apertus 70B, so requests only enqueue a job
and return at once; the browser polls /api/jobs.  The pipeline modules are
imported lazily inside the job, so the UI works (and says so) while they are
missing or broken.
"""
from __future__ import annotations

import importlib
import itertools
import queue
import threading
import time
import traceback
from typing import Any, Callable

from .. import store

KINDS = {
    # kind: (module, function)
    "score": ("suva.triage", "score_decision"),
    "summarize": ("suva.summarize", "summarize_decision"),
    "passages": ("suva.summarize.pipeline", "passage_check"),   # after a lawyer's save (see save_summary)
    "lessons": ("suva.summarize.lessons", "scan_decision"),   # started by the server after a summary edit
}


class JobError(Exception):
    """A failure with a message that is safe and useful to show to the lawyer."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail


def resolve(kind: str) -> Callable[..., Any]:
    mod_name, fn_name = KINDS[kind]
    try:
        mod = importlib.import_module(mod_name)
    except ImportError as e:
        raise JobError("module_missing", f"{mod_name}: {e}") from e
    fn = getattr(mod, fn_name, None)
    if fn is None:
        raise JobError("function_missing", f"{mod_name}.{fn_name}")
    return fn


def available(kind: str) -> bool:
    try:
        resolve(kind)
        return True
    except JobError:
        return False
    except Exception:  # noqa: BLE001 - a module that fails to import is "not available"
        return False


class Jobs:
    def __init__(self, workers: int = 2, on_done: Callable[[dict], None] | None = None):
        self._q: queue.Queue[str] = queue.Queue()
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self._on_done = on_done
        for i in range(max(1, workers)):
            threading.Thread(target=self._worker, name=f"suva-job-{i}", daemon=True).start()

    # ------------------------------------------------------------ public
    def submit(self, kind: str, decision_id: str, case_number: str | None, **kwargs) -> dict:
        with self._lock:
            for j in self._jobs.values():  # one live job per (kind, decision)
                # a running lessons scan may already have read the edits, so a new edit needs a new scan
                live = ("queued",) if kind == "lessons" else ("queued", "running")
                if j["kind"] == kind and j["decision_id"] == decision_id and j["status"] in live:
                    return dict(j)
            jid = f"j{next(self._ids)}"
            self._jobs[jid] = {
                "id": jid, "kind": kind, "decision_id": decision_id, "case_number": case_number,
                "kwargs": kwargs, "status": "queued", "step": "", "step_key": None, "step_args": None, "log": [], "error": None, "error_code": None,
                "queued_at": time.time(), "started_at": None, "finished_at": None,
            }
            self._trim()
        self._q.put(jid)
        return self.get(jid)

    def get(self, jid: str) -> dict | None:
        with self._lock:
            j = self._jobs.get(jid)
            return self._public(j) if j else None

    def list(self, decision_id: str | None = None) -> list[dict]:
        with self._lock:
            js = [self._public(j) for j in self._jobs.values() if decision_id in (None, j["decision_id"])]
        return sorted(js, key=lambda j: j["queued_at"], reverse=True)

    # ------------------------------------------------------------ internals
    @staticmethod
    def _public(j: dict) -> dict:
        out = {k: v for k, v in j.items() if k != "kwargs"}
        now = time.time()
        if j["started_at"]:
            out["elapsed"] = round((j["finished_at"] or now) - j["started_at"], 1)
        out["log"] = list(j["log"][-12:])
        return out

    def _trim(self, keep: int = 200) -> None:
        done = [k for k, j in self._jobs.items() if j["status"] in ("done", "error")]
        for k in done[: max(0, len(self._jobs) - keep)]:
            self._jobs.pop(k, None)

    def _update(self, jid: str, **kw) -> None:
        with self._lock:
            j = self._jobs[jid]
            j.update(kw)
            if kw.get("step"):   # key and args let the UI show the step in its own language (i18n.js "step_*")
                j["log"].append({"t": round(time.time() - (j["started_at"] or time.time()), 1), "msg": kw["step"],
                                 "key": kw.get("step_key"), "args": kw.get("step_args")})

    def _worker(self) -> None:
        c = None
        while True:
            jid = self._q.get()
            with self._lock:
                j = self._jobs.get(jid)
                if not j:
                    continue
                kind, did, kwargs = j["kind"], j["decision_id"], dict(j["kwargs"])
            self._update(jid, status="running", started_at=time.time())
            try:
                if c is None:
                    c = store.connect()
                fn = resolve(kind)
                if kind in ("summarize", "passages"):
                    result = fn(c, did, langs=tuple(kwargs.get("langs") or ("de", "fr")),
                                force=bool(kwargs.get("force")),
                                on_progress=lambda msg, _jid=jid: self._update(
                                    _jid, step=str(msg)[:300], step_key=getattr(msg, "key", None),
                                    step_args=getattr(msg, "args", None)))
                else:
                    result = fn(c, did, force=bool(kwargs.get("force")))
                self._update(jid, status="done", finished_at=time.time(), result=_brief(result))
            except JobError as e:
                self._update(jid, status="error", finished_at=time.time(), error=e.detail, error_code=e.code)
            except Exception as e:  # noqa: BLE001 - surfaced to the UI
                from .. import llm
                code = "llm_error" if isinstance(e, llm.LLMError) else "failed"
                if code == "llm_error":
                    print(f"job {jid} ({kind} {did}): LLM error: {e}", flush=True)
                else:
                    traceback.print_exc()
                self._update(jid, status="error", finished_at=time.time(),
                             error=f"{type(e).__name__}: {str(e)[:400]}", error_code=code)
                try:  # a broken connection must not poison the next job
                    c and c.rollback()
                except Exception:  # noqa: BLE001
                    c = None
            finally:
                if self._on_done:
                    try:
                        with self._lock:
                            snap = dict(self._jobs.get(jid) or {})
                        self._on_done(snap)
                    except Exception:  # noqa: BLE001
                        traceback.print_exc()


def _brief(result: Any) -> Any:
    """Small, JSON-safe digest of a pipeline return value (no full texts)."""
    if isinstance(result, dict):
        out = {}
        for k, v in list(result.items())[:20]:
            if isinstance(v, (int, float, bool)) or v is None:
                out[k] = v
            elif isinstance(v, str):
                out[k] = v[:160]
            elif isinstance(v, dict):
                out[k] = {kk: (vv[:120] if isinstance(vv, str) else vv) for kk, vv in v.items()
                          if isinstance(vv, (str, int, float, bool)) or vv is None}
        return out
    return None
