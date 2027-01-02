"""Safe Google Drive Memory & Notes Backup/Sync (WAL-safe SQLite backup + JSON + SHA-256 + optional AES-256-GCM)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from holi import __version__


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_google_drive_folder() -> Path | None:
    """Auto-detect Google Drive for Desktop folder on Windows 10/11 x64."""
    candidates: list[Path] = []
    for drive in ("G", "H", "I", "F", "E", "D"):
        candidates.append(Path(f"{drive}:/My Drive"))
    userprofile = os.environ.get("USERPROFILE", "")
    if userprofile:
        candidates.append(Path(userprofile) / "Google Drive" / "My Drive")
        candidates.append(Path(userprofile) / "Google Drive")
    for c in candidates:
        try:
            if c.exists() and c.is_dir():
                return c / "Holi-Memory-Backup"
        except Exception:
            continue
    return None


def _encrypt_bytes_aes_gcm(data: bytes, passphrase: str) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    salt = os.urandom(16)
    nonce = os.urandom(12)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000)
    key = kdf.derive(passphrase.encode("utf-8"))
    ct = AESGCM(key).encrypt(nonce, data, b"holi-backup-v1")
    return b"HOLIBAK1" + salt + nonce + ct


def _decrypt_bytes_aes_gcm(blob: bytes, passphrase: str) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    if not blob.startswith(b"HOLIBAK1") or len(blob) < 36:
        raise ValueError("Invalid encrypted Holi backup file.")
    salt = blob[8:24]
    nonce = blob[24:36]
    ct = blob[36:]
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000)
    key = kdf.derive(passphrase.encode("utf-8"))
    return AESGCM(key).decrypt(nonce, ct, b"holi-backup-v1")


class DriveSyncManager:
    """WAL-safe snapshot sync to Google Drive for Desktop or any custom folder."""

    def __init__(
        self,
        data_dir: Path,
        storage: Any,
        ltm: Any,
        notes_store: Any = None,
        config_store: Any = None,
        max_snapshots: int = 10,
    ) -> None:
        self.data_dir = data_dir
        self.storage = storage
        self.ltm = ltm
        self.notes_store = notes_store
        self.config_store = config_store
        self.max_snapshots = max_snapshots
        self._lock = threading.Lock()
        self._debounce_timer: threading.Timer | None = None
        self.last_sync_at: str | None = None
        self.last_sha256: str = ""
        self.last_error: str = ""

    def active_folder(self) -> Path | None:
        configured = ""
        if self.config_store:
            configured = str(getattr(self.config_store.config, "drive_sync_folder", "") or "").strip()
        if configured:
            return Path(configured)
        return detect_google_drive_folder()

    def status(self) -> dict[str, Any]:
        detected = detect_google_drive_folder()
        active = self.active_folder()
        snaps = self.list_snapshots() if active and active.exists() else []
        cfg = self.config_store.config if self.config_store else None
        return {
            "enabled": bool(getattr(cfg, "drive_sync_enabled", True)),
            "auto_detected_folder": str(detected) if detected else "",
            "active_folder": str(active) if active else "",
            "configured_folder": str(getattr(cfg, "drive_sync_folder", "") or ""),
            "interval_minutes": int(getattr(cfg, "drive_sync_interval_minutes", 15)),
            "include_never_share": bool(getattr(cfg, "drive_sync_include_never_share", False)),
            "encrypt_enabled": bool(getattr(cfg, "drive_sync_encrypt", False)),
            "last_sync_at": self.last_sync_at,
            "last_sha256": self.last_sha256,
            "snapshot_count": len(snaps),
            "last_error": self.last_error,
        }

    def schedule_debounced_sync(self, delay_s: float = 60.0) -> None:
        if self.config_store and not getattr(self.config_store.config, "drive_sync_enabled", True):
            return
        with self._lock:
            if self._debounce_timer:
                self._debounce_timer.cancel()
            self._debounce_timer = threading.Timer(delay_s, lambda: self.sync_now())
            self._debounce_timer.daemon = True
            self._debounce_timer.start()

    def sync_now(self, target_dir: Path | None = None, passphrase: str = "") -> dict[str, Any]:
        folder = target_dir or self.active_folder()
        if not folder:
            self.last_error = "No Google Drive or custom backup folder configured."
            return {"ok": False, "error": self.last_error}

        try:
            folder.mkdir(parents=True, exist_ok=True)
            snaps_dir = folder / "snapshots"
            snaps_dir.mkdir(parents=True, exist_ok=True)

            cfg = self.config_store.config if self.config_store else None
            include_never_share = bool(getattr(cfg, "drive_sync_include_never_share", False))
            encrypt_mode = bool(passphrase) and bool(getattr(cfg, "drive_sync_encrypt", False) or passphrase)

            # 1) Atomic WAL-safe SQLite backup written to temp then replaced
            tmp_db = folder / ".holi-ltm-snapshot.tmp.db"
            final_db = folder / "holi-ltm-snapshot.db"
            self.storage.backup_to(tmp_db)
            tmp_db.replace(final_db)

            # 2) Portable JSON export — API keys / config secrets are NEVER exported
            ltm_export = self.ltm.export_all(include_never_share=include_never_share)
            notes_export = self.notes_store.export_all(include_locked=False) if self.notes_store else {}
            custom_inst = self.storage.get_user_instruction("custom_instructions", "")
            portable_payload = {
                "schema_version": __version__,
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "api_keys_exported": False,
                "custom_instructions": custom_inst,
                "pinned_notes": self.storage.list_notes(),
                "agent_playbooks": [m.model_dump() for m in self.storage.list_memories()],
                **ltm_export,
                **notes_export,
            }
            tmp_json = folder / ".holi-ltm-backup.tmp.json"
            final_json = folder / "holi-ltm-backup.json"
            json_bytes = json.dumps(portable_payload, ensure_ascii=False, indent=2).encode("utf-8")

            encrypted_file = ""
            if encrypt_mode:
                enc_bytes = _encrypt_bytes_aes_gcm(json_bytes, passphrase)
                enc_path = folder / "holi-ltm-backup.holibak"
                enc_path.write_bytes(enc_bytes)
                encrypted_file = enc_path.name
                # Never leave plaintext JSON when encrypted mode is requested
                if final_json.exists():
                    final_json.unlink()
                json_hash = _sha256_file(enc_path)
            else:
                tmp_json.write_bytes(json_bytes)
                tmp_json.replace(final_json)
                json_hash = _sha256_file(final_json)

            # 3) Mirror note attachments if present
            if self.notes_store and self.notes_store.attachments_dir.exists():
                att_dest = folder / "note_attachments"
                att_dest.mkdir(parents=True, exist_ok=True)
                for src in self.notes_store.attachments_dir.iterdir():
                    if src.is_file():
                        dst = att_dest / src.name
                        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                            shutil.copy2(src, dst)

            db_hash = _sha256_file(final_db)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            manifest = {
                "schema_version": __version__,
                "synced_at": datetime.now(timezone.utc).isoformat(),
                "snapshot_name": f"snapshot-{stamp}",
                "encrypted": encrypt_mode,
                "encrypted_file": encrypted_file,
                "db_sha256": db_hash,
                "json_sha256": json_hash,
                "counts": {
                    "ltm_memories": len(ltm_export.get("ltm_memories", [])),
                    "ltm_entities": len(ltm_export.get("ltm_entities", [])),
                    "rich_notes": len(notes_export.get("rich_notes", [])),
                    "pinned_notes": len(portable_payload["pinned_notes"]),
                },
            }
            (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            # 4) Rolling snapshot retention (latest N)
            snap_dir = snaps_dir / f"snapshot-{stamp}"
            snap_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(final_db, snap_dir / "holi-ltm-snapshot.db")
            if encrypt_mode and encrypted_file:
                shutil.copy2(folder / encrypted_file, snap_dir / encrypted_file)
            else:
                shutil.copy2(final_json, snap_dir / "holi-ltm-backup.json")
            (snap_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            existing_snaps = sorted([p for p in snaps_dir.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)
            for old in existing_snaps[self.max_snapshots:]:
                shutil.rmtree(old, ignore_errors=True)

            self.last_sync_at = manifest["synced_at"]
            self.last_sha256 = db_hash
            self.last_error = ""
            return {"ok": True, "folder": str(folder), "manifest": manifest}
        except Exception as exc:
            self.last_error = str(exc)[:300]
            return {"ok": False, "error": self.last_error}

    def list_snapshots(self, target_dir: Path | None = None) -> list[dict[str, Any]]:
        folder = target_dir or self.active_folder()
        if not folder or not (folder / "snapshots").exists():
            return []
        snaps = []
        for p in sorted((folder / "snapshots").iterdir(), key=lambda x: x.name, reverse=True):
            if not p.is_dir():
                continue
            mf = p / "manifest.json"
            if mf.exists():
                try:
                    m = json.loads(mf.read_text(encoding="utf-8"))
                    snaps.append({"name": p.name, **m})
                except Exception:
                    snaps.append({"name": p.name, "corrupt": True})
        return snaps

    def restore(self, snapshot_name: str = "", mode: str = "merge", target_dir: Path | None = None, passphrase: str = "") -> dict[str, Any]:
        folder = target_dir or self.active_folder()
        if not folder:
            return {"ok": False, "error": "No backup folder configured."}
        src_dir = (folder / "snapshots" / snapshot_name) if snapshot_name else folder
        mf_path = src_dir / "manifest.json"
        if not mf_path.exists():
            return {"ok": False, "error": f"manifest.json not found in {src_dir}"}

        manifest = json.loads(mf_path.read_text(encoding="utf-8"))
        # Verify checksum before reading anything!
        if manifest.get("encrypted"):
            enc_path = src_dir / (manifest.get("encrypted_file") or "holi-ltm-backup.holibak")
            if not enc_path.exists():
                return {"ok": False, "error": "Encrypted backup file missing."}
            if _sha256_file(enc_path) != manifest.get("json_sha256"):
                return {"ok": False, "error": "Backup checksum mismatch (corrupt encrypted backup rejected)."}
            if not passphrase:
                return {"ok": False, "error": "Passphrase required to decrypt .holibak backup."}
            payload = json.loads(_decrypt_bytes_aes_gcm(enc_path.read_bytes(), passphrase).decode("utf-8"))
        else:
            jp = src_dir / "holi-ltm-backup.json"
            if not jp.exists():
                return {"ok": False, "error": "Backup JSON missing."}
            if _sha256_file(jp) != manifest.get("json_sha256"):
                return {"ok": False, "error": "Backup checksum mismatch (corrupt backup rejected)."}
            payload = json.loads(jp.read_text(encoding="utf-8"))

        # Always create a local pre-restore safety snapshot first!
        safety_dir = self.data_dir / "backups"
        safety_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        safety_file = safety_dir / f"pre-restore-{stamp}.db"
        self.storage.backup_to(safety_file)

        restored_counts = self.ltm.import_all(payload, mode="replace" if mode == "replace" else "merge")
        if payload.get("custom_instructions") and mode in {"merge", "replace"}:
            self.storage.set_user_instruction("custom_instructions", str(payload["custom_instructions"]))
        for pn in payload.get("pinned_notes", []):
            if pn.get("url"):
                self.storage.add_note(
                    title=pn.get("title", ""), url=pn["url"], domain=pn.get("domain", ""),
                    category=pn.get("category", "web"), snippet=pn.get("snippet", ""),
                )
        return {
            "ok": True,
            "mode": mode,
            "pre_restore_backup": str(safety_file),
            "restored_counts": restored_counts,
        }
