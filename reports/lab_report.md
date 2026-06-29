# Day 08 Lab Report

## 1. Team / student

- Name: Vũ Văn Học - 2A202600653
- Repo/commit: phase2-track3-day8-langgraph-agent
- Date: 2026-06-29

## 2. Architecture

LangGraph workflow for support-ticket handling.

### Architecture diagram (Mermaid)

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__(<p>__start__</p>)
	intake(intake)
	classify(classify)
	tool(tool)
	evaluate(evaluate)
	answer(answer)
	clarify(clarify)
	risky_action(risky_action)
	approval(approval)
	retry(retry)
	dead_letter(dead_letter)
	finalize(finalize)
	__end__(<p>__end__</p>)
	__start__ --> intake;
	intake --> classify;
	classify --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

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

| Test file | What it verifies |
|---|---|
| `tests/test_routing.py` | All 4 routing functions: classify, evaluate, retry, approval paths |
| `tests/test_state.py` | Scenario model, `initial_state()` required fields, scenario loader |
| `tests/test_metrics.py` | `metric_from_state()` success/mismatch, `summarize_metrics()` |
| `tests/test_graph_smoke.py` | End-to-end graph invoke for 5 route types + finalize termination |

## 5. Scenario results / metrics table

| Metric | Value |
|---|---:|
| total_scenarios | 7 |
| success_rate | 100% |
| avg_nodes_visited | 6.4 |
| total_retries | 3 |
| total_interrupts | 2 |
| total_state_validation_errors | 0 |
| avg_latency_ms | 3094 |
| resume_success | True |

| Scenario | Expected | Actual | Success | Nodes | Retries | Interrupts | Latency (ms) | Validation errors |
|---|---|---|---:|---:|---:|---:|---:|---:|
| S01_simple | simple | simple | yes | 4 | 0 | 0 | 7189 | 0 |
| S02_tool | tool | tool | yes | 6 | 0 | 0 | 1853 | 0 |
| S03_missing | missing_info | missing_info | yes | 4 | 0 | 0 | 739 | 0 |
| S04_risky | risky | risky | yes | 8 | 0 | 1 | 3892 | 0 |
| S05_error | error | error | yes | 10 | 2 | 0 | 5111 | 0 |
| S06_delete | risky | risky | yes | 8 | 0 | 1 | 1838 | 0 |
| S07_dead_letter | error | error | yes | 5 | 1 | 0 | 1036 | 0 |

## 6. Failure analysis

1. **Retry or tool failure:** `tool_node` simulates transient `ERROR` for error-route scenarios. `evaluate_node` routes to `retry` until `attempt >= max_attempts`, then `dead_letter` escalates (S07 with `max_attempts=1`).
2. **Risky action without approval:** risky queries go through `risky_action` then `approval` before tool execution. `validate_final_state()` flags missing approval when `requires_approval=true`.

## 7. Persistence / recovery evidence

- Checkpointer: MemorySaver by default; SQLite via `build_checkpointer("sqlite")`.
- Each scenario uses `thread_id` = `thread-{scenario_id}` in `configurable`.
- `resume_success` set when `get_state_history()` returns checkpoints.

## 8. Extension work

- SQLite checkpointer in `persistence.py`.
- Mock HITL in `approval_node` (`LANGGRAPH_INTERRUPT=true` for real interrupts).
- Mermaid diagram exported from compiled graph.

## 9. Improvement plan

- Real approval UI with `interrupt()` / resume.
- LLM-as-judge in `evaluate_node`.
- Per-node latency breakdown in audit events.
