"""Microsoft UFO (UFO3)-inspired Windows UI Automation (UIA) inspector."""

from __future__ import annotations

import sys
from typing import Any

from holi.core.models import GroundedElement
from holi.grounding.capture import enable_windows_dpi_awareness, make_bbox

# High-value interactive control types ordered by grounding priority
_CONTROL_PRIORITY: dict[str, int] = {
    "Edit": 100,
    "ComboBox": 95,
    "Button": 92,
    "SplitButton": 90,
    "MenuItem": 88,
    "TabItem": 86,
    "Hyperlink": 84,
    "CheckBox": 80,
    "RadioButton": 80,
    "ListItem": 72,
    "TreeItem": 70,
    "DataItem": 66,
    "Slider": 64,
    "Document": 55,
    "MenuBar": 52,
}


class WindowsUIAInspector:
    """Inspects live Windows 10/11 windows & UIA controls via pywinauto when on Windows."""

    def __init__(self) -> None:
        self.available = False
        if sys.platform == "win32":
            enable_windows_dpi_awareness()
            try:
                import pywinauto  # noqa: F401

                self.available = True
            except Exception:
                self.available = False

    def list_windows(self) -> list[dict[str, Any]]:
        """List visible top-level windows (HostAgent window selection)."""
        if self.available:
            enable_windows_dpi_awareness()
            try:
                from pywinauto import Desktop

                wins = []
                for idx, w in enumerate(Desktop(backend="uia").windows()[:30]):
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
        self,
        screen_w: int = 1280,
        screen_h: int = 720,
        max_elements: int = 40,
        monitor_rect: dict[str, int] | None = None,
    ) -> list[GroundedElement]:
        """
        Extract visible, on-screen, interactable UIA controls mapped cleanly into
        monitor-local coordinates (fixes multi-monitor double-offsetting and DPI drift).
        """
        mon_left = int(monitor_rect.get("left", 0)) if monitor_rect else 0
        mon_top = int(monitor_rect.get("top", 0)) if monitor_rect else 0
        mon_w = max(1, int(monitor_rect.get("width", screen_w))) if monitor_rect else max(1, screen_w)
        mon_h = max(1, int(monitor_rect.get("height", screen_h))) if monitor_rect else max(1, screen_h)
        mon_right = mon_left + mon_w
        mon_bottom = mon_top + mon_h

        if self.available:
            enable_windows_dpi_awareness()
            try:
                from pywinauto import Desktop

                desktop = Desktop(backend="uia")
                active = desktop.get_active()
                if active is not None:
                    scored: list[tuple[int, GroundedElement]] = []
                    seen_boxes: list[tuple[int, int, int, int, str]] = []
                    scanned = 0
                    # Scan broadly (up to 450 descendants) so deep buttons/search bars/menus are never missed
                    for ctrl in active.descendants():
                        scanned += 1
                        if scanned > 450:
                            break
                        try:
                            info = ctrl.element_info
                            ctrl_type = info.control_type or ""
                            priority = _CONTROL_PRIORITY.get(ctrl_type, 0)
                            if priority == 0:
                                continue

                            # Skip hidden or disabled controls when properties are exposed
                            try:
                                if not ctrl.is_visible():
                                    continue
                            except Exception:
                                pass
                            try:
                                if not ctrl.is_enabled():
                                    continue
                            except Exception:
                                pass

                            rect = ctrl.rectangle()
                            w = rect.width()
                            h = rect.height()
                            if w < 10 or h < 10:
                                continue
                            # Skip giant full-window containers that swallow actual controls
                            if w > mon_w * 0.94 and h > mon_h * 0.90:
                                continue
                            # Skip completely off-screen controls
                            if rect.right <= mon_left or rect.bottom <= mon_top or rect.left >= mon_right or rect.top >= mon_bottom:
                                continue

                            # Clip cleanly to monitor-local coordinates so bbox + norm_x match the captured frame
                            local_x = max(0, rect.left - mon_left)
                            local_y = max(0, rect.top - mon_top)
                            local_r = min(mon_w, rect.right - mon_left)
                            local_b = min(mon_h, rect.bottom - mon_top)
                            local_w = local_r - local_x
                            local_h = local_b - local_y
                            if local_w < 10 or local_h < 10:
                                continue

                            name = (ctrl.window_text() or getattr(info, "name", "") or "").strip()
                            auto_id = (getattr(info, "automation_id", "") or "").strip()
                            label = (name or auto_id or ctrl_type)[:80]
                            anchor = " ".join(p for p in (name, auto_id, ctrl_type) if p)[:120]

                            # Deduplicate identical nested control rectangles keeping highest priority/named control
                            dup = False
                            for sx, sy, sw, sh, slbl in seen_boxes:
                                if abs(sx - local_x) <= 4 and abs(sy - local_y) <= 4 and abs(sw - local_w) <= 6 and abs(sh - local_h) <= 6:
                                    if slbl.lower() == label.lower() or not name:
                                        dup = True
                                        break
                            if dup:
                                continue
                            seen_boxes.append((local_x, local_y, local_w, local_h, label))

                            # Boost named controls and search/edit/button inputs
                            score = priority + (25 if name else 0)
                            if any(k in anchor.lower() for k in ("search", "address", "url", "find", "खोज")):
                                score += 18

                            el = GroundedElement(
                                id=0,
                                label=label,
                                role=ctrl_type.lower(),
                                source="uia",
                                bbox=make_bbox(local_x, local_y, local_w, local_h, mon_w, mon_h),
                                confidence=0.99 if name else 0.90,
                                interactable=True,
                                anchor_text=anchor,
                            )
                            scored.append((score, el))
                        except Exception:
                            continue

                    if scored:
                        scored.sort(key=lambda item: (-item[0], item[1].bbox.y, item[1].bbox.x))
                        selected = [el for _, el in scored[:max_elements]]
                        for idx, el in enumerate(selected, start=1):
                            el.id = idx
                        return selected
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
                bbox=make_bbox(x, y, w, h, mon_w, mon_h),
                confidence=0.96,
                interactable=True,
                anchor_text=f"{label} {role}",
            )
            for i, (x, y, w, h, label, role) in enumerate(sim_controls)
        ]
