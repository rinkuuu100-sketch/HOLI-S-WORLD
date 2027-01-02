"""SubAgentCoordinator — bounded concurrent DAG execution with exclusive desktop cursor lock for GUI steps."""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from holi.core.models import ModalityLayer, PlanNode


class SubAgentCoordinator:
    """Runs independent DAG nodes concurrently (max 3) while serializing GUI/mouse actions safely."""

    def __init__(self, max_concurrent: int = 3) -> None:
        self._sem = asyncio.Semaphore(max(1, min(6, max_concurrent)))
        self._desktop_lock = asyncio.Lock()

    async def execute_batch(
        self,
        nodes: list[PlanNode],
        runner: Callable[[PlanNode], Awaitable[dict[str, Any]]],
    ) -> dict[str, dict[str, Any]]:
        results: dict[str, dict[str, Any]] = {}

        async def _run_one(node: PlanNode) -> None:
            async with self._sem:
                needs_gui = node.modality in {ModalityLayer.GUI_SOM, ModalityLayer.GUI_UIA}
                if needs_gui:
                    async with self._desktop_lock:
                        results[node.id] = await runner(node)
                else:
                    results[node.id] = await runner(node)

        await asyncio.gather(*[_run_one(n) for n in sorted(nodes, key=lambda x: x.priority, reverse=True)])
        return results
