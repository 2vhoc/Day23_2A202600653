"""Node functions for the LangGraph workflow.

Each function receives AgentState and returns a partial state update dict.
Do NOT mutate input state — return new values only.

LLM REQUIREMENT:
- classify_node MUST use a real LLM call (structured output for intent classification)
- answer_node MUST use a real LLM call (grounded response generation)
- evaluate_node SHOULD use LLM-as-judge (bonus points; heuristic acceptable for base score)
"""

from __future__ import annotations

from .state import AgentState, make_event


# ─── EXAMPLE: working node (provided for reference) ──────────────────
def intake_node(state: AgentState) -> dict:
    """Normalize raw query. This node is provided as a working example."""
    query = state.get("query", "").strip()
    return {
        "query": query,
        "messages": [f"intake:{query[:40]}"],
        "events": [make_event("intake", "completed", "query normalized")],
    }


# ─── TODO(student): implement ALL nodes below ────────────────────────


def classify_node(state: AgentState) -> dict:
    """Classify the query into a route using an LLM.

    *** MUST use a real LLM call — keyword-only heuristics will lose points. ***

    Use .with_structured_output() or equivalent to get reliable enum classification.
    The LLM should classify into one of: simple, tool, missing_info, risky, error.

    Hints:
    - See llm.py for the get_llm() helper
    - Use Pydantic model or TypedDict with .with_structured_output()
    - Set risk_level to "high" for risky routes, "low" otherwise
    - Priority guide: risky > tool > missing_info > error > simple

    Return: {"route": str, "risk_level": str, "events": [make_event(...)]}
    """
    from pydantic import BaseModel
    from .llm import get_llm
    class Classification(BaseModel):
        route: str  # simple | tool | missing_info | risky | error
        reason: str
    llm = get_llm()
    structed = llm.with_structured_output(Classification)
    prompt = f"""Classify this support ticket query into exactly one route.
                Query: {state["query"]}
                Routes (pick ONE, priority order matters):
                - risky: refund, delete account, send email, cancel — actions with side effects
                - tool: lookup order, tracking, search information
                - missing_info: vague, no context ("can you fix it?")
                - error: timeout, crash, system failure
                - simple: general questions, no tool needed
                Return route + reason."""
    response = structed.invoke(prompt)
    router = response.route
    risk_level = "high" if router == "risky" else "low"
    return {
        "route": router,
        "risk_level": risk_level,
        "events": [make_event("classify", "completed", "query classified")],
    }


def tool_node(state: AgentState) -> dict:
    attempt = state.get("attempt", 0)
    route = state.get("route", "")

    if route == "error" and attempt < 2:
        result = "ERROR: transient failure"
    else:
        result = f"OK: processed query '{state.get('query', '')[:50]}'"

    return {
        "tool_results": [result],
        "events": [make_event("tool", "completed", result)],
    }
def evaluate_node(state: AgentState) -> dict:
    results = state.get("tool_results") or []
    latest = results[-1] if results else ""
    evaluation = "needs_retry" if "ERROR" in latest else "success"
    return {
        "evaluation_result": evaluation,
        "events": [make_event("evaluate", "completed", evaluation)],
    }

def answer_node(state: AgentState) -> dict:
    from .llm import get_llm

    context_parts = [f"User query: {state.get('query', '')}"]
    if state.get("tool_results"):
        context_parts.append(f"Tool results: {state['tool_results']}")
    if state.get("approval"):
        context_parts.append(f"Approval: {state['approval']}")
    if state.get("proposed_action"):
        context_parts.append(f"Action: {state['proposed_action']}")

    prompt = "\n".join(context_parts) + "\n\nWrite a helpful support response."
    answer = get_llm().invoke(prompt).content

    return {
        "final_answer": answer,
        "events": [make_event("answer", "completed", "response generated")],
    }

def ask_clarification_node(state: AgentState) -> dict:
    q = f"Can you provide more details about: '{state.get('query', '')}'?"
    return {
        "pending_question": q,
        "final_answer": q,
        "events": [make_event("clarify", "completed", q)],
    }


def risky_action_node(state: AgentState) -> dict:
    action = f"Proposed risky action for: {state.get('query', '')}"
    return {
        "proposed_action": action,
        "events": [make_event("risky_action", "pending", action)],
    }

def approval_node(state: AgentState) -> dict:
    return {
        "approval": {"approved": True, "reviewer": "mock-reviewer", "comment": "auto-approved"},
        "events": [make_event("approval", "approved", "mock HITL")],
    }

def retry_or_fallback_node(state: AgentState) -> dict:
    attempt = state.get("attempt", 0) + 1
    return {
        "attempt": attempt,
        "errors": [f"retry attempt {attempt}"],
        "events": [make_event("retry", "retry", f"attempt {attempt}")],
    }

def dead_letter_node(state: AgentState) -> dict:
    return {
        "final_answer": "Request failed after max retries. Escalated to support.",
        "events": [make_event("dead_letter", "failed", "max retries exceeded")],
    }
def finalize_node(state: AgentState) -> dict:
    return {"events": [make_event("finalize", "completed", "workflow finished")]}