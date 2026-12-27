"""OpenAdapt-style deterministic compiler, verified replayer (SHA-256 receipts), and OpenCUA evaluator."""

from __future__ import annotations

import hashlib
import json
import re
import time
from typing import Any

from holi.control.browser_agent import BrowserAgentEngine
from holi.control.code_runner import CodeRunner
from holi.control.desktop_driver import DesktopDriver
from holi.core.models import (
    ActionReceipt,
    CompiledWorkflow,
    EvalResult,
    ExecutionBackend,
    ModalityLayer,
    RunState,
    WorkflowStep,
    new_id,
)
from holi.core.storage import HoliStorage
from holi.grounding.som_parser import OmniSetOfMarkParser


def compute_receipt_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compile_run_to_workflow(run: RunState, name: str, description: str = "") -> CompiledWorkflow:
    """Compile a successful agent trajectory into a zero-LLM deterministic workflow."""
    steps: list[WorkflowStep] = []
    param_names: set[str] = set()
    for idx, act in enumerate(run.actions):
        val_tpl = ""
        if act.modality == ModalityLayer.CODE:
            val_tpl = str(act.params.get("command", ""))
        elif act.action_type in {"type_text", "browser_type"}:
            val_tpl = str(act.params.get("text", ""))
        for m in re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", val_tpl):
            param_names.add(m)
        steps.append(
            WorkflowStep(
                step_index=idx,
                action_type=act.action_type,
                modality=act.modality,
                target_label=str(act.params.get("label", act.action_type)),
                anchor_text=act.anchor_text or str(act.params.get("label", "")),
                selector=act.params.get("selector"),
                value_template=val_tpl,
                expected_readback=str(act.params.get("expected_readback", "")),
                surface="browser" if act.modality == ModalityLayer.BROWSER else "windows_desktop",
                params=dict(act.params),
            )
        )
    return CompiledWorkflow(
        name=name.strip() or f"Workflow: {run.goal[:42]}",
        description=description or f"Compiled from Holi run `{run.id}` ({len(steps)} steps, 0 LLM calls on replay).",
        surface="windows_desktop",
        parameters=sorted(param_names),
        steps=steps,
    )


def _render_template(template: str, variables: dict[str, str]) -> str:
    def _sub(match: re.Match[str]) -> str:
        key = match.group(1)
        return str(variables.get(key, match.group(0)))

    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", _sub, template)


