"""Microsoft UFO (UFO3)-inspired Windows UI Automation (UIA) inspector."""

from __future__ import annotations

import sys
from typing import Any

from holi.core.models import GroundedElement
from holi.grounding.capture import make_bbox


class WindowsUIAInspector:
    """Inspects live Windows 10/11 windows & UIA controls via pywinauto when on Windows."""

    def __init__(self) -> None:
        self.available = False
        if sys.platform == "win32":
            try:
                import pywinauto  # noqa: F401

                self.available = True
            except Exception:
                self.available = False

    def list_windows(self) -> list[dict[str, Any]]:
        """List visible top-level windows (HostAgent window selection)."""
        if self.available:
            try:
                from pywinauto import Desktop

                wins = []
                for idx, w in enumerate(Desktop(backend="uia").windows()[:25]):
                    title = (w.window_text() or "").strip()
                    if not title:
                        continue
                    rect = w.rectangle()
                    wins.append(
                        {
                            "id": idx + 1,
                            "title": title,
                            "class_name": w.class_name(),
                            "rect": {
                                "x": rect.left,
                                "y": rect.top,
                                "width": max(0, rect.width()),
                                "height": max(0, rect.height()),
                            },
                            "source": "windows_uia",
                        }
                    )
                if wins:
                    return wins
            except Exception:
                pass

        return [
            {
                "id": 1,
                "title": "Holi Sandbox - Windows 11 x64 Workspace",
                "class_name": "HoliWindow",
                "rect": {"x": 210, "y": 74, "width": 860, "height": 520},
                "source": "simulated_uia",
            },
            {
                "id": 2,
                "title": "Microsoft Edge",
                "class_name": "Chrome_WidgetWin_1",
                "rect": {"x": 120, "y": 60, "width": 1024, "height": 640},
                "source": "simulated_uia",
            },
        ]

    def inspect_active_elements(
        self, screen_w: int = 1280, screen_h: int = 720, max_elements: int = 40
    ) -> list[GroundedElement]:
        """Extract interactable UIA controls with exact Win32 bounding boxes."""
        if self.available:
            try:
                from pywinauto import Desktop

                desktop = Desktop(backend="uia")
                active = desktop.get_active()
                if active is not None:
                    elements: list[GroundedElement] = []
                    eid = 1
                    for ctrl in active.descendants():
                        if eid > max_elements:
                            break
                        try:
                            ctrl_type = ctrl.element_info.control_type or "Control"
                            if ctrl_type not in {
                                "Button",
                                "Edit",
                                "MenuItem",
                                "TabItem",
                                "Hyperlink",
                                "ComboBox",
                                "CheckBox",
                                "ListItem",
                            }:
                                continue
                            rect = ctrl.rectangle()
                            w = rect.width()
                            h = rect.height()
                            if w < 12 or h < 12:
                                continue
                            name = (ctrl.window_text() or ctrl.element_info.name or ctrl_type).strip()
                            elements.append(
                                GroundedElement(
                                    id=eid,
                                    label=name[:80],
                                    role=ctrl_type.lower(),
                                    source="uia",
                                    bbox=make_bbox(rect.left, rect.top, w, h, screen_w, screen_h),
                                    confidence=0.99,
                                    interactable=True,
                                    anchor_text=name[:80],
                                )
                            )
                            eid += 1
                        except Exception:
                            continue
                    if elements:
                        return elements
            except Exception:
                pass

        # Deterministic synthetic UIA tree matching the sandbox frame for non-Windows/dry-run testing
        sim_controls = [
            (234, 138, 108, 36, "File", "menuitem"),
            (354, 138, 108, 36, "Save", "button"),
            (474, 138, 128, 36, "Run Script", "button"),
            (614, 138, 136, 36, "Open Browser", "button"),
            (774, 138, 266, 36, "Search files or URL", "edit"),
            (256, 524, 174, 42, "Export Report", "button"),
            (450, 524, 150, 42, "Cancel", "button"),
            (500, 680, 36, 32, "Start", "button"),
        ]
        return [
            GroundedElement(
                id=i + 1,
                label=label,
                role=role,
                source="uia",
                bbox=make_bbox(x, y, w, h, screen_w, screen_h),
                confidence=0.96,
                interactable=True,
                anchor_text=label,
            )
            for i, (x, y, w, h, label, role) in enumerate(sim_controls)
        ]
