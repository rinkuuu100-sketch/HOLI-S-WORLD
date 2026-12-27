"""Mano-P Fast/Slow Dual-System Router + OpenGCUA 5-Layer Modality Selector."""

from __future__ import annotations

from holi.core.models import ModalityLayer, RouterPolicy


def select_modality(goal_or_step: str, forced_mode: str = "auto") -> ModalityLayer:
    """Route step to optimal modality (OpenGCUA generalist action space)."""
    if forced_mode == "code":
        return ModalityLayer.CODE
    if forced_mode == "browser":
        return ModalityLayer.BROWSER
    if forced_mode == "desktop":
        return ModalityLayer.GUI_SOM
    if forced_mode == "workflow":
        return ModalityLayer.WORKFLOW

    text = goal_or_step.lower()
    if any(
        k in text
        for k in (
            "http://",
            "https://",
            "browser",
            "chrome",
            "edge",
            "website",
            "webpage",
            "web ",
            "url",
            "portal",
            "login",
            "form",
            "वेब",
            "ब्राउज़र",
            "वेबसाइट",
        )
    ):
        return ModalityLayer.BROWSER

    if any(
        k in text
        for k in (
            "powershell",
            "cmd",
            "python",
            "script",
            "cpu",
            "ram",
            "disk",
            "memory",
            "process",
            "file",
            "folder",
            "directory",
            "system",
            "health",
            "terminal",
            "install",
            "सिस्टम",
            "फ़ाइल",
            "फाइल",
            "स्क्रिप्ट",
            "रिपोर्ट",
        )
    ):
        return ModalityLayer.CODE

    if any(k in text for k in ("mcp", "tool", "workflow", "replay", "वर्कफ़्लो")):
        return ModalityLayer.WORKFLOW

    if any(k in text for k in ("settings", "notepad", "explorer", "window", "button", "uia", "सेटिंग्स")):
        return ModalityLayer.GUI_UIA

    return ModalityLayer.GUI_SOM


def select_model_tier(
    modality: ModalityLayer,
    step_complexity: str,
    policy: RouterPolicy,
    has_local: bool,
    has_cloud: bool,
) -> tuple[str, bool]:
    """
    Return (tier_label, prefer_local) inspired by Mano-P Fast/Slow routing.
    tier_label: "deterministic" | "fast_local" | "slow_cloud"
    """
    if modality == ModalityLayer.WORKFLOW:
        return ("deterministic", True)
    if policy == RouterPolicy.OFFLINE_DEMO:
        return ("fast_local", True)
    if policy == RouterPolicy.LOCAL_FIRST:
        return ("fast_local", True)
    if policy == RouterPolicy.CLOUD_ONLY:
        return ("slow_cloud", False)
    # HYBRID policy: simple UI/code steps -> local fast model; complex planning -> cloud VLM
    if step_complexity == "complex" and has_cloud:
        return ("slow_cloud", False)
    if has_local:
        return ("fast_local", True)
    if has_cloud:
        return ("slow_cloud", False)
    return ("fast_local", True)
