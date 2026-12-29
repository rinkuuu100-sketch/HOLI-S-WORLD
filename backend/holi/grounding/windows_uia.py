"""Microsoft UFO (UFO3)-inspired Windows UI Automation (UIA) inspector with deep WebView2/WhatsApp support."""

from __future__ import annotations

import difflib
import re
import sys
import time
from typing import Any

from holi.core.models import GroundedElement
from holi.grounding.capture import enable_windows_dpi_awareness, make_bbox

# High-value interactive control types ordered by grounding priority
_CONTROL_PRIORITY: dict[str, int] = {
    "Edit": 100,
    "ComboBox": 95,
    "Button": 92,
    "SplitButton": 90,
    "ListItem": 89,    # WhatsApp / Teams / Explorer chat & list rows
    "MenuItem": 88,
    "TabItem": 86,
    "Hyperlink": 84,
    "DataItem": 82,
    "CheckBox": 80,
    "RadioButton": 80,
    "TreeItem": 74,
    "Slider": 64,
    "Document": 55,
    "MenuBar": 52,
    # Included ONLY when named & chat-row / button sized (essential for WhatsApp Web/Desktop & WebView2!)
    "Text": 50,
    "Group": 46,
    "Custom": 44,
    "Image": 38,
}

_SOFT_CONTAINER_TYPES = {"Text", "Group", "Custom", "Image"}
_HOLI_WINDOW_MARKERS = ("holi avatar overlay", "holi (होली)", "holi -")


def _is_holi_window(title: str) -> bool:
    low = (title or "").strip().lower()
    if low == "holi":
        return True
    return any(m in low for m in _HOLI_WINDOW_MARKERS)


from contextlib import contextmanager


@contextmanager
def _com_apartment():
    """Safely initialize COM on worker threads for Windows 11 Insider Preview UIA calls."""
    if sys.platform != "win32":
        yield
        return
    inited = False
    try:
        import ctypes

        ole32 = ctypes.windll.ole32
        # COINIT_APARTMENTTHREADED = 0x2; gracefully ignore S_FALSE (1) & RPC_E_CHANGED_MODE (-2147417850)
        hr = int(ole32.CoInitializeEx(None, 0x2))
        if hr in (0, 1):
            inited = True
    except Exception:
        pass
    try:
        yield
    finally:
        if inited:
            try:
                import ctypes

                ctypes.windll.ole32.CoUninitialize()
            except Exception:
                pass


