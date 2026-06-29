"""Metrics schema and helpers."""

from __future__ import annotations

import json
from pathlib import Path
from statistics import mean
from typing import Any

from pydantic import BaseModel, Field

VALID_ROUTES = frozenset({"simple", "tool", "missing_info", "risky", "error"})


class ScenarioMetric(BaseModel):
    scenario_id: str
    success: bool
    expected_route: str
    actual_route: str | None = None
    nodes_visited: int = 0
    retry_count: int = 0
    interrupt_count: int = 0
    approval_required: bool = False
    approval_observed: bool = False
    latency_ms: int = 0
    errors: list[str] = Field(default_factory=list)
    state_validation_errors: list[str] = Field(default_factory=list)


class MetricsReport(BaseModel):
    total_scenarios: int
    success_rate: float
    avg_nodes_visited: float
    total_retries: int
    total_interrupts: int
    total_state_validation_errors: int = 0
    avg_latency_ms: float = 0.0
    resume_success: bool = False
    scenario_metrics: list[ScenarioMetric]


def validate_final_state(
    state: dict[str, Any],
    *,
    expected_route: str,
    approval_required: bool,
) -> list[str]:
    """Return state validation errors after a graph run."""
    issues: list[str] = []
    route = state.get("route")
    if not route:
        issues.append("missing route")
    elif route not in VALID_ROUTES:
        issues.append(f"invalid route: {route}")
    if route and route != expected_route:
        issues.append(f"route mismatch: expected {expected_route}, got {route}")
    if not (state.get("final_answer") or state.get("pending_question")):
        issues.append("missing final_answer and pending_question")
    events = state.get("events") or []
    if not any(event.get("node") == "finalize" for event in events):
        issues.append("workflow did not reach finalize node")
    if approval_required and state.get("approval") is None:
        issues.append("approval required but missing")
    attempt = state.get("attempt", 0)
    max_attempts = state.get("max_attempts", 3)
    if attempt < 0:
        issues.append("negative attempt count")
    if attempt > max_attempts:
        issues.append(f"attempt {attempt} exceeds max_attempts {max_attempts}")
    if not state.get("thread_id"):
        issues.append("missing thread_id")
    if not state.get("scenario_id"):
        issues.append("missing scenario_id")
    return issues


def metric_from_state(
    state: dict[str, Any],
    expected_route: str,
    approval_required: bool,
    *,
    latency_ms: int = 0,
) -> ScenarioMetric:
    events = state.get("events", []) or []
    runtime_errors = list(state.get("errors", []) or [])
    actual_route = state.get("route")
    approval = state.get("approval")
    nodes = [event.get("node", "unknown") for event in events]
    retry_count = sum(1 for node in nodes if node == "retry")
    interrupt_count = sum(1 for node in nodes if node == "approval")
    validation_errors = validate_final_state(
        state,
        expected_route=expected_route,
        approval_required=approval_required,
    )
    success = actual_route == expected_route and bool(state.get("final_answer") or state.get("pending_question"))
    if approval_required:
        success = success and approval is not None
    success = success and not validation_errors
    return ScenarioMetric(
        scenario_id=str(state.get("scenario_id", "unknown")),
        success=success,
        expected_route=expected_route,
        actual_route=actual_route,
        nodes_visited=len(nodes),
        retry_count=retry_count,
        interrupt_count=interrupt_count,
        approval_required=approval_required,
        approval_observed=approval is not None,
        latency_ms=latency_ms,
        errors=runtime_errors,
        state_validation_errors=validation_errors,
    )


def summarize_metrics(items: list[ScenarioMetric]) -> MetricsReport:
    if not items:
        raise ValueError("No scenario metrics to summarize")
    return MetricsReport(
        total_scenarios=len(items),
        success_rate=sum(1 for item in items if item.success) / len(items),
        avg_nodes_visited=mean(item.nodes_visited for item in items),
        total_retries=sum(item.retry_count for item in items),
        total_interrupts=sum(item.interrupt_count for item in items),
        total_state_validation_errors=sum(len(item.state_validation_errors) for item in items),
        avg_latency_ms=mean(item.latency_ms for item in items),
        resume_success=False,
        scenario_metrics=items,
    )


def write_metrics(report: MetricsReport, output_path: str | Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")
