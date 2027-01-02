"""FastAPI Router — Advanced LTM, Google Drive Sync, EI, Context Awareness, Personality, Personal Assistant, Learning Engine & Interrupted Runs."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException


def create_intelligence_router(ctx: Any) -> APIRouter:
    router = APIRouter()

    # Advanced Long-Term Memory (/api/ltm/*)
    @router.get("/api/ltm/memories")
    async def ltm_list(q: str = "", type: str = "", status: str = "", include_forgotten: int = 0, include_private: int = 1) -> dict[str, Any]:
        return {"memories": ctx.ltm.list_memories(q=q, memory_type=type, status=status, include_forgotten=bool(include_forgotten), include_private=bool(include_private))}

    @router.post("/api/ltm/memories")
    async def ltm_create(body: dict[str, Any]) -> dict[str, Any]:
        res = ctx.ltm.add_memory(**{k: v for k, v in body.items() if k in {
            "content", "title", "memory_type", "importance", "confidence", "source_type",
            "source_ref", "evidence_quote", "session_id", "event_time", "subject", "predicate",
            "object_val", "pref_key", "pref_value", "privacy_level", "include_in_prompts", "pinned",
        }})
        return {"ok": True, "memory": res}

    @router.patch("/api/ltm/memories/{memory_id}")
    async def ltm_update(memory_id: str, body: dict[str, Any]) -> dict[str, Any]:
        updated = ctx.ltm.update_memory(memory_id, body)
        if not updated:
            raise HTTPException(status_code=404, detail="Memory not found")
        return {"ok": True, "memory": updated}

    @router.post("/api/ltm/memories/{memory_id}/forget")
    async def ltm_forget(memory_id: str, body: dict[str, Any]) -> dict[str, Any]:
        updated = ctx.ltm.forget_memory(memory_id, forgotten=bool(body.get("forgotten", True)))
        if not updated:
            raise HTTPException(status_code=404, detail="Memory not found")
        return {"ok": True, "memory": updated}

    @router.delete("/api/ltm/memories/{memory_id}")
    async def ltm_delete(memory_id: str) -> dict[str, Any]:
        return {"ok": ctx.ltm.delete_memory(memory_id)}

    @router.get("/api/ltm/memories/{memory_id}/related")
    async def ltm_related(memory_id: str) -> dict[str, Any]:
        return {"related": ctx.ltm.get_related(memory_id)}

    @router.get("/api/ltm/memories/{memory_id}/revisions")
    async def ltm_revisions(memory_id: str) -> dict[str, Any]:
        return {"revisions": ctx.ltm.get_revisions(memory_id)}

    @router.post("/api/ltm/retrieve")
    async def ltm_retrieve(body: dict[str, Any]) -> dict[str, Any]:
        return {"items": ctx.ltm.retrieve(str(body.get("query", "")), limit=int(body.get("limit", 8)), include_private=bool(body.get("include_private", False)))}

    @router.get("/api/ltm/timeline")
    async def ltm_timeline(date_from: str = "", date_to: str = "") -> dict[str, Any]:
        return {"timeline": ctx.ltm.timeline(date_from=date_from, date_to=date_to)}

    @router.get("/api/ltm/patterns")
    async def ltm_patterns() -> dict[str, Any]:
        return {"patterns": ctx.ltm.patterns()}

    @router.post("/api/ltm/consolidate")
    async def ltm_consolidate() -> dict[str, Any]:
        return ctx.ltm.consolidate()

    @router.get("/api/ltm/entities")
    async def ltm_list_entities() -> dict[str, Any]:
        return {"entities": ctx.ltm.list_entities()}

    @router.post("/api/ltm/entities")
    async def ltm_upsert_entity(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "entity": ctx.ltm.upsert_entity(
            name=str(body.get("name", "")),
            relationship=str(body.get("relationship", "")),
            notes=str(body.get("notes", "")),
            aliases=body.get("aliases") or [],
            gender_pronoun=str(body.get("gender_pronoun", "neutral")),
            privacy_level=str(body.get("privacy_level", "normal")),
            include_in_prompts=bool(body.get("include_in_prompts", True)),
        )}

    @router.delete("/api/ltm/entities/{entity_id}")
    async def ltm_del_entity(entity_id: str) -> dict[str, Any]:
        return {"ok": ctx.ltm.delete_entity(entity_id)}

    # Google Drive Backup & Sync (/api/ltm/sync/*)
    @router.get("/api/ltm/sync/status")
    async def sync_status() -> dict[str, Any]:
        return ctx.drive_sync.status()

    @router.post("/api/ltm/sync/now")
    async def sync_now(body: dict[str, Any] = {}) -> dict[str, Any]:
        return ctx.drive_sync.sync_now(passphrase=str(body.get("passphrase", "")))

    @router.get("/api/ltm/sync/snapshots")
    async def sync_snapshots() -> dict[str, Any]:
        return {"snapshots": ctx.drive_sync.list_snapshots()}

    @router.post("/api/ltm/sync/restore")
    async def sync_restore(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.drive_sync.restore(
            snapshot_name=str(body.get("snapshot_name", "")),
            mode=str(body.get("mode", "merge")),
            passphrase=str(body.get("passphrase", "")),
        )

    @router.post("/api/ltm/sync/config")
    async def sync_config(body: dict[str, Any]) -> dict[str, Any]:
        patch = {}
        mapping = {"enabled": "drive_sync_enabled", "folder": "drive_sync_folder", "interval_minutes": "drive_sync_interval_minutes", "include_never_share": "drive_sync_include_never_share", "encrypt": "drive_sync_encrypt"}
        for k, v in mapping.items():
            if k in body:
                patch[v] = body[k]
        ctx.config_store.apply_patch(patch)
        return {"ok": True, "status": ctx.drive_sync.status()}

    # Emotional Intelligence (/api/ei/*)
    @router.get("/api/ei/state")
    async def ei_state() -> dict[str, Any]:
        return ctx.ei.current_state()

    @router.post("/api/ei/analyze")
    async def ei_analyze(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.ei.analyze_text(str(body.get("text", "")), session_id=str(body.get("session_id", "")), trigger_tags=body.get("trigger_tags") or [])

    @router.get("/api/ei/patterns")
    async def ei_patterns() -> dict[str, Any]:
        return ctx.ei.patterns()

    @router.post("/api/ei/feedback")
    async def ei_feedback(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.ei.record_feedback(str(body.get("obs_id", "")), str(body.get("corrected_label", "")))

    # Context Awareness (/api/context/*)
    @router.get("/api/context/snapshot")
    async def ctx_snapshot() -> dict[str, Any]:
        return ctx.context_broker.snapshot()

    @router.get("/api/context/routines")
    async def ctx_routines() -> dict[str, Any]:
        return {"routines": ctx.context_broker.list_routines()}

    @router.post("/api/context/routines")
    async def ctx_add_routine(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "routine": ctx.context_broker.save_routine(
            name=str(body.get("name", "")),
            start_time=str(body.get("start_time", "09:00")),
            end_time=str(body.get("end_time", "10:00")),
            days=body.get("days"),
            action_hint=str(body.get("action_hint", "")),
            approved=bool(body.get("approved", False)),
            enabled=bool(body.get("enabled", False)),
        )}

    @router.delete("/api/context/routines/{rid}")
    async def ctx_del_routine(rid: str) -> dict[str, Any]:
        return {"ok": ctx.context_broker.delete_routine(rid)}

    @router.get("/api/context/calendar")
    async def ctx_calendar() -> dict[str, Any]:
        return {"events": ctx.context_broker.list_events()}

    @router.post("/api/context/calendar")
    async def ctx_add_event(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "event": ctx.context_broker.add_event(str(body.get("title", "")), str(body.get("start_at", "")), str(body.get("end_at", "")), str(body.get("notes", "")))}

    @router.delete("/api/context/calendar/{eid}")
    async def ctx_del_event(eid: str) -> dict[str, Any]:
        return {"ok": ctx.context_broker.delete_event(eid)}

    @router.post("/api/context/calendar/import-ics")
    async def ctx_import_ics(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.context_broker.import_ics(str(body.get("ics_text", "")))

    @router.get("/api/context/projects")
    async def ctx_projects() -> dict[str, Any]:
        return {"projects": ctx.context_broker.list_projects()}

    @router.post("/api/context/projects")
    async def ctx_add_project(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "project": ctx.context_broker.add_project(str(body.get("name", "")), str(body.get("root_path", "")), str(body.get("notes", "")))}

    @router.delete("/api/context/projects/{pid}")
    async def ctx_del_project(pid: str) -> dict[str, Any]:
        return {"ok": ctx.context_broker.delete_project(pid)}

    # Personality (/api/personality/*)
    @router.get("/api/personality")
    async def get_persona() -> dict[str, Any]:
        return ctx.personality.get_profile()

    @router.patch("/api/personality")
    async def patch_persona(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "profile": ctx.personality.update_profile(body)}

    @router.get("/api/personality/proposals")
    async def get_persona_proposals() -> dict[str, Any]:
        return {"proposals": ctx.personality.list_proposals()}

    @router.post("/api/personality/proposals/{pid}/{decision}")
    async def decide_persona_proposal(pid: str, decision: str) -> dict[str, Any]:
        return ctx.personality.decide_proposal(pid, approve=(decision == "approve"))

    # Personal Assistant (/api/assistant/*)
    @router.get("/api/assistant/daily-plan")
    async def pa_daily_plan() -> dict[str, Any]:
        return ctx.assistant.daily_plan()

    @router.get("/api/assistant/tasks")
    async def pa_list_tasks(status: str = "") -> dict[str, Any]:
        return {"tasks": ctx.assistant.list_tasks(status=status)}

    @router.post("/api/assistant/tasks")
    async def pa_create_task(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "task": ctx.assistant.create_task(str(body.get("title", "")), str(body.get("project_id", "")), int(body.get("priority", 50)), str(body.get("due_at", "")), str(body.get("notes", "")))}

    @router.patch("/api/assistant/tasks/{tid}")
    async def pa_update_task(tid: str, body: dict[str, Any]) -> dict[str, Any]:
        t = ctx.assistant.update_task(tid, body)
        if not t:
            raise HTTPException(status_code=404, detail="Task not found")
        return {"ok": True, "task": t}

    @router.delete("/api/assistant/tasks/{tid}")
    async def pa_del_task(tid: str) -> dict[str, Any]:
        return {"ok": ctx.assistant.delete_task(tid)}

    @router.get("/api/assistant/reminders")
    async def pa_reminders() -> dict[str, Any]:
        return {"reminders": ctx.assistant.list_reminders()}

    @router.post("/api/assistant/reminders")
    async def pa_add_reminder(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "reminder": ctx.assistant.create_reminder(str(body.get("title", "")), str(body.get("trigger_at", "")), str(body.get("context_tag", "")), str(body.get("repeat_rule", "")))}

    @router.patch("/api/assistant/reminders/{rid}")
    async def pa_patch_reminder(rid: str, body: dict[str, Any]) -> dict[str, Any]:
        r = ctx.assistant.update_reminder_status(rid, str(body.get("status", "done")), body.get("trigger_at"))
        return {"ok": r is not None, "reminder": r}

    @router.get("/api/assistant/goals")
    async def pa_goals() -> dict[str, Any]:
        return {"goals": ctx.assistant.list_goals()}

    @router.post("/api/assistant/goals")
    async def pa_add_goal(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "goal": ctx.assistant.create_goal(str(body.get("title", "")), str(body.get("target_date", "")), body.get("milestones"))}

    @router.get("/api/assistant/followups")
    async def pa_followups() -> dict[str, Any]:
        return {"followups": ctx.assistant.list_followups()}

    @router.post("/api/assistant/followups")
    async def pa_add_followup(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "followup": ctx.assistant.create_followup(str(body.get("title", "")), str(body.get("person", "")), str(body.get("due_at", "")))}

    @router.get("/api/assistant/knowledge")
    async def pa_knowledge() -> dict[str, Any]:
        return {"items": ctx.assistant.list_knowledge()}

    @router.post("/api/assistant/knowledge")
    async def pa_add_knowledge(body: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "item": ctx.assistant.add_knowledge(str(body.get("title", "")), str(body.get("summary", "")), str(body.get("kind", "brief")), body.get("sources"), body.get("tags"))}

    @router.post("/api/assistant/email/draft")
    async def pa_email_draft(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.assistant.draft_email_reply(str(body.get("thread_text", "")), str(body.get("tone", "polite")), str(body.get("goal", "")))

    @router.post("/api/assistant/files/plan")
    async def pa_files_plan(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.assistant.plan_file_organization(str(body.get("directory", "")))

    @router.post("/api/assistant/files/apply")
    async def pa_files_apply(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.assistant.apply_file_organization(str(body.get("directory", "")), body.get("moves"))

    @router.post("/api/assistant/files/undo")
    async def pa_files_undo(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.assistant.undo_file_batch(str(body.get("batch_id", "")))

    @router.post("/api/assistant/meetings/prep")
    async def pa_meeting_prep(body: dict[str, Any]) -> dict[str, Any]:
        return ctx.assistant.meeting_prep(str(body.get("topic", "")))

    # Learning Engine (/api/learning/*)
    @router.get("/api/learning/suggestions")
    async def lrn_suggestions() -> dict[str, Any]:
        return {"suggestions": ctx.learning.suggestions()}

    @router.get("/api/learning/patterns")
    async def lrn_patterns() -> dict[str, Any]:
        return {"patterns": ctx.learning.list_patterns()}

    @router.get("/api/learning/skills")
    async def lrn_skills() -> dict[str, Any]:
        return {"skills": ctx.learning.list_skills()}

    @router.post("/api/learning/skills/{skill_id}/evaluate")
    async def lrn_eval_skill(skill_id: str, body: dict[str, Any]) -> dict[str, Any]:
        res = ctx.learning.evaluate_skill(skill_id, bool(body.get("passed", True)), float(body.get("latency_ms", 0)))
        if not res:
            raise HTTPException(status_code=404, detail="Skill not found")
        return {"ok": True, "skill": res}

    @router.get("/api/learning/rules")
    async def lrn_rules() -> dict[str, Any]:
        return {"rules": ctx.learning.list_rules()}

    @router.post("/api/learning/rules/{rule_id}/{action}")
    async def lrn_rule_action(rule_id: str, action: str) -> dict[str, Any]:
        res = ctx.learning.set_rule_status(rule_id, action)
        if not res:
            raise HTTPException(status_code=400, detail="Invalid rule or action")
        return {"ok": True, "rule": res}

    # Interrupted Runs / Checkpoints
    @router.get("/api/runs/interrupted")
    async def list_interrupted() -> dict[str, Any]:
        return {"runs": [r.model_dump() for r in ctx.storage.list_interrupted_runs()]}

    return router
