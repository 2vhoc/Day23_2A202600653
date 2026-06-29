"""Routing functions for conditional edges.

Each function takes AgentState and returns a string — the name of the next node.
These strings MUST match node names registered in graph.py.
"""

from __future__ import annotations

from .state import AgentState


def route_after_classify(state: AgentState) -> str:
    """Map classified route to the next graph node.

    Mapping:
    - "simple"       → "answer"
    - "tool"         → "tool"
    - "missing_info" → "clarify"
    - "risky"        → "risky_action"
    - "error"        → "retry"
    - unknown/default → "answer"

    Hint: use a dict mapping for clean implementation.
    """
    return {
        "simple": "answer",
        "tool": "tool",
        "missing_info": "clarify",
        "risky": "risky_action",
        "error": "retry",
        "unknown": "answer",
    }.get(state.get("route", ""), "answer")



def route_after_evaluate(state: AgentState) -> str:
    if state.get("evaluation_result") == "needs_retry":
        return "retry"
    return "answer"
def route_after_retry(state: AgentState) -> str:
    if state.get("attempt", 0) < state.get("max_attempts", 3):
        return "tool"
    return "dead_letter"
def route_after_approval(state: AgentState) -> str:
    approval = state.get("approval") or {}
    if approval.get("approved"):
        return "tool"
    return "clarify"