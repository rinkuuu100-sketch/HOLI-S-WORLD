"""Comprehensive unit tests for Holi v4.13.0 backend modules (stdlib unittest + pytest compatible)."""

from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from holi import __version__
from holi.agents.evaluator import evaluate_node_result
from holi.control.action_verifier import (
    make_verified_result,
    verify_clipboard_delta,
    verify_file_exists,
    verify_shell_result,
)
from holi.control.discovery import is_safe_public_url
from holi.core.assistant import PersonalAssistantManager
from holi.core.config import ConfigStore
from holi.core.context_awareness import ContextAwarenessBroker, parse_ics_events
from holi.core.conversation_state import ConversationStateTracker
from holi.core.drive_sync import DriveSyncManager
from holi.core.emotional_intelligence import EmotionalIntelligenceEngine, contains_banned_cliche
from holi.core.learning_engine import LearningEngine
from holi.core.long_term_memory import LongTermMemoryStore
from holi.core.models import ActionLifecycleStatus, ModalityLayer, PlanNode
from holi.core.notes_store import NotesStore
from holi.core.personality import PersonalityManager
from holi.core.power_suite import PowerSuiteStore
from holi.core.storage import HoliStorage
from holi.core.undo_hub import UndoHub
from holi.grounding.capture import list_screenshots, smart_screenshot
from holi.voice.dictation import clean_dictation_stage1
from holi.voice.security import AcousticTriggerDetector, SpeakerGenderEstimator, VoiceProsodyAnalyzer


def _sine_wave(freq_hz: float, dur_s: float = 0.2, amp: float = 0.5, sr: int = 16000) -> list[float]:
    n = int(dur_s * sr)
    return [amp * math.sin(2.0 * math.pi * freq_hz * i / sr) for i in range(n)]


