"""Agent S (S2/S3) Manager + Microsoft UFO3 DAG Task Planner."""

from __future__ import annotations

from holi.agents.router import select_modality, select_model_tier
from holi.core.llm import UnifiedLLMClient
from holi.core.models import MemoryEntry, ModalityLayer, PlanNode, RouterPolicy


class HierarchicalPlanner:
    """Decomposes a natural language Hindi/English goal into an executable DAG."""

    def __init__(self, llm: UnifiedLLMClient) -> None:
        self.llm = llm

    async def build_plan(
        self,
        goal: str,
        mode: str,
        policy: RouterPolicy,
        memories: list[MemoryEntry],
    ) -> list[PlanNode]:
        # Try cloud/local LLM planning when available and not forced offline demo
        if policy != RouterPolicy.OFFLINE_DEMO and (self.llm.has_cloud_key() or self.llm.has_local_endpoint()):
            mem_hint = "\n".join(f"- {m.title}: {m.playbook[:180]}" for m in memories[:3])
            sys_prompt = (
                "You are Holi Planner (Agent-S Manager + Microsoft UFO3 DAG). "
                "Break the user's Windows 10/11 x64 computer-use goal into 3 to 5 concise steps. "
                "Return strict JSON: {\"steps\": [{\"title\": \"...\", \"description\": \"...\", "
                "\"modality\": \"code|gui_uia|gui_som|browser|workflow\"}]}"
            )
            user_prompt = f"Goal: {goal}\nPreferred Mode: {mode}\nRelevant Playbooks:\n{mem_hint}"
            prefer_local = policy == RouterPolicy.LOCAL_FIRST
            parsed, _ = await self.llm.complete_json(sys_prompt, user_prompt, prefer_local=prefer_local)
            if parsed and isinstance(parsed.get("steps"), list) and len(parsed["steps"]) >= 1:
                nodes: list[PlanNode] = []
                for idx, raw in enumerate(parsed["steps"][:6]):
                    m_str = str(raw.get("modality", "gui_som")).lower()
                    try:
                        mod = ModalityLayer(m_str)
                    except ValueError:
                        mod = select_modality(str(raw.get("title", "")), mode)
                    tier, _ = select_model_tier(
                        mod,
                        step_complexity="complex" if idx == 0 else "simple",
                        policy=policy,
                        has_local=self.llm.has_local_endpoint(),
                        has_cloud=self.llm.has_cloud_key(),
                    )
                    nodes.append(
                        PlanNode(
                            id=f"n{idx + 1}",
                            title=str(raw.get("title", f"Step {idx + 1}"))[:70],
                            description=str(raw.get("description", goal))[:220],
                            modality=mod,
                            depends_on=[f"n{idx}"] if idx > 0 else [],
                            model_tier=tier,  # type: ignore[arg-type]
                        )
                    )
                return nodes

        # Deterministic smart DAG decomposition (works offline in Hindi & English)
        return self._heuristic_plan(goal, mode, policy)

    def _heuristic_plan(self, goal: str, mode: str, policy: RouterPolicy) -> list[PlanNode]:
        primary_mod = select_modality(goal, mode)
        has_local = self.llm.has_local_endpoint()
        has_cloud = self.llm.has_cloud_key()

        def tier_for(mod: ModalityLayer, complex_step: bool = False) -> str:
            t, _ = select_model_tier(mod, "complex" if complex_step else "simple", policy, has_local, has_cloud)
            return t

        if primary_mod == ModalityLayer.BROWSER:
            specs = [
                ("Inspect active desktop / browser window", "Capture screen context via UFO3 UIA + SoM", ModalityLayer.GUI_SOM, False),
                ("DOM-Index target webpage", "Build browser-use numeric DOM index with resilient multi-strategy selectors", ModalityLayer.BROWSER, True),
                ("Execute & verify web action", "Locate target element, type/navigate, and verify post-action anchor state", ModalityLayer.BROWSER, False),
                ("Record trajectory & summary", "Store OpenCUA trajectory & generate SHA-256 verification receipt", ModalityLayer.WORKFLOW, False),
            ]
        elif primary_mod == ModalityLayer.CODE:
            specs = [
                ("Classify command & safety check", "Open Interpreter + Safety Gate analyzes PowerShell/Python risk level", ModalityLayer.CODE, False),
                ("Run Windows PowerShell / Python probe", f"Execute safe script for goal: {goal[:90]}", ModalityLayer.CODE, True),
                ("Verify desktop state visually", "OmniParser Set-of-Mark screenshot verification", ModalityLayer.GUI_SOM, False),
                ("Compile reusable playbook", "Save OpenAdapt-ready step trace and Agent S memory note", ModalityLayer.WORKFLOW, False),
            ]
        else:
            specs = [
                ("Capture & parse screen (OmniParser SoM)", "Run hybrid Windows UIA + Set-of-Mark visual grounding", ModalityLayer.GUI_SOM, False),
                ("Select UI control & plan action", f"Route through Mixture-of-Grounding for: {goal[:90]}", ModalityLayer.GUI_UIA, True),
                ("Dispatch smooth desktop control", "Execute nut.js-style eased action via Win32 driver / Sandbox", ModalityLayer.GUI_SOM, False),
                ("Verify outcome & emit receipt", "Validate post-action screen state and record SHA-256 receipt", ModalityLayer.WORKFLOW, False),
            ]

        return [
            PlanNode(
                id=f"n{i + 1}",
                title=title,
                description=desc,
                modality=mod,
                depends_on=[f"n{i}"] if i > 0 else [],
                model_tier=tier_for(mod, is_complex),  # type: ignore[arg-type]
            )
            for i, (title, desc, mod, is_complex) in enumerate(specs)
        ]
