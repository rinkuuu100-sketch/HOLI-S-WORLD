"""
Real-time persistent Gemini API RPM / RPD rate-limit tracker & auto-resume scheduler
(LOG-0018, LOG-0019, LOG-0020).
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GeminiRateLimiter:
    """Tracks rolling 60s RPM and daily RPD usage plus 429 cooldown windows."""

    def __init__(self, data_dir: Path | None = None, rpm_limit: int = 5, rpd_limit: int = 20) -> None:
        base_dir = Path(data_dir) if data_dir is not None else (Path.home() / ".holi")
        base_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = base_dir / "gemini_quota.json"
        self.rpm_limit = max(1, int(rpm_limit))
        self.rpd_limit = max(1, int(rpd_limit))
        self._lock = threading.RLock()
        self._day_key = self._today_key()
        self._day_count = 0
        self._minute_hits: list[float] = []
        self._cooldown_until: float = 0.0
        self._last_limit_reason: str = ""
        self._load()

    @staticmethod
    def _today_key() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _load(self) -> None:
        with self._lock:
            if not self.file_path.exists():
                return
            try:
                raw = json.loads(self.file_path.read_text(encoding="utf-8"))
                if raw.get("day_key") == self._today_key():
                    self._day_count = int(raw.get("day_count", 0))
                now = time.time()
                self._minute_hits = [float(t) for t in raw.get("minute_hits", []) if now - float(t) < 60.0]
                self._cooldown_until = float(raw.get("cooldown_until", 0.0)) if float(raw.get("cooldown_until", 0.0)) > now else 0.0
            except Exception:
                pass

    def _save(self) -> None:
        with self._lock:
            try:
                payload = {
                    "day_key": self._day_key,
                    "day_count": self._day_count,
                    "minute_hits": self._minute_hits[-200:],
                    "cooldown_until": self._cooldown_until,
                    "rpm_limit": self.rpm_limit,
                    "rpd_limit": self.rpd_limit,
                }
                tmp = self.file_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
                tmp.replace(self.file_path)
            except Exception:
                pass

    def update_limits(self, rpm_limit: int, rpd_limit: int) -> None:
        with self._lock:
            self.rpm_limit = max(1, int(rpm_limit))
            self.rpd_limit = max(1, int(rpd_limit))
            self._save()

    def _prune(self, now: float) -> None:
        tk = self._today_key()
        if tk != self._day_key:
            self._day_key = tk
            self._day_count = 0
        self._minute_hits = [t for t in self._minute_hits if now - t < 60.0]
        if self._cooldown_until <= now:
            self._cooldown_until = 0.0
            self._last_limit_reason = ""

    def record_request(self) -> dict[str, Any]:
        with self._lock:
            now = time.time()
            self._prune(now)
            self._minute_hits.append(now)
            self._day_count += 1
            self._save()
            return self.status()

    def record_rate_limit(self, retry_after_s: float = 0.0, reason: str = "429_rate_limit") -> float:
        """Record a 429 cooldown and return the exact seconds until auto-resume."""
        with self._lock:
            now = time.time()
            self._prune(now)
            if retry_after_s > 0:
                wait = min(300.0, max(5.0, float(retry_after_s)))
            elif self._minute_hits:
                oldest = min(self._minute_hits)
                wait = max(8.0, min(65.0, 62.0 - (now - oldest)))
            else:
                wait = 18.0
            self._cooldown_until = max(self._cooldown_until, now + wait)
            self._last_limit_reason = reason
            self._save()
            return round(self._cooldown_until - now, 1)

    def status(self) -> dict[str, Any]:
        with self._lock:
            now = time.time()
            self._prune(now)
            rpm_used = len(self._minute_hits)
            rpm_reset = 0.0
            if rpm_used >= self.rpm_limit and self._minute_hits:
                rpm_reset = max(0.0, round(60.0 - (now - min(self._minute_hits)), 1))
            cooldown_left = max(0.0, round(self._cooldown_until - now, 1))
            # Seconds until UTC midnight RPD reset
            dt_now = datetime.now(timezone.utc)
            rpd_reset = max(0, (24 * 3600) - (dt_now.hour * 3600 + dt_now.minute * 60 + dt_now.second))
            is_limited = cooldown_left > 0 or rpm_used >= self.rpm_limit or self._day_count >= self.rpd_limit
            return {
                "rpm_used": rpm_used,
                "rpm_limit": self.rpm_limit,
                "rpd_used": self._day_count,
                "rpd_limit": self.rpd_limit,
                "rpm_reset_in_s": rpm_reset,
                "rpd_reset_in_s": rpd_reset,
                "retry_after_s": max(cooldown_left, rpm_reset),
                "rate_limited": is_limited,
                "reason": self._last_limit_reason or ("rpd_limit" if self._day_count >= self.rpd_limit else ("rpm_limit" if rpm_used >= self.rpm_limit else "")),
                "day_key": self._day_key,
            }