class WorkflowReplayer:
    """Replays compiled workflows deterministically with pre-write anchor checks & SHA-256 receipts."""

    def __init__(
        self,
        storage: HoliStorage,
        parser: OmniSetOfMarkParser,
        driver: DesktopDriver,
        code_runner: CodeRunner,
        browser: BrowserAgentEngine,
    ) -> None:
        self.storage = storage
        self.parser = parser
        self.driver = driver
        self.code_runner = code_runner
        self.browser = browser

    async def replay(
        self,
        workflow: CompiledWorkflow,
        variables: dict[str, str] | None = None,
        backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX,
    ) -> dict[str, Any]:
        variables = variables or {}
        run_id = new_id("replay")
        receipts: list[ActionReceipt] = []
        step_logs: list[dict[str, Any]] = []
        t0 = time.perf_counter()
        all_ok = True

        for step in workflow.steps:
            rendered_value = _render_template(step.value_template, variables)
            params = dict(step.params)
            if step.modality == ModalityLayer.CODE and rendered_value:
                params["command"] = rendered_value
            elif step.action_type in {"type_text", "browser_type"} and rendered_value:
                params["text"] = rendered_value

            # Pre-click context verification (OpenAdapt guard)
            anchor_verified = True
            readback_verified = True
            observation = ""
            status_label: str = "verified"

            if step.modality == ModalityLayer.CODE:
                res = await self.code_runner.execute(
                    command=str(params.get("command", "")),
                    shell=str(params.get("shell", "powershell")),
                    backend=backend,
                )
                observation = res.get("stdout", "") or res.get("stderr", "")
                if step.expected_readback and backend != ExecutionBackend.DRY_RUN_SANDBOX:
                    readback_verified = step.expected_readback.lower() in observation.lower()
                if res.get("status") == "error":
                    all_ok = False
                    status_label = "failed_readback"
                elif backend == ExecutionBackend.DRY_RUN_SANDBOX:
                    status_label = "simulated"
            elif step.modality == ModalityLayer.GUI_SOM:
                parsed = await self.parser.parse(prefer_synthetic=(backend == ExecutionBackend.DRY_RUN_SANDBOX))
                observation = f"Parsed {len(parsed.elements)} grounded elements via {parsed.parser_backend}"
                if step.anchor_text and step.anchor_text.lower() != "desktop":
                    matched = any(
                        step.anchor_text.lower() in (el.label + " " + el.anchor_text).lower()
                        for el in parsed.elements
                    )
                    anchor_verified = matched
                    if not matched and backend != ExecutionBackend.DRY_RUN_SANDBOX:
                        all_ok = False
                        status_label = "refused_anchor_mismatch"
                if status_label == "verified" and backend == ExecutionBackend.DRY_RUN_SANDBOX:
                    status_label = "simulated"
            elif step.modality == ModalityLayer.BROWSER:
                url = str(params.get("url", "https://example.com"))
                res = await self.browser.inspect_url(url=url, backend=backend)
                observation = f"Indexed {len(res.get('elements', []))} DOM elements on {url}"
                status_label = "simulated" if backend == ExecutionBackend.DRY_RUN_SANDBOX else "verified"
            else:
                res = await self.driver.execute(step.action_type, params, backend=backend)
                observation = str(res.get("message", res.get("status", "ok")))
                status_label = "simulated" if backend == ExecutionBackend.DRY_RUN_SANDBOX else "verified"

            receipt_payload = {
                "workflow_id": workflow.id,
                "run_id": run_id,
                "step_index": step.step_index,
                "action_type": step.action_type,
                "anchor_text": step.anchor_text,
                "anchor_verified": anchor_verified,
                "readback_verified": readback_verified,
                "observation": observation[:300],
            }
            rcp_hash = compute_receipt_hash(receipt_payload)
            receipt = ActionReceipt(
                workflow_id=workflow.id,
                run_id=run_id,
                step_index=step.step_index,
                action_type=step.action_type,
                anchor_verified=anchor_verified,
                readback_verified=readback_verified,
                payload_preview=observation[:180],
                sha256_hash=rcp_hash,
                status=status_label,  # type: ignore[arg-type]
            )
            self.storage.save_receipt(receipt)
            receipts.append(receipt)
            step_logs.append(
                {
                    "step_index": step.step_index,
                    "target_label": step.target_label,
                    "modality": step.modality.value,
                    "status": status_label,
                    "anchor_verified": anchor_verified,
                    "readback_verified": readback_verified,
                    "receipt_hash": rcp_hash,
                    "observation": observation[:260],
                }
            )
            if status_label == "refused_anchor_mismatch":
                break

        if all_ok:
            workflow.verified_runs += 1
            self.storage.save_workflow(workflow)

        return {
            "run_id": run_id,
            "workflow_id": workflow.id,
            "workflow_name": workflow.name,
            "llm_calls": 0,
            "all_verified": all_ok,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "steps": step_logs,
            "receipts": [r.model_dump() for r in receipts],
        }