class TestHoliV413(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.db_path = self.data_dir / "holi.db"
        self.cfg_store = ConfigStore(data_dir=self.data_dir)
        self.storage = HoliStorage(self.db_path)
        self.undo = UndoHub(self.db_path)
        self.ltm = LongTermMemoryStore(self.db_path)
        self.notes = NotesStore(self.db_path, attachments_dir=self.data_dir / "atts", undo_hub=self.undo)
        self.sync = DriveSyncManager(self.data_dir, self.storage, self.ltm, self.notes, self.cfg_store)

    def tearDown(self) -> None:
        for obj in (self.ltm, self.notes, self.undo, self.storage):
            try:
                obj.close()
            except Exception:
                pass
        self._tmp.cleanup()

    def test_version_is_4_13_0(self) -> None:
        self.assertEqual(__version__, "4.13.0")

    def test_ltm_15_capabilities(self) -> None:
        # Create, dedupe merge, conflict supersede, forget tombstone, privacy exclusion
        a = self.ltm.add_memory("User prefers dark liquid glass theme", memory_type="preference", pref_key="theme", pref_value="dark")
        self.assertEqual(a["status"], "created")
        dup = self.ltm.add_memory("User prefers dark liquid glass theme", memory_type="preference", pref_key="theme", pref_value="dark")
        self.assertEqual(dup["status"], "merged")
        self.assertEqual(dup["reinforcement_count"], 2)

        upd = self.ltm.add_memory("User prefers emerald glass theme", memory_type="preference", pref_key="theme", pref_value="emerald", source_type="user_correction")
        self.assertEqual(upd["status"], "created")
        revs = self.ltm.get_revisions(a["id"])
        self.assertTrue(any(r["action"] == "supersede" for r in revs))

        priv = self.ltm.add_memory("Private medical detail", privacy_level="never_share")
        ctx_public = self.ltm.build_prompt_context("medical", include_private=False)
        self.assertNotIn("Private medical detail", ctx_public)
        ctx_guest = self.ltm.build_prompt_context("emerald", is_guest=True)
        self.assertIn("Guest", ctx_guest)
        self.assertNotIn("emerald", ctx_guest)

        self.ltm.forget_memory(priv["id"], True)
        blocked = self.ltm.add_memory("Private medical detail")
        self.assertEqual(blocked["status"], "blocked_forgotten")

        self.assertTrue(self.ltm.consolidate()["ok"])
        self.assertGreaterEqual(len(self.ltm.timeline()), 1)
        self.assertGreaterEqual(len(self.ltm.patterns()), 1)

    def test_notes_store_and_smart_filing(self) -> None:
        f_work = self.notes.create_folder("Office")
        f_sub = self.notes.create_folder("Projects", parent_id=f_work["id"])
        r = self.notes.manage_note_smart("create", "Kickoff notes", folder_path="Office/Projects/Holi", title="Roadmap", create_missing_folder=True)
        self.assertTrue(r["ok"] and r["verified"])
        self.assertEqual(r["evidence"]["folder_path"], "Office/Projects/Holi")

        # Append & checklist
        r2 = self.notes.manage_note_smart("append", "Second line", folder_path="Office/Projects/Holi", title="Roadmap")
        self.assertTrue(r2["verified"])
        note = self.notes.get_note(r["evidence"]["note_id"])
        self.assertIn("Second line", note["content"])

        # Lock hides from search
        self.notes.update_note(note["id"], {"lock_pin": "1234"})
        self.assertFalse(self.notes.verify_pin(note["id"], "9999"))
        self.assertTrue(self.notes.verify_pin(note["id"], "1234"))
        self.assertEqual(len(self.notes.search_notes("Kickoff", include_locked=False)), 0)

        # Trash & restore
        self.notes.trash_note(note["id"])
        self.assertEqual(len(self.notes.list_notes(in_trash=True)), 1)
        self.notes.restore_note(note["id"])
        self.assertEqual(len(self.notes.list_notes(in_trash=False)), 1)

        # Undo rollback
        self.notes.update_note(note["id"], {"content": "Temporary overwrite"})
        undo_entries = self.undo.list_entries("notes")
        self.assertTrue(undo_entries)
        rb = self.undo.rollback(undo_entries[0]["id"])
        self.assertTrue(rb["ok"])
        self.assertIn("Second line", self.notes.get_note(note["id"])["content"])

    def test_drive_sync_plain_and_encrypted(self) -> None:
        self.cfg_store.apply_patch({"providers": {"cloud_api_key": "AIzaSECRET_TEST_KEY_1234567890"}})
        self.ltm.add_memory("Holi sync verification memory")
        self.storage.set_user_instruction("custom_instructions", "Always reply concisely.")
        backup_dir = self.data_dir / "gdrive_mock"

        # Plain sync excludes API keys
        res = self.sync.sync_now(target_dir=backup_dir)
        self.assertTrue(res["ok"])
        raw_json = (backup_dir / "holi-ltm-backup.json").read_text(encoding="utf-8")
        self.assertNotIn("AIzaSECRET_TEST_KEY", raw_json)
        self.assertIn("Holi sync verification memory", raw_json)

        # Corrupt checksum rejection
        orig = (backup_dir / "holi-ltm-backup.json").read_text(encoding="utf-8")
        (backup_dir / "holi-ltm-backup.json").write_text(orig + " ", encoding="utf-8")
        bad = self.sync.restore(target_dir=backup_dir)
        self.assertFalse(bad["ok"])

        # Encrypted .holibak backup & restore
        enc_dir = self.data_dir / "gdrive_enc"
        enc_res = self.sync.sync_now(target_dir=enc_dir, passphrase="strong-pass-123")
        self.assertTrue(enc_res["ok"])
        self.assertTrue((enc_dir / "holi-ltm-backup.holibak").exists())
        self.assertFalse((enc_dir / "holi-ltm-backup.json").exists())
        dec_ok = self.sync.restore(target_dir=enc_dir, passphrase="strong-pass-123", mode="merge")
        self.assertTrue(dec_ok["ok"])

    def test_ei_context_conversation_personality(self) -> None:
        ei = EmotionalIntelligenceEngine(self.db_path)
        sarc = ei.analyze_text("Oh great, broken again /s")
        self.assertIn("sarcasm", sarc["nuance_flags"])
        self.assertLessEqual(sarc["confidence"], 0.92)
        vent = ei.analyze_text("bas sun lo, main bahut udaas hoon")
        self.assertEqual(vent["support_mode"], "listen")
        self.assertTrue(contains_banned_cliche("Stay positive!"))
        self.assertFalse(contains_banned_cliche("I'm here with you. What happened?"))

        ctx = ContextAwarenessBroker(self.db_path, config_store=self.cfg_store, storage=self.storage)
        self.assertEqual(ctx.redact_window_title("Chase NetBanking Login"), "[redacted sensitive window]")
        self.assertNotIn("location", ctx.snapshot())
        ics = "BEGIN:VEVENT\nSUMMARY:Holi Review\nDTSTART:20270105T100000Z\nEND:VEVENT"
        self.assertEqual(parse_ics_events(ics)[0]["title"], "Holi Review")

        cs = ConversationStateTracker()
        self.assertEqual(cs.detect_mode("open mini browser"), "act")
        self.assertEqual(cs.detect_language("कैसे हो?"), "hi")
        cs.observe_assistant_turn("Hey there friend how are you")
        self.assertTrue(cs.is_repetitive_opener("Hey there friend how are you doing"))

        pm = PersonalityManager(self.db_path, config_store=self.cfg_store, storage=self.storage)
        self.cfg_store.apply_patch({"custom_instructions": "Call me Rinku."})
        block = pm.build_unified_persona_block(speaker_gender="male")
        self.assertIn("Call me Rinku.", block)
        self.assertIn("FEMININE", block)
        self.assertIn("completed_verified", block)
        prop = pm.propose_change("humor", 0.9, "User jokes often")
        self.assertNotEqual(pm.get_profile()["humor"], 0.9)
        pm.decide_proposal(prop["id"], approve=True)
        self.assertEqual(pm.get_profile()["humor"], 0.9)
        for o in (ei, ctx, pm):
            o.close()

    def test_assistant_and_learning(self) -> None:
        pa = PersonalAssistantManager(self.db_path, notes_store=self.notes, undo_hub=self.undo)
        t = pa.create_task("Ship v4.13", priority=90)
        self.assertEqual(t["status"], "todo")
        draft = pa.draft_email_reply("Subject: Demo\nPlease share slides tomorrow")
        self.assertTrue(draft["draft_only"] and not draft["auto_sent"])

        # File organizer safety + dry-run + undo
        self.assertFalse(pa.plan_file_organization("C:\\Windows\\System32")["ok"])
        org_dir = self.data_dir / "messy"
        org_dir.mkdir()
        (org_dir / "pic.png").write_bytes(b"img")
        plan = pa.plan_file_organization(str(org_dir))
        self.assertTrue(plan["dry_run"] and plan["move_count"] == 1)
        applied = pa.apply_file_organization(str(org_dir))
        self.assertTrue((org_dir / "Images" / "pic.png").exists())
        undone = pa.undo_file_batch(applied["batch_id"])
        self.assertTrue(undone["ok"] and (org_dir / "pic.png").exists())

        lrn = LearningEngine(self.db_path, undo_hub=self.undo)
        skl = lrn.register_skill("Open Repo")
        for _ in range(3):
            res = lrn.evaluate_skill(skl["id"], passed=False)
        self.assertTrue(res["needs_review"])
        r1 = lrn.propose_rule("brevity", "Keep replies short")
        self.assertEqual(lrn.set_rule_status(r1["id"], "approve")["status"], "approved")
        self.assertEqual(lrn.set_rule_status(r1["id"], "rollback")["status"], "superseded")
        pa.close()
        lrn.close()

    def test_power_suite_20_features(self) -> None:
        ps = PowerSuiteStore(self.db_path, self.data_dir, config_store=self.cfg_store, notes_store=self.notes, ltm=self.ltm, drive_sync=self.sync, undo_hub=self.undo)
        # Clipboard skips secrets
        self.assertTrue(ps.add_clipboard_item("AIza" + "X" * 35)["skipped"])
        self.assertFalse(ps.add_clipboard_item("Normal copied note")["skipped"])

        # AES-256-GCM Vault
        v = ps.vault_add("PAN", "ABCDE1234F", "vault-pass-99")
        self.assertFalse(ps.vault_unlock(v["id"], "wrong")["ok"])
        self.assertEqual(ps.vault_unlock(v["id"], "vault-pass-99")["secret_text"], "ABCDE1234F")

        # Offline Doc Q&A
        doc = ps.add_document("guide.txt", "Alpha info here.\fBeta budget is 5000 INR.")
        hits = ps.query_documents("budget", doc["id"])
        self.assertEqual(hits[0]["page"], 2)

        # Expenses & CSV
        parsed = ps.parse_receipt_text("Cafe Mocha\nTotal Rs. 450.50\n2027-01-02")
        self.assertEqual(parsed["amount"], 450.5)
        ps.add_expense("Cafe Mocha", 450.5, "Food")
        self.assertIn("Cafe Mocha", ps.export_expenses_csv())

        # Habits, Vocab, Macro + Undo, Doctor, Spotlight
        h = ps.add_habit("Water")
        self.assertEqual(ps.check_in_habit(h["id"])["streak"], 1)
        c = ps.add_vocab("Resilient", "लचीला", "able to recover")
        self.assertEqual(ps.bump_vocab_mastery(c["id"], 2)["mastery"], 2)
        ps.save_macro("morning", ["daily_plan", "open_notes"])
        self.assertEqual(len(ps.list_macros()), 1)
        self.assertTrue(ps.run_holi_doctor()["checks"])
        self.assertTrue(ps.spotlight_search("vault"))
        ps.close()

    def test_dictation_audio_ssrf_verifier_evaluator_capture(self) -> None:
        cleaned = clean_dictation_stage1("um main main kal 5 baje nahi nahi 6 baje full stop", {"holi": "Holi"})
        self.assertIn("6 baje.", cleaned)
        self.assertNotIn("um ", cleaned.lower())

        # Gender pitch estimator
        ge = SpeakerGenderEstimator()
        self.assertEqual(ge.estimate(_sine_wave(120.0))["gender"], "male")
        ge.reset()
        self.assertEqual(ge.estimate(_sine_wave(220.0))["gender"], "female")

        # Prosody analyzer rejects very short clip
        vp = VoiceProsodyAnalyzer()
        self.assertFalse(vp.analyze([0.0] * 100)["supported"])

        # Snap vs thump vs echo guard
        ad = AcousticTriggerDetector(sensitivity=0.8)
        snap = _sine_wave(3500.0, dur_s=0.025, amp=0.8)
        self.assertEqual(ad.classify_impulse(snap)["kind"], "snap")
        thump = _sine_wave(120.0, dur_s=0.05, amp=0.8)
        self.assertEqual(ad.classify_impulse(thump)["kind"], "rejected_thump")
        self.assertIsNone(ad.process_frame(snap, now_s=1.0, tts_playing=True))

        # SSRF protection
        self.assertFalse(is_safe_public_url("http://127.0.0.1:8765/api/status")[0])
        self.assertFalse(is_safe_public_url("http://192.168.1.1/")[0])
        self.assertFalse(is_safe_public_url("file:///etc/passwd")[0])
        self.assertTrue(is_safe_public_url("https://example.com")[0])

        # ActionVerifier & SelfEvaluator honesty
        sim = make_verified_result(True, True, "completed_verified", simulated=True)
        self.assertEqual(sim["status"], "simulated")
        self.assertFalse(sim["verified"])
        self.assertFalse(verify_file_exists(self.data_dir / "nope.txt")["ok"])
        self.assertTrue(verify_clipboard_delta("a", "b")["verified"])
        self.assertFalse(verify_shell_result(1, "", "boom")["ok"])

        node = PlanNode(id="n1", title="Check", description="d", modality=ModalityLayer.CODE, max_retries=1)
        ev = evaluate_node_result(node, {"ok": False, "verified": False, "error": "permission denied"})
        self.assertTrue(ev["retry"])
        ev2 = evaluate_node_result(node, {"ok": False, "verified": False, "error": "permission denied"})
        self.assertEqual(node.action_status, ActionLifecycleStatus.FAILED)

        # Smart screenshot (synthetic in headless VM)
        ss = smart_screenshot("fullscreen", output_dir=str(self.data_dir / "shots"), allow_synthetic=True)
        self.assertTrue(ss["ok"] and Path(ss["path"]).exists())
        self.assertEqual(len(list_screenshots(str(self.data_dir / "shots"))), 1)


if __name__ == "__main__":
    unittest.main()
