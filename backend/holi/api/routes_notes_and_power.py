"""FastAPI Router — Samsung Notes-Style Notepad (`/api/notepad/*`), 20 Power Features (`/api/power/*`), Central Undo (`/api/undo/*`) & Holi Doctor (`/api/doctor`)."""

from __future__ import annotations

import socket
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from holi.control.discovery import fetch_safe_reader_preview


def _lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def create_notes_and_power_router(ctx: Any) -> APIRouter:
    router = APIRouter()

    # --- Samsung Notes-Style Notepad (/api/notepad/*) ---
    @router.get("/api/notepad/folders")
    async def np_folders() -> dict[str, Any]:
        return {"folders": ctx.notes_store.list_folders()}

    @router.post("/api/notepad/folders")
    async def np_create_folder(body: dict[str, Any]) -> dict[str, Any]:
        f = ctx.notes_store.create_folder(str(body.get("name", "")), body.get("parent_id"), str(body.get("color", "#38bdf8")), str(body.get("icon", "folder")))
        return {"ok": True, "folder": f}

    @router.patch("/api/notepad/folders/{fid}")
    async def np_update_folder(fid: str, body: dict[str, Any]) -> dict[str, Any]:
        f = ctx.notes_store.update_folder(fid, body)
        if not f:
            raise HTTPException(status_code=404, detail="Folder not found")
        return {"ok": True, "folder": f}

    @router.delete("/api/notepad/folders/{fid}")
    async def np_del_folder(fid: str) -> dict[str, Any]:
        return {"ok": ctx.notes_store.delete_folder(fid)}

    @router.get("/api/notepad/notes")
    async def np_list_notes(folder_id: str = "", in_trash: int = 0, q: str = "", tag: str = "", favorites: int = 0) -> dict[str, Any]:
        return {"notes": ctx.notes_store.list_notes(folder_id=folder_id or None, in_trash=bool(in_trash), q=q, tag=tag, favorites_only=bool(favorites))}

    @router.post("/api/notepad/notes")
    async def np_create_note(body: dict[str, Any]) -> dict[str, Any]:
        n = ctx.notes_store.create_note(
            title=str(body.get("title", "Untitled Note")),
            content=str(body.get("content", "")),
            folder_id=body.get("folder_id"),
            checklist=body.get("checklist"),
            tags=body.get("tags"),
            template=str(body.get("template", "blank")),
            color=str(body.get("color", "")),
            pinned=bool(body.get("pinned", False)),
            favorite=bool(body.get("favorite", False)),
        )
        return {"ok": True, "note": n}

    @router.post("/api/notepad/smart-file")
    async def np_smart_file(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.notes_store.manage_note_smart(
            action=str(body.get("action", "create")),
            content=str(body.get("content", "")),
            folder_path=str(body.get("folder_path", "")),
            title=str(body.get("title", "")),
            section_heading=str(body.get("section_heading", "")),
            create_missing_folder=bool(body.get("create_missing_folder", True)),
            tags=body.get("tags"),
        )

    @router.get("/api/notepad/notes/{nid}")
    async def np_get_note(nid: str) -> dict[str, Any]:
        n = ctx.notes_store.get_note(nid)
        if not n:
            raise HTTPException(status_code=404, detail="Note not found")
        return {"note": n}

    @router.patch("/api/notepad/notes/{nid}")
    async def np_update_note(nid: str, body: dict[str, Any]) -> dict[str, Any]:
        n = ctx.notes_store.update_note(nid, body)
        if not n:
            raise HTTPException(status_code=404, detail="Note not found")
        return {"ok": True, "note": n}

    @router.delete("/api/notepad/notes/{nid}")
    async def np_trash_note(nid: str, permanent: int = 0) -> dict[str, Any]:
        return {"ok": ctx.notes_store.trash_note(nid, permanent=bool(permanent))}

    @router.post("/api/notepad/notes/{nid}/restore")
    async def np_restore_note(nid: str) -> dict[str, Any]:
        n = ctx.notes_store.restore_note(nid)
        if not n:
            raise HTTPException(status_code=404, detail="Note not found")
        return {"ok": True, "note": n}

    @router.post("/api/notepad/notes/{nid}/unlock")
    async def np_unlock_note(nid: str, body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": ctx.notes_store.verify_pin(nid, str(body.get("pin", "")))}

    @router.get("/api/notepad/search")
    async def np_search(q: str = "") -> dict[str, Any]:
        return {"notes": ctx.notes_store.search_notes(q)}

    @router.post("/api/notepad/attachments")
    async def np_attach(body: dict[str, Any]) -> dict[str, Any]:
        att = ctx.notes_store.save_attachment(str(body["note_id"]), str(body.get("filename", "attachment.png")), str(body.get("data_b64", "")), str(body.get("kind", "image")), str(body.get("mime_type", "image/png")))
        return {"ok": True, "attachment": att}

    @router.get("/api/notepad/export/{nid}")
    async def np_export(nid: str, fmt: str = "md") -> dict[str, Any]:
        res = ctx.notes_store.export_note(nid, fmt=fmt)
        if not res:
            raise HTTPException(status_code=404, detail="Note not found")
        return res

    # --- Power Suite (9 Add-ons + 20 Newly Approved Features) ---
    @router.get("/api/power/clipboard")
    async def pw_clip_list(q: str = "") -> dict[str, Any]:
        return {"items": ctx.power.list_clipboard(q=q)}

    @router.post("/api/power/clipboard")
    async def pw_clip_add(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.power.add_clipboard_item(str(body.get("content", "")), str(body.get("kind", "text")))

    @router.get("/api/power/vault")
    async def pw_vault_list() -> dict[str, Any]:
        return {"items": ctx.power.vault_list()}

    @router.post("/api/power/vault")
    async def pw_vault_add(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.power.vault_add(str(body.get("label", "")), str(body.get("secret_text", "")), str(body.get("passphrase", "")), str(body.get("category", "secret")))

    @router.post("/api/power/vault/{vid}/unlock")
    async def pw_vault_unlock(vid: str, body: dict[str, Any]) -> dict[str, Any]:
        return ctx.power.vault_unlock(vid, str(body.get("passphrase", "")))

    @router.delete("/api/power/vault/{vid}")
    async def pw_vault_del(vid: str) -> dict[str, Any]:
        return {"ok": ctx.power.vault_delete(vid)}

    @router.get("/api/power/spotlight")
    async def pw_spotlight(q: str = "") -> dict[str, Any]:
        return {"results": ctx.power.spotlight_search(q)}

    @router.get("/api/power/mobile-companion")
    async def pw_mobile_info() -> dict[str, Any]:
        ip = _lan_ip()
        enabled = bool(ctx.config_store.config.mobile_companion_enabled)
        return {
            "enabled": enabled,
            "lan_url": f"http://{ip}:8765/?mobile_token={ctx.power.mobile_token}" if enabled else "",
            "token_preview": f"{ctx.power.mobile_token[:6]}•••",
            "note": "LAN-only token-protected access. Enable in Settings -> Power & Extras.",
        }

    @router.get("/api/power/docs")
    async def pw_docs() -> dict[str, Any]:
        return {"docs": ctx.power.list_documents()}

    @router.post("/api/power/docs")
    async def pw_add_doc(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.power.add_document(str(body.get("filename", "doc.txt")), str(body.get("text_content", "")))

    @router.post("/api/power/docs/query")
    async def pw_query_doc(body: dict[str, Any]) -> dict[str, Any]:
        return {"hits": ctx.power.query_documents(str(body.get("question", "")), str(body.get("doc_id", "")))}

    @router.get("/api/power/profiles")
    async def pw_profiles() -> dict[str, Any]:
        return {"profiles": ctx.power.list_profiles()}

    @router.post("/api/power/profiles")
    async def pw_save_profile(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "profile": ctx.power.save_profile(str(body.get("name", "")), str(body.get("description", "")), body.get("apps") or [])}

    @router.get("/api/power/macros")
    async def pw_macros() -> dict[str, Any]:
        return {"macros": ctx.power.list_macros()}

    @router.post("/api/power/macros")
    async def pw_save_macro(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "macro": ctx.power.save_macro(str(body.get("trigger_phrase", "")), body.get("steps") or [])}

    @router.get("/api/power/aliases")
    async def pw_aliases() -> dict[str, Any]:
        return {"aliases": ctx.power.list_aliases()}

    @router.post("/api/power/aliases")
    async def pw_save_alias(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "alias": ctx.power.save_alias(str(body.get("alias", "")), str(body.get("command", "")))}

    @router.get("/api/power/downloads-scan")
    async def pw_downloads(folder: str = "") -> dict[str, Any]:
        return ctx.power.scan_downloads(folder)

    @router.get("/api/power/system-monitor")
    async def pw_sysmon() -> dict[str, Any]:
        return ctx.power.system_health_and_temp()

    @router.post("/api/power/error-explain")
    async def pw_error_explain(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.power.explain_error_log(str(body.get("log_text", "")))

    @router.get("/api/power/eod-recap")
    async def pw_eod() -> dict[str, Any]:
        return ctx.power.eod_recap()

    @router.get("/api/power/habits")
    async def pw_habits() -> dict[str, Any]:
        return {"habits": ctx.power.list_habits()}

    @router.post("/api/power/habits")
    async def pw_add_habit(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "habit": ctx.power.add_habit(str(body.get("name", "")), int(body.get("target_per_day", 1)))}

    @router.post("/api/power/habits/{hid}/checkin")
    async def pw_checkin_habit(hid: str) -> dict[str, Any]:
        h = ctx.power.check_in_habit(hid)
        return {"ok": h is not None, "habit": h}

    @router.get("/api/power/expenses")
    async def pw_expenses() -> dict[str, Any]:
        return ctx.power.list_expenses()

    @router.post("/api/power/expenses")
    async def pw_add_expense(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "expense": ctx.power.add_expense(str(body.get("vendor", "")), float(body.get("amount", 0)), str(body.get("category", "General")), str(body.get("date", "")), str(body.get("notes", "")))}

    @router.post("/api/power/expenses/parse")
    async def pw_parse_receipt(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.power.parse_receipt_text(str(body.get("text", "")))

    @router.get("/api/power/expenses/csv")
    async def pw_expenses_csv() -> PlainTextResponse:
        return PlainTextResponse(ctx.power.export_expenses_csv(), media_type="text/csv")

    @router.get("/api/power/vocab")
    async def pw_vocab() -> dict[str, Any]:
        return {"cards": ctx.power.list_vocab()}

    @router.post("/api/power/vocab")
    async def pw_add_vocab(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "card": ctx.power.add_vocab(str(body.get("word", "")), str(body.get("meaning_hi", "")), str(body.get("meaning_en", "")), str(body.get("example", "")), str(body.get("pronunciation", "")))}

    @router.post("/api/power/vocab/{cid}/mastery")
    async def pw_vocab_mastery(cid: str, body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "card": ctx.power.bump_vocab_mastery(cid, int(body.get("delta", 1)))}

    @router.get("/api/power/trackers")
    async def pw_trackers() -> dict[str, Any]:
        return {"trackers": ctx.power.list_trackers()}

    @router.post("/api/power/trackers")
    async def pw_add_tracker(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "tracker": ctx.power.add_tracker(str(body.get("label", "")), str(body.get("url", "")))}

    @router.post("/api/power/trackers/{tid}/check")
    async def pw_check_tracker(tid: str) -> dict[str, Any]:
        trks = [t for t in ctx.power.list_trackers() if t["id"] == tid]
        if not trks:
            raise HTTPException(status_code=404, detail="Tracker not found")
        res = await fetch_safe_reader_preview(trks[0]["url"])
        if not res.get("ok"):
            return res
        updated = ctx.power.update_tracker_snapshot(tid, res.get("sha256", ""), res.get("detected_price", ""))
        return {"ok": True, "tracker": updated, "preview": res}

    @router.post("/api/power/focus/start")
    async def pw_focus_start(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "session": ctx.power.start_focus(str(body.get("label", "Focus Session")), int(body.get("duration_min", 25)))}

    @router.get("/api/power/focus/active")
    async def pw_focus_active() -> dict[str, Any]:
        return {"session": ctx.power.active_focus()}

    # Central Undo Time-Machine & Holi Doctor
    @router.get("/api/undo/timeline")
    async def undo_timeline(domain: str = "") -> dict[str, Any]:
        return {"entries": ctx.undo_hub.list_entries(domain=domain)}

    @router.post("/api/undo/{entry_id}/rollback")
    async def undo_rollback(entry_id: str) -> dict[str, Any]:
        return ctx.undo_hub.rollback(entry_id)

    @router.get("/api/doctor")
    async def holi_doctor() -> dict[str, Any]:
        return ctx.power.run_holi_doctor()

    return router
