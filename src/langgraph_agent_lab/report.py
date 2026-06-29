"""Report generation helper."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from .metrics import MetricsReport

TEST_CASES = """
| Test file | What it verifies |
|---|---|
| `tests/test_routing.py` | All 4 routing functions: classify, evaluate, retry, approval paths |
| `tests/test_state.py` | Scenario model, `initial_state()` required fields, scenario loader |
| `tests/test_metrics.py` | `metric_from_state()` success/mismatch, `summarize_metrics()` |
| `tests/test_graph_smoke.py` | End-to-end graph invoke for 5 route types + finalize termination |
""".strip()

FALLBACK_MERMAID = """\
flowchart TD
    START([START]) --> intake
    intake --> classify
    classify -->|simple| answer
    classify -->|tool| tool
    classify -->|missing_info| clarify
    classify -->|risky| risky_action
    classify -->|error| retry
    tool --> evaluate
    evaluate -->|success| answer
    evaluate -->|needs_retry| retry
    retry -->|attempt < max| tool
    retry -->|max exceeded| dead_letter
    risky_action --> approval
    approval -->|approved| tool
    approval -->|rejected| clarify
    answer --> finalize
    clarify --> finalize
    dead_letter --> finalize
    finalize --> END([END])
"""


def _architecture_mermaid() -> str:
    try:
        from .graph import build_graph

        return build_graph().get_graph().draw_mermaid()
    except Exception:
        return FALLBACK_MERMAID


def render_report(metrics: MetricsReport) -> str:
    """Render a complete lab report from metrics data."""
    scenario_rows = "\n".join(
        f"| {item.scenario_id} | {item.expected_route} | {item.actual_route or '-'} "
        f"| {'yes' if item.success else 'no'} | {item.nodes_visited} | {item.retry_count} "
        f"| {item.interrupt_count} | {item.latency_ms} | {len(item.state_validation_errors)} |"
        for item in metrics.scenario_metrics
    )
    mermaid = _architecture_mermaid()

    return f"""# Day 08 Lab Report

## 1. Team / student

- Name: (fill in)
- Repo/commit: phase2-track3-day8-langgraph-agent
- Date: {datetime.now(UTC).strftime("%Y-%m-%d")}

## 2. Architecture

LangGraph workflow for support-ticket handling.

### Architecture diagram (Mermaid)

```mermaid
{mermaid}
```

### Flow summary

- `classify_node` uses LLM structured output to pick route.
- `answer_node` uses LLM with tool/approval context.
- Conditional routing lives in `routing.py`; graph wiring in `graph.py`.
- Each node appends audit events for metrics and debugging.

## 3. State schema

| Field | Reducer | Why |
|---|---|---|
| messages | append | audit conversation snippets |
| tool_results | append | accumulate tool outputs across retries |
| errors | append | track retry/runtime failures |
| events | append | node visit trail for metrics |
| route | overwrite | current classified route |
| attempt | overwrite | bounded retry counter |
| evaluation_result | overwrite | retry-loop gate |
| approval | overwrite | HITL decision |
| final_answer | overwrite | user-facing response |

## 4. Test cases

Run with `make test`.

{TEST_CASES}

## 5. Scenario results / metrics table

| Metric | Value |
|---|---:|
| total_scenarios | {metrics.total_scenarios} |
| success_rate | {metrics.success_rate:.0%} |
| avg_nodes_visited | {metrics.avg_nodes_visited:.1f} |
| total_retries | {metrics.total_retries} |
| total_interrupts | {metrics.total_interrupts} |
| total_state_validation_errors | {metrics.total_state_validation_errors} |
| avg_latency_ms | {metrics.avg_latency_ms:.0f} |
| resume_success | {metrics.resume_success} |

| Scenario | Expected | Actual | Success | Nodes | Retries | Interrupts | Latency (ms) | Validation errors |
|---|---|---|---:|---:|---:|---:|---:|---:|
{scenario_rows}

## 6. Failure analysis

1. **Retry or tool failure:** `tool_node` simulates transient `ERROR` for error-route scenarios. `evaluate_node` routes to `retry` until `attempt >= max_attempts`, then `dead_letter` escalates (S07 with `max_attempts=1`).
2. **Risky action without approval:** risky queries go through `risky_action` then `approval` before tool execution. `validate_final_state()` flags missing approval when `requires_approval=true`.

## 7. Persistence / recovery evidence

- Checkpointer: MemorySaver by default; SQLite via `build_checkpointer("sqlite")`.
- Each scenario uses `thread_id` = `thread-{{scenario_id}}` in `configurable`.
- `resume_success` set when `get_state_history()` returns checkpoints.

## 8. Extension work

- SQLite checkpointer in `persistence.py`.
- Mock HITL in `approval_node` (`LANGGRAPH_INTERRUPT=true` for real interrupts).
- Mermaid diagram exported from compiled graph.

## 9. Improvement plan

- Real approval UI with `interrupt()` / resume.
- LLM-as-judge in `evaluate_node`.
- Per-node latency breakdown in audit events.
"""


def write_report(metrics: MetricsReport, output_path: str | Path) -> None:
    """Write the rendered report to a file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report(metrics), encoding="utf-8")