class WindowsUIAInspector:
    """Inspects live Windows 10/11 (incl. Insider Experimental 29xxx) windows & UIA controls via pywinauto."""

    def __init__(self) -> None:
        self.available = False
        self.last_error: str = ""
        self.last_target_title: str = ""
        self.last_scanned: int = 0
        self.last_strategy: str = "init"
        if sys.platform == "win32":
            enable_windows_dpi_awareness()
            try:
                import pywinauto  # noqa: F401

                self.available = True
            except Exception as exc:
                self.available = False
                self.last_error = f"pywinauto import failed: {exc}"

    def _pick_target_window(self, window_title: str = "") -> Any:
        """
        Choose target top-level window for UIA inspection:
          1. If `window_title` is given, find the best visible matching window.
          2. Otherwise pick the active foreground window, SKIPPING Holi's own floating overlay/window!
        """
        from pywinauto import Desktop

        desktop = Desktop(backend="uia")
        wt = (window_title or "").strip().lower()
        wins = desktop.windows()

        if wt:
            for w in wins:
                try:
                    t = (w.window_text() or "").strip()
                    if t and not _is_holi_window(t) and wt in t.lower():
                        return w
                except Exception:
                    continue

        # Prefer Win32 GetForegroundWindow handle if available (more reliable on Win11 29xxx Insider builds)
        if sys.platform == "win32":
            try:
                import ctypes

                fg_hwnd = int(ctypes.windll.user32.GetForegroundWindow())
                if fg_hwnd:
                    buf = ctypes.create_unicode_buffer(512)
                    ctypes.windll.user32.GetWindowTextW(fg_hwnd, buf, 512)
                    fg_title = buf.value.strip()
                    if fg_title and not _is_holi_window(fg_title):
                        return desktop.window(handle=fg_hwnd).wrapper_object()
            except Exception:
                pass

        # Fallback: pywinauto active window
        try:
            active = desktop.get_active()
            if active is not None:
                at = (active.window_text() or "").strip()
                if at and not _is_holi_window(at):
                    return active
        except Exception:
            pass

        # Fallback: topmost visible non-Holi window with non-trivial size
        for w in wins:
            try:
                t = (w.window_text() or "").strip()
                if not t or _is_holi_window(t):
                    continue
                rect = w.rectangle()
                if rect.width() >= 200 and rect.height() >= 150:
                    return w
            except Exception:
                continue
        return None

    def list_windows(self) -> list[dict[str, Any]]:
        """List visible top-level windows (HostAgent window selection)."""
        if self.available:
            enable_windows_dpi_awareness()
            with _com_apartment():
                try:
                    from pywinauto import Desktop

                    wins = []
                    for idx, w in enumerate(Desktop(backend="uia").windows()[:35]):
                        try:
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
                        except Exception:
                            continue
                    if wins:
                        return wins
                except Exception as exc:
                    self.last_error = f"list_windows error: {exc}"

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

    def _extract_element(
        self,
        ctrl: Any,
        mon_left: int,
        mon_top: int,
        mon_w: int,
        mon_h: int,
    ) -> tuple[int, GroundedElement, str] | None:
        info = ctrl.element_info
        ctrl_type = info.control_type or ""
        priority = _CONTROL_PRIORITY.get(ctrl_type, 0)
        if priority == 0:
            return None

        rect = ctrl.rectangle()
        w = rect.width()
        h = rect.height()
        if w < 10 or h < 10:
            return None
        # Skip giant full-window containers that swallow actual controls
        if w > mon_w * 0.92 and h > mon_h * 0.88:
            return None
        # Skip completely off-screen controls
        if rect.right <= mon_left or rect.bottom <= mon_top or rect.left >= mon_left + mon_w or rect.top >= mon_top + mon_h:
            return None

        # Only skip when explicitly invisible AND tiny/zero-area; WebView2 transiently flags scrolled/animated items
        try:
            if not ctrl.is_visible() and (w < 16 or h < 16):
                return None
        except Exception:
            pass

        name = ""
        try:
            name = (ctrl.window_text() or getattr(info, "name", "") or "").strip()
        except Exception:
            name = (getattr(info, "name", "") or "").strip()

        # On Windows 11 Insider WinUI3/WebView2 (e.g., WhatsApp Desktop), ListItem/DataItem/Button often
        # have an empty outer Name while storing contact/button labels in immediate child Text nodes.
        if not name and ctrl_type in ("ListItem", "DataItem", "TreeItem", "Button", "SplitButton", "MenuItem", "TabItem"):
            try:
                child_texts: list[str] = []
                for ch in ctrl.children()[:8]:
                    try:
                        ct = (ch.window_text() or getattr(ch.element_info, "name", "") or "").strip()
                        if ct and ct not in child_texts:
                            child_texts.append(ct)
                        if len(child_texts) >= 3:
                            break
                    except Exception:
                        continue
                if child_texts:
                    name = "\n".join(child_texts)
            except Exception:
                pass

        auto_id = (getattr(info, "automation_id", "") or "").strip()

        # Soft container/text types (critical for WhatsApp Web/Desktop chat items) MUST carry a meaningful label
        if ctrl_type in _SOFT_CONTAINER_TYPES:
            if not name or len(name) < 2:
                return None
            # Reject huge paragraph blocks/sidebars for Group/Custom wrappers
            if ctrl_type in ("Group", "Custom") and (h > 150 or w > 900):
                return None

        local_x = max(0, rect.left - mon_left)
        local_y = max(0, rect.top - mon_top)
        local_r = min(mon_w, rect.right - mon_left)
        local_b = min(mon_h, rect.bottom - mon_top)
        local_w = local_r - local_x
        local_h = local_b - local_y
        if local_w < 10 or local_h < 10:
            return None

        # Compact multiline WhatsApp row text ("Contact Name\nLast msg\n10:42 PM") -> first line as crisp label
        clean_lines = [ln.strip() for ln in name.splitlines() if ln.strip()]
        label = (clean_lines[0] if clean_lines else (auto_id or ctrl_type))[:80]
        anchor = " ".join(p for p in (" | ".join(clean_lines[:3]), auto_id, ctrl_type) if p)[:180]

        score = priority + (28 if name else 0)
        if any(k in anchor.lower() for k in ("search", "address", "url", "find", "message", "type a message", "chat", "खोज")):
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
        return (score, el, name)

    def _collect_scored_controls(
        self,
        nodes_iter: Any,
        mon_left: int,
        mon_top: int,
        mon_w: int,
        mon_h: int,
        q_low: str,
        deadline: float,
        max_nodes: int = 2000,
    ) -> tuple[list[tuple[int, GroundedElement]], int]:
        scored: list[tuple[int, GroundedElement]] = []
        seen_boxes: list[tuple[int, int, int, int, str]] = []
        scanned = 0
        for ctrl in nodes_iter:
            scanned += 1
            if scanned > max_nodes or (scanned % 50 == 0 and time.perf_counter() > deadline):
                break
            try:
                parsed_item = self._extract_element(ctrl, mon_left, mon_top, mon_w, mon_h)
                if parsed_item is None:
                    continue
                score, el, _raw = parsed_item
                if q_low:
                    lbl_low = el.label.lower()
                    anc_low = el.anchor_text.lower()
                    if lbl_low == q_low:
                        score += 140
                    elif q_low in lbl_low:
                        score += 100
                    elif q_low in anc_low:
                        score += 75
                    else:
                        ratio = difflib.SequenceMatcher(None, q_low, lbl_low).ratio()
                        if ratio >= 0.58:
                            score += int(ratio * 60)

                dup = False
                for sx, sy, sw, sh, slbl in seen_boxes:
                    if abs(sx - el.bbox.x) <= 4 and abs(sy - el.bbox.y) <= 4 and abs(sw - el.bbox.width) <= 8 and abs(sh - el.bbox.height) <= 8:
                        if slbl.lower() == el.label.lower():
                            dup = True
                            break
                if dup:
                    continue
                seen_boxes.append((el.bbox.x, el.bbox.y, el.bbox.width, el.bbox.height, el.label))
                scored.append((score, el))
            except Exception:
                continue
        return scored, scanned

    def _bfs_walk_controls(self, root: Any, deadline: float, max_nodes: int = 1600):
        """Crash-resilient BFS traversal: one broken Win11 Insider AutomationPeer never aborts the whole tree."""
        from collections import deque

        queue = deque([root])
        yielded = 0
        while queue and yielded < max_nodes:
            if yielded % 40 == 0 and time.perf_counter() > deadline:
                break
            node = queue.popleft()
            try:
                children = node.children()
            except Exception:
                continue
            for ch in children:
                yield ch
                yielded += 1
                queue.append(ch)
                if yielded >= max_nodes:
                    return

    def inspect_active_elements(
        self,
        screen_w: int = 1280,
        screen_h: int = 720,
        max_elements: int = 80,
        monitor_rect: dict[str, int] | None = None,
        window_title: str = "",
        query: str = "",
    ) -> list[GroundedElement]:
        """
        Extract visible, on-screen, interactable UIA controls mapped cleanly into
        monitor-local coordinates. Hardened for Windows 11 Insider Preview (10.0.29728).
        """
        mon_left = int(monitor_rect.get("left", 0)) if monitor_rect else 0
        mon_top = int(monitor_rect.get("top", 0)) if monitor_rect else 0
        mon_w = max(1, int(monitor_rect.get("width", screen_w))) if monitor_rect else max(1, screen_w)
        mon_h = max(1, int(monitor_rect.get("height", screen_h))) if monitor_rect else max(1, screen_h)

        if self.available:
            enable_windows_dpi_awareness()
            self.last_error = ""
            self.last_scanned = 0
            self.last_strategy = "none"
            q_low = (query or "").strip().lower()
            with _com_apartment():
                try:
                    target_win = self._pick_target_window(window_title)
                    if target_win is None:
                        self.last_error = f"No visible non-Holi target window found (window_title='{window_title}')."
                        self.last_target_title = ""
                        return []
                    try:
                        self.last_target_title = (target_win.window_text() or "").strip()
                    except Exception:
                        self.last_target_title = window_title

                    # Strategy 1: Standard descendants() walk inside COM apartment
                    deadline = time.perf_counter() + 1.15
                    scored: list[tuple[int, GroundedElement]] = []
                    scanned = 0
                    try:
                        scored, scanned = self._collect_scored_controls(
                            target_win.descendants(),
                            mon_left, mon_top, mon_w, mon_h,
                            q_low, deadline, max_nodes=2000,
                        )
                        self.last_strategy = "uia_descendants"
                    except Exception as exc:
                        self.last_error = f"uia_descendants error: {exc}"

                    # Strategy 2: Crash-resilient BFS walk (critical on Win11 29xxx Insider WinUI3/XAML trees)
                    if len(scored) < 3:
                        bfs_deadline = time.perf_counter() + 1.10
                        try:
                            bfs_scored, bfs_scanned = self._collect_scored_controls(
                                self._bfs_walk_controls(target_win, bfs_deadline, max_nodes=1600),
                                mon_left, mon_top, mon_w, mon_h,
                                q_low, bfs_deadline, max_nodes=1600,
                            )
                            scanned += bfs_scanned
                            if len(bfs_scored) > len(scored):
                                scored = bfs_scored
                                self.last_strategy = "uia_bfs_fallback"
                        except Exception as exc:
                            self.last_error = (self.last_error + f" | bfs_error: {exc}").strip(" |")

                    self.last_scanned = scanned
                    if scored:
                        scored.sort(key=lambda item: (-item[0], item[1].bbox.y, item[1].bbox.x))
                        selected = [el for _, el in scored[:max_elements]]
                        for idx, el in enumerate(selected, start=1):
                            el.id = idx
                        return selected
                    # Return empty list on real Windows so visual SoM + honest diagnostics run (NO fake sandbox buttons!)
                    return []
                except Exception as exc:
                    self.last_error = f"UIA inspection failed: {exc}"
                    self.last_strategy = "error"
                    return []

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

    def find_best_element(
        self,
        query: str,
        monitor_rect: dict[str, int] | None = None,
        window_title: str = "",
    ) -> GroundedElement | None:
        """Deep live UIA lookup across target app (e.g., WhatsApp) when cached list misses a chat/button."""
        if not self.available or not (query or "").strip():
            return None
        q = query.strip().lower()
        q_tokens = [t for t in re.split(r"[\s_\-]+", q) if len(t) >= 2]
        els = self.inspect_active_elements(
            max_elements=80,
            monitor_rect=monitor_rect,
            window_title=window_title,
            query=query,
        )
        best: tuple[float, GroundedElement] | None = None
        for el in els:
            lbl = el.label.lower()
            anc = el.anchor_text.lower()
            if lbl == q:
                sc = 1.0
            elif lbl.startswith(q):
                sc = 0.94
            elif q in lbl:
                sc = 0.88
            elif q in anc:
                sc = 0.80
            else:
                hits = sum(1 for t in q_tokens if t in anc) if q_tokens else 0
                tok_sc = (hits / max(1, len(q_tokens))) * 0.72 if q_tokens else 0.0
                fuz = difflib.SequenceMatcher(None, q, lbl).ratio() if lbl else 0.0
                sc = max(tok_sc, fuz * 0.85)
            if sc >= 0.50 and (best is None or sc > best[0]):
                best = (sc, el)
        return best[1] if best else None
