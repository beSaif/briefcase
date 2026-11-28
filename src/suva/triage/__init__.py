"""Relevance triage stage (`suva triage`). See core.py for the pipeline, score scale and leakage rules."""
from .core import main, score_decision

__all__ = ["main", "score_decision"]
