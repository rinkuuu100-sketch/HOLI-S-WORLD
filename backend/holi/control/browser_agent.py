"""
DOM-Indexed Browser Agent (browser-use pattern) + Resilient Multi-Strategy
Navigation & Extraction (clean-room architectural inspiration; zero AGPL code).
"""

from __future__ import annotations

import time
from typing import Any

from holi.core.models import ExecutionBackend, GroundedElement
from holi.grounding.capture import make_bbox


class BrowserAgentEngine:
    """Inspects web pages as indexed DOM elements with resilient selector fallbacks."""

    def __init__(self) -> None:
        self._playwright_available = False
        try:
            import playwright  # noqa: F401

            self._playwright_available = True
        except Exception:
            self._playwright_available = False

    async def inspect_url(
        self,
        url: str,
        backend: ExecutionBackend = ExecutionBackend.DRY_RUN_SANDBOX,
    ) -> dict[str, Any]:
        """Return DOM-indexed interactive elements + multi-strategy locator hints."""
        t0 = time.perf_counter()
        if backend == ExecutionBackend.DRY_RUN_SANDBOX or not self._playwright_available:
            return self._simulated_inspection(url, t0, live_available=self._playwright_available)

        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page(viewport={"width": 1280, "height": 720})
                await page.goto(url, wait_until="domcontentloaded", timeout=20000)
                title = await page.title()
                raw_items = await page.evaluate(
                    """() => {
                        const selectors = 'a, button, input, textarea, select, [role="button"], [role="link"]';
                        const nodes = Array.from(document.querySelectorAll(selectors)).slice(0, 45);
                        return nodes.map((el, i) => {
                            const r = el.getBoundingClientRect();
                            const label = (
                                el.getAttribute('aria-label') ||
                                el.innerText ||
                                el.getAttribute('placeholder') ||
                                el.getAttribute('name') ||
                                el.tagName
                            ).trim().slice(0, 80);
                            return {
                                id: i + 1,
                                tag: el.tagName.toLowerCase(),
                                role: el.getAttribute('role') || el.tagName.toLowerCase(),
                                label,
                                name: el.getAttribute('name') || '',
                                placeholder: el.getAttribute('placeholder') || '',
                                href: el.getAttribute('href') || '',
                                x: Math.round(r.x),
                                y: Math.round(r.y),
                                w: Math.round(r.width),
                                h: Math.round(r.height),
                            };
                        }).filter(it => it.w > 4 && it.h > 4);
                    }"""
                )
                await browser.close()

            elements = [
                GroundedElement(
                    id=item["id"],
                    label=item["label"] or item["tag"],
                    role=item["role"],
                    source="dom",
                    bbox=make_bbox(item["x"], item["y"], item["w"], item["h"], 1280, 720),
                    confidence=0.98,
                    interactable=True,
                    anchor_text=item["label"],
                    selector=self._build_resilient_selector(item),
                )
                for item in raw_items
            ]
            return {
                "status": "ok",
                "mode": "playwright_live",
                "url": url,
                "title": title,
                "elements": [e.model_dump() for e in elements],
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "retry_policy": ["aria_role", "label_text", "css_name", "visual_som_fallback"],
            }
        except Exception as exc:
            sim = self._simulated_inspection(url, t0, live_available=self._playwright_available)
            sim["warning"] = f"Live Playwright failed ({exc}); returned resilient preview."
            return sim

    def _build_resilient_selector(self, item: dict[str, Any]) -> str:
        """Build multi-strategy selector chain (role -> label -> name -> tag)."""
        strategies = []
        if item.get("label"):
            strategies.append(f'role={item["role"]}[name="{item["label"][:40]}"]')
        if item.get("name"):
            strategies.append(f'{item["tag"]}[name="{item["name"]}"]')
        if item.get("placeholder"):
            strategies.append(f'[placeholder="{item["placeholder"][:40]}"]')
        return " || ".join(strategies) if strategies else item["tag"]

    def _simulated_inspection(self, url: str, t0: float, live_available: bool) -> dict[str, Any]:
        demo_nodes = [
            (1, "input", "textbox", "Search query or task", "q", 220, 120, 560, 44),
            (2, "button", "button", "Search", "", 796, 120, 120, 44),
            (3, "a", "link", "Documentation", "", 220, 210, 180, 34),
            (4, "a", "link", "Downloads (Windows x64)", "", 420, 210, 230, 34),
            (5, "input", "textbox", "Work Email", "email", 220, 300, 340, 42),
            (6, "button", "button", "Submit Form", "", 220, 360, 160, 42),
        ]
        elements = [
            GroundedElement(
                id=eid,
                label=lbl,
                role=role,
                source="dom",
                bbox=make_bbox(x, y, w, h, 1280, 720),
                confidence=0.99,
                interactable=True,
                anchor_text=lbl,
                selector=f'role={role}[name="{lbl}"] || {tag}[name="{name or lbl.lower().replace(" ", "_")}"]',
            )
            for eid, tag, role, lbl, name, x, y, w, h in demo_nodes
        ]
        return {
            "status": "simulated",
            "mode": "dom_index_preview",
            "playwright_installed": live_available,
            "url": url,
            "title": f"Preview — {url}",
            "elements": [e.model_dump() for e in elements],
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "retry_policy": ["aria_role", "label_text", "css_name", "visual_som_fallback"],
        }