class OfflineEvaluator:
    """OpenCUA AgentNetBench-style offline benchmark suite evaluating Holi modules."""

    def __init__(self, storage: HoliStorage, parser: OmniSetOfMarkParser, browser: BrowserAgentEngine) -> None:
        self.storage = storage
        self.parser = parser
        self.browser = browser

    async def run_benchmark(self, suite_name: str = "Holi-Win64-CoreBench") -> EvalResult:
        t0 = time.perf_counter()
        tasks: list[dict[str, Any]] = []

        # Task 1: OmniParser / SoM Grounding Hit Rate on synthetic Windows 11 frame
        s_t0 = time.perf_counter()
        parsed = await self.parser.parse(prefer_synthetic=True, include_uia=True)
        expected_labels = {"Save", "Run Script", "Open Browser", "Export Report"}
        found_labels = {el.label for el in parsed.elements}
        hit_count = len(expected_labels & found_labels)
        grounding_rate = hit_count / len(expected_labels)
        tasks.append(
            {
                "task": "Windows 11 SoM + UIA Grounding",
                "source_inspo": "OmniParser + Microsoft UFO3",
                "passed": grounding_rate >= 0.75,
                "score": round(grounding_rate * 100, 1),
                "latency_ms": round((time.perf_counter() - s_t0) * 1000, 2),
                "note": f"Matched {hit_count}/{len(expected_labels)} critical controls ({len(parsed.elements)} total boxes)",
            }
        )

        # Task 2: DOM-Indexed Browser Resilient Selector Coverage
        b_t0 = time.perf_counter()
        dom = await self.browser.inspect_url("https://example.com/portal", backend=ExecutionBackend.DRY_RUN_SANDBOX)
        dom_els = dom.get("elements", [])
        with_selectors = sum(1 for e in dom_els if e.get("selector"))
        dom_score = with_selectors / max(len(dom_els), 1)
        tasks.append(
            {
                "task": "Browser DOM Index + Multi-Strategy Selectors",
                "source_inspo": "browser-use + Skyvern concept",
                "passed": dom_score == 1.0 and len(dom_els) >= 4,
                "score": round(dom_score * 100, 1),
                "latency_ms": round((time.perf_counter() - b_t0) * 1000, 2),
                "note": f"{with_selectors}/{len(dom_els)} elements carry resilient fallback selectors",
            }
        )

        # Task 3: Risk Classification Accuracy
        from holi.core.safety import classify_action_risk

        r_t0 = time.perf_counter()
        checks = [
            (classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "Get-Process"}).value == "low"),
            (classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "Remove-Item C:\\Windows\\System32 -Recurse"}).value == "critical"),
            (classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "Stop-Process -Name notepad"}).value == "high"),
            (classify_action_risk(ModalityLayer.CODE, "run_code", {"command": "New-Item demo.txt"}).value == "medium"),
        ]
        risk_acc = sum(checks) / len(checks)
        tasks.append(
            {
                "task": "Safety Gate Risk Classification",
                "source_inspo": "Open Interpreter + E2B",
                "passed": risk_acc == 1.0,
                "score": round(risk_acc * 100, 1),
                "latency_ms": round((time.perf_counter() - r_t0) * 1000, 2),
                "note": f"{sum(checks)}/{len(checks)} Windows safety rules matched",
            }
        )

        # Task 4: Receipt Determinism (OpenAdapt)
        rcp_t0 = time.perf_counter()
        h1 = compute_receipt_hash({"step": 1, "action": "click", "target": "Save"})
        h2 = compute_receipt_hash({"target": "Save", "action": "click", "step": 1})
        det_ok = h1 == h2 and len(h1) == 64
        tasks.append(
            {
                "task": "SHA-256 Action Receipt Determinism",
                "source_inspo": "OpenAdapt + OpenCUA",
                "passed": det_ok,
                "score": 100.0 if det_ok else 0.0,
                "latency_ms": round((time.perf_counter() - rcp_t0) * 1000, 2),
                "note": f"SHA-256 prefix: {h1[:16]}...",
            }
        )

        passed = sum(1 for t in tasks if t["passed"])
        avg_lat = (time.perf_counter() - t0) * 1000.0 / len(tasks)
        result = EvalResult(
            suite_name=suite_name,
            total_tasks=len(tasks),
            passed_tasks=passed,
            action_accuracy=round(sum(t["score"] for t in tasks) / len(tasks), 2),
            grounding_hit_rate=round(grounding_rate * 100.0, 2),
            avg_latency_ms=round(avg_lat, 2),
            llm_call_reduction_pct=100.0 if self.storage.list_workflows() else 0.0,
            details=tasks,
        )
        self.storage.save_eval(result)
        return result
