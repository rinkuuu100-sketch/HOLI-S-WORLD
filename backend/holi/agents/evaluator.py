"""SelfEvaluator & RecoveryPlanner — verifies DAG node completion and proposes bounded alternate strategies."""

from __future__ import annotations

from typing import Any

from holi.core.models import ActionLifecycleStatus, PlanNode


def classify_error(error_text: str) -> str:
    low = (error_text or "").lower()
    if "timeout" in low or "timed out" in low:
        return "timeout"
    if "permission" in low or "access denied" in low:
        return "permission"
    if "not found" in low or "missing" in low or "no module" in low:
        return "missing_tool"
    if "element" in low or "selector" in low or "ground" in low:
        return "grounding_miss"
    if "network" in low or "connection" in low or "http" in low:
        return "network"
    return "bad_output"


def suggest_alternate_strategy(node: PlanNode, error_kind: str) -> str:
    if node.modality.value == "browser" and error_kind == "grounding_miss":
        return "Switch from DOM selector lookup to GUI Set-of-Mark visual grounding click."
    if node.modality.value == "code" and error_kind == "permission":
        return "Retry using a read-only non-admin inspection command."
    if error_kind == "network":
        return "Switch to local offline fallback or cached SQLite knowledge."
    if error_kind == "timeout":
        return "Retry once with extended timeout and smaller scope."
    return "Pause for user guidance and log diagnostic details to IssueTaskLogStore."


def evaluate_node_result(node: PlanNode, result: dict[str, Any], max_replans: int = 2) -> dict[str, Any]:
    """Enforce honest PlanNode lifecycle transition before any node is declared verified."""
    ok = bool(result.get("ok"))
    verified = bool(result.get("verified"))
    simulated = bool(result.get("simulated"))
    err = str(result.get("error") or "")

    node.evidence = dict(result.get("evidence") or {})
    if simulated:
        node.action_status = ActionLifecycleStatus.SIMULATED
        node.status = "completed"
        return {"retry": False, "status": "simulated", "reason": "Dry-run simulation"}

    if ok and verified:
        node.action_status = ActionLifecycleStatus.COMPLETED_VERIFIED
        node.status = "completed"
        return {"retry": False, "status": "completed_verified"}

    if ok and not verified:
        node.action_status = ActionLifecycleStatus.COMPLETED_UNVERIFIED
        node.status = "completed"
        return {"retry": False, "status": "completed_unverified", "reason": err or "Action ran but post-state could not be verified."}

    err_kind = classify_error(err)
    retries_used = len(node.attempt_history)
    node.attempt_history.append({"error_kind": err_kind, "error": err[:240]})
    if retries_used < min(max_replans, node.max_retries):
        alt = suggest_alternate_strategy(node, err_kind)
        node.replan_reason = alt
        node.fallback_strategy = alt
        node.action_status = ActionLifecycleStatus.ATTEMPTED
        return {"retry": True, "error_kind": err_kind, "alternate_strategy": alt}

    node.action_status = ActionLifecycleStatus.FAILED
    node.status = "failed"
    return {"retry": False, "error_kind": err_kind, "status": "failed", "reason": err}
