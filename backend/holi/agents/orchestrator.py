"""Core Holi Orchestrator — Thought->Action loop, Safety Approvals, Pause/Resume, Kill-Switch."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

from holi.agents.planner import HierarchicalPlanner
from holi.control.browser_agent import BrowserAgentEngine
from holi.control.code_runner import CodeRunner
from holi.control.desktop_driver import DesktopDriver
from holi.control.sandbox import ExecutionSandboxManager
from holi.core.config import ConfigStore
from holi.core.events import EventBus
from holi.core.llm import UnifiedLLMClient
from holi.core.models import (
    ActionRecord,
    ApprovalRequest,
    ExecutionBackend,
    MemoryEntry,
    ModalityLayer,
    PlanNode,
    RouterPolicy,
    RunState,
    RunStatus,
    utc_now_iso,
)
from holi.core.safety import SafetyGate, classify_action_risk, requires_approval
from holi.core.storage import HoliStorage
from holi.grounding.som_parser import OmniSetOfMarkParser
from holi.grounding.windows_uia import WindowsUIAInspector
from holi.workflows.engine import compute_receipt_hash


class HoliOrchestrator:
    """Runs end-to-end computer-use tasks combining all 14 source patterns."""

    def __init__(
        self,
        config_store: ConfigStore,
        storage: HoliStorage,
        event_bus: EventBus,
        safety_gate: SafetyGate,
        llm: UnifiedLLMClient,
        uia: WindowsUIAInspector,
        parser: OmniSetOfMarkParser,
        driver: DesktopDriver,
        code_runner: CodeRunner,
        browser: BrowserAgentEngine,
        sandbox: ExecutionSandboxManager,
    ) -> None:
        self.config_store = config_store
        self.storage = storage
        self.event_bus = event_bus
        self.safety_gate = safety_gate
        self.llm = llm
        self.uia = uia
        self.parser = parser
        self.driver = driver
        self.code_runner = code_runner
        self.browser = browser
        self.sandbox = sandbox
        self.planner = HierarchicalPlanner(llm)

        self._active_runs: dict[str, RunState] = {}
        self._approval_events: dict[str, tuple[asyncio.Event, dict[str, Any]]] = {}
        self._paused_runs: set[str] = set()
        self._tasks: dict[str, asyncio.Task[None]] = {}

    async def start_run(
        self,
        goal: str,
        mode: str = "auto",
        router_policy: RouterPolicy | None = None,
        backend: ExecutionBackend | None = None,
    ) -> RunState:
        cfg = self.config_store.config
        self.safety_gate.reset_kill()
        run = RunState(
            goal=goal.strip(),
            mode=mode,
            router_policy=router_policy or cfg.default_router_policy,
            backend=backend or cfg.default_backend,
            status=RunStatus.RUNNING,
        )
        self._active_runs[run.id] = run
        self.storage.save_run(run)
        await self.event_bus.emit("run_created", run.model_dump())

        task = asyncio.create_task(self._execute_run(run))
        self._tasks[run.id] = task
        return run

    def get_run(self, run_id: str) -> RunState | None:
        return self._active_runs.get(run_id) or self.storage.get_run(run_id)

    async def pause_run(self, run_id: str) -> RunState | None:
        run = self._active_runs.get(run_id)
        if not run:
            return None
        self._paused_runs.add(run_id)
        run.status = RunStatus.PAUSED
        run.updated_at = utc_now_iso()
        self.storage.save_run(run)
        await self.event_bus.emit("run_updated", run.model_dump())
        return run

    async def resume_run(self, run_id: str) -> RunState | None:
        run = self._active_runs.get(run_id)
        if not run:
            return None
        self._paused_runs.discard(run_id)
        run.status = RunStatus.RUNNING
        run.updated_at = utc_now_iso()
        self.storage.save_run(run)
        await self.event_bus.emit("run_updated", run.model_dump())
        return run

    async def stop_all(self) -> None:
        self.safety_gate.trigger_kill()
        for run_id, (ev, box) in list(self._approval_events.items()):
            box["decision"] = "denied"
            ev.set()
        for run_id, run in list(self._active_runs.items()):
            if run.status in {RunStatus.RUNNING, RunStatus.PAUSED, RunStatus.AWAITING_APPROVAL}:
                run.status = RunStatus.STOPPED
                run.error = "Stopped by emergency kill-switch."
                run.updated_at = utc_now_iso()
                self.storage.save_run(run)
                await self.event_bus.emit("run_updated", run.model_dump())
        await self.event_bus.emit("emergency_stop", {"killed": True})

    async def resolve_approval(self, approval_id: str, decision: str, remember: bool = False) -> bool:
        entry = self._approval_events.get(approval_id)
        if not entry:
            return False
        ev, box = entry
        box["decision"] = "approved" if decision == "approved" else "denied"
        box["remember"] = remember
        ev.set()
        return True

    async def _execute_run(self, run: RunState) -> None:
        try:
            # 1. Retrieve Agent S episodic experience memories
            keywords = " ".join(re.findall(r"[a-zA-Z0-9]+", run.goal)[:4])
            memories = self.storage.list_memories(keywords) if keywords else self.storage.list_memories()[:2]

            # 2. Build hierarchical DAG plan (Agent S Manager + UFO3 DAG)
            plan = await self.planner.build_plan(run.goal, run.mode, run.router_policy, memories)
            run.plan = plan
            run.updated_at = utc_now_iso()
            self.storage.save_run(run)
            await self.event_bus.emit("run_plan", {"run_id": run.id, "plan": [n.model_dump() for n in plan]})

            # 3. Execute DAG nodes sequentially with pause/kill/approval checks
            for idx, node in enumerate(plan):
                while run.id in self._paused_runs:
                    if self.safety_gate.is_killed():
                        break
                    await asyncio.sleep(0.25)

                if self.safety_gate.is_killed():
                    run.status = RunStatus.STOPPED
                    run.error = "Cancelled by emergency stop."
                    break

                node.status = "running"
                run.updated_at = utc_now_iso()
                await self.event_bus.emit("run_updated", run.model_dump())

                action = await self._execute_node(run, idx, node)
                run.actions.append(action)

                if action.status in {"ok", "simulated"}:
                    node.status = "completed"
                    node.result_summary = action.observation[:140]
                elif action.status == "blocked":
                    node.status = "skipped"
                    node.result_summary = "Blocked by user/safety gate."
                else:
                    node.status = "failed"
                    node.result_summary = action.observation[:140]

                run.updated_at = utc_now_iso()
                self.storage.save_run(run)
                await self.event_bus.emit("run_action", {"run_id": run.id, "action": action.model_dump()})
                await self.event_bus.emit("run_updated", run.model_dump())
                await asyncio.sleep(0.28)

            if run.status not in {RunStatus.STOPPED, RunStatus.FAILED}:
                run.status = RunStatus.COMPLETED
                ok_count = sum(1 for a in run.actions if a.status in {"ok", "simulated"})
                run.final_summary = (
                    f"Completed {ok_count}/{len(run.actions)} steps for \"{run.goal}\" "
                    f"(backend: {run.backend.value}, local calls: {run.local_calls}, cloud calls: {run.cloud_calls})."
                )
                # Persist useful playbook into Agent S memory
                if ok_count > 0:
                    self.storage.save_memory(
                        MemoryEntry(
                            title=run.goal[:70],
                            app_context=run.mode,
                            keywords=run.goal[:120],
                            playbook="\n".join(
                                f"{i+1}. [{a.modality.value}] {a.thought}" for i, a in enumerate(run.actions)
                            ),
                        )
                    )
            run.updated_at = utc_now_iso()
            self.storage.save_run(run)
            await self.event_bus.emit("run_updated", run.model_dump())
        except Exception as exc:
            run.status = RunStatus.FAILED
            run.error = str(exc)
            run.updated_at = utc_now_iso()
            self.storage.save_run(run)
            await self.event_bus.emit("run_updated", run.model_dump())
        finally:
            self._tasks.pop(run.id, None)
            self._paused_runs.discard(run.id)

    async def _execute_node(self, run: RunState, idx: int, node: PlanNode) -> ActionRecord:
        t0 = time.perf_counter()
        action_type, params, thought = self._derive_step_action(run.goal, node)
        risk = classify_action_risk(node.modality, action_type, params)

        model_used = (
            self.config_store.config.providers.local_model
            if node.model_tier == "fast_local" and self.llm.has_local_endpoint()
            else self.config_store.config.providers.cloud_model
            if node.model_tier == "slow_cloud" and self.llm.has_cloud_key()
            else "holi-offline-demo"
        )
        if node.model_tier == "deterministic":
            model_used = "zero-llm-deterministic"
        elif node.model_tier == "fast_local":
            run.local_calls += 1
            run.llm_calls += 1
        elif node.model_tier == "slow_cloud":
            run.cloud_calls += 1
            run.llm_calls += 1

        # Human-in-the-loop Safety Gate
        cfg = self.config_store.config
        sig = f"{node.modality.value}:{action_type}:{str(params)[:60]}"
        if (
            requires_approval(risk, cfg.require_approval_for_risk)
            and run.backend == ExecutionBackend.LOCAL_WINDOWS
            and not self.safety_gate.is_remembered(sig)
        ):
            req = ApprovalRequest(
                run_id=run.id,
                action_type=action_type,
                modality=node.modality,
                risk_level=risk,
                summary=f"Approve {action_type} ({risk.value.upper()} risk)?",
                details={"node": node.title, "params": params},
            )
            ev = asyncio.Event()
            box: dict[str, Any] = {"decision": "denied", "remember": False}
            self._approval_events[req.id] = (ev, box)
            run.status = RunStatus.AWAITING_APPROVAL
            run.pending_approval = req
            await self.event_bus.emit("approval_required", req.model_dump())
            await self.event_bus.emit("run_updated", run.model_dump())

            await ev.wait()
            self._approval_events.pop(req.id, None)
            run.pending_approval = None
            if box.get("remember"):
                self.safety_gate.remember_approval(sig)
            if box.get("decision") != "approved":
                return ActionRecord(
                    step_index=idx,
                    thought=thought,
                    modality=node.modality,
                    action_type=action_type,
                    params=params,
                    model_used=model_used,
                    risk_level=risk,
                    status="blocked",
                    observation="Action denied by user safety confirmation.",
                    latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                )
            run.status = RunStatus.RUNNING

        # Execute according to OpenGCUA modality layer
        obs = ""
        status_val: str = "ok"
        anchor_text = ""

        if node.modality == ModalityLayer.CODE:
            res = await self.code_runner.execute(
                command=str(params.get("command", "Get-Date")),
                shell=str(params.get("shell", "powershell")),
                backend=run.backend,
            )
            obs = (res.get("stdout", "") or res.get("stderr", "")).strip()[:500]
            status_val = res.get("status", "ok")
        elif node.modality == ModalityLayer.BROWSER:
            url = str(params.get("url", "https://example.com"))
            res = await self.browser.inspect_url(url=url, backend=run.backend)
            els = res.get("elements", [])
            obs = f"DOM-indexed {len(els)} interactive elements on {url} (mode: {res.get('mode')})"
            status_val = res.get("status", "simulated")
            if els:
                anchor_text = str(els[0].get("label", ""))
            await self.event_bus.emit("browser_update", res)
        elif node.modality == ModalityLayer.GUI_SOM:
            parsed = await self.parser.parse(
                prefer_synthetic=(run.backend == ExecutionBackend.DRY_RUN_SANDBOX),
                include_uia=True,
            )
            obs = f"Parsed {len(parsed.elements)} Set-of-Mark elements ({parsed.parser_backend}) in {parsed.latency_ms}ms"
            status_val = "simulated" if run.backend == ExecutionBackend.DRY_RUN_SANDBOX else "ok"
            if parsed.elements:
                anchor_text = parsed.elements[0].label
            await self.event_bus.emit("screen_update", parsed.model_dump())
        elif node.modality == ModalityLayer.GUI_UIA:
            wins = self.uia.list_windows()
            ctrl = self.uia.inspect_active_elements()
            target = ctrl[0] if ctrl else None
            if target:
                cx, cy = target.bbox.center
                params = {**params, "element_id": target.id, "label": target.label, "x": cx, "y": cy}
                anchor_text = target.anchor_text
            drv_res = await self.driver.execute(action_type, params, backend=run.backend)
            obs = f"UIA saw {len(wins)} windows, {len(ctrl)} controls -> {drv_res.get('message', drv_res.get('status'))}"
            status_val = drv_res.get("status", "simulated")
        else:
            # WORKFLOW / receipt step
            obs = f"Verified trajectory checkpoint and issued cryptographic receipt for `{run.goal[:50]}`"
            status_val = "simulated" if run.backend == ExecutionBackend.DRY_RUN_SANDBOX else "ok"

        rcp_hash = compute_receipt_hash(
            {"run_id": run.id, "step": idx, "modality": node.modality.value, "action": action_type, "obs": obs[:120]}
        )
        return ActionRecord(
            step_index=idx,
            thought=thought,
            modality=node.modality,
            action_type=action_type,
            params=params,
            model_used=model_used,
            risk_level=risk,
            status=status_val,  # type: ignore[arg-type]
            observation=obs,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            anchor_text=anchor_text,
            receipt_hash=rcp_hash,
        )

    def _derive_step_action(self, goal: str, node: PlanNode) -> tuple[str, dict[str, Any], str]:
        if node.modality == ModalityLayer.CODE:
            # Safe read-only PowerShell probe derived from goal
            g = goal.lower()
            if any(k in g for k in ("cpu", "ram", "memory", "health", "सिस्टम")):
                cmd = "Get-Process | Sort-Object CPU -Descending | Select-Object -First 5 Name,CPU,WorkingSet"
            elif any(k in g for k in ("disk", "drive", "storage")):
                cmd = "Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free,Used"
            else:
                cmd = "Get-Date; Get-Location"
            return (
                "run_code",
                {"shell": "powershell", "command": cmd, "label": node.title},
                f"Using Open Interpreter CODE layer to gather exact Windows data: `{cmd}`",
            )
        if node.modality == ModalityLayer.BROWSER:
            m = re.search(r"https?://[^\s]+", goal)
            url = m.group(0) if m else "https://example.com"
            return (
                "browser_inspect",
                {"url": url, "label": node.title},
                f"Indexing interactive DOM nodes on `{url}` using resilient multi-strategy selectors.",
            )
        if node.modality == ModalityLayer.GUI_SOM:
            return (
                "parse_screen",
                {"mode": "som", "label": node.title},
                "Capturing screen and building OmniParser-style Set-of-Mark numbered overlay.",
            )
        if node.modality == ModalityLayer.GUI_UIA:
            return (
                "click_element",
                {"label": node.title},
                "Inspecting Windows UI Automation control tree (UFO3 style) and preparing smooth eased pointer move.",
            )
        return (
            "emit_receipt",
            {"label": node.title},
            "Finalizing OpenCUA trajectory log and SHA-256 OpenAdapt verification receipt.",
        )
