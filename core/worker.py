"""
Multi-threaded PDF password cracking worker with:
  - Smart password hit-cache prioritization (last cracked passwords tried first)
  - Owner-password-only restriction detection
  - Pause / resume / cancel
  - Live speed (attempts/sec), elapsed time, and ETA telemetry
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from PySide6.QtCore import QThread, Signal

from core.password_gen import deduplicate_passwords
from core.pdf_engine import check_pdf_status, try_password


class BruteforceWorker(QThread):
    STATUS_CRACKED = "cracked"
    STATUS_FAILED = "failed"
    STATUS_NOT_ENCRYPTED = "not_encrypted"
    STATUS_OWNER_RESTRICTED = "owner_restricted"
    STATUS_ERROR = "error"

    pdf_started = Signal(str, int)        # path, total_passwords
    pdf_progress = Signal(str, int)       # path, attempt_num (throttled)
    pdf_result = Signal(str, str, str)    # path, status, password
    pdf_result_detail = Signal(dict)      # rich dict with encryption, attempts, elapsed, error
    overall_progress = Signal(int, int)   # completed, total
    stats_updated = Signal(float, float, int)  # attempts_per_sec, elapsed_sec, total_attempts
    finished = Signal()

    def __init__(
        self,
        pdf_paths: list[str],
        passwords: list[str],
        parent=None,
        *,
        max_workers: int = 1,
        priority_passwords: list[str] | None = None,
        smart_cache: bool = True,
        strip_owner_restrictions: bool = True,
    ):
        super().__init__(parent)
        self.pdf_paths = list(pdf_paths)
        self.passwords = deduplicate_passwords(passwords, preserve_order=True)
        self.max_workers = max(1, min(16, int(max_workers)))
        self.smart_cache = smart_cache
        self.strip_owner_restrictions = strip_owner_restrictions

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = running, clear = paused

        self._lock = threading.Lock()
        self._hit_cache: list[str] = deduplicate_passwords(priority_passwords or [], preserve_order=True)
        self._completed = 0
        self._total_attempts = 0
        self._start_time = 0.0
        self._last_stats_emit = 0.0

    # ── Control API ───────────────────────────────────────────────────────────

    def stop(self) -> None:
        self._stop_event.set()
        self._pause_event.set()  # unblock if paused

    def pause(self) -> None:
        self._pause_event.clear()

    def resume(self) -> None:
        self._pause_event.set()

    @property
    def is_paused(self) -> bool:
        return not self._pause_event.is_set()

    @property
    def is_stopped(self) -> bool:
        return self._stop_event.is_set()

    # ── Internals ─────────────────────────────────────────────────────────────

    def _ordered_passwords(self) -> list[str]:
        if not self.smart_cache:
            return self.passwords
        with self._lock:
            hits = list(self._hit_cache)
        if not hits:
            return self.passwords
        hit_set = set(hits)
        return hits + [p for p in self.passwords if p not in hit_set]

    def _record_hit(self, password: str) -> None:
        if not self.smart_cache or not password:
            return
        with self._lock:
            if password in self._hit_cache:
                self._hit_cache.remove(password)
            self._hit_cache.insert(0, password)

    def _bump_attempts(self, delta: int) -> None:
        now = time.monotonic()
        with self._lock:
            self._total_attempts += delta
            if now - self._last_stats_emit >= 0.25:
                elapsed = max(0.001, now - self._start_time)
                rate = self._total_attempts / elapsed
                total_att = self._total_attempts
                self._last_stats_emit = now
                self.stats_updated.emit(rate, elapsed, total_att)

    def _process_one(self, path: str, total_files: int) -> None:
        if self._stop_event.is_set():
            return
        self._pause_event.wait()
        if self._stop_event.is_set():
            return

        t0 = time.monotonic()
        kind, enc_label, err_msg = check_pdf_status(path)

        if kind == "error":
            self._emit_result(path, self.STATUS_ERROR, "", enc_label, 0, time.monotonic() - t0, err_msg, total_files)
            return

        if kind == "open":
            self._emit_result(path, self.STATUS_NOT_ENCRYPTED, "", "None", 0, time.monotonic() - t0, "", total_files)
            return

        if kind == "owner_restricted":
            status = (
                self.STATUS_OWNER_RESTRICTED
                if self.strip_owner_restrictions
                else self.STATUS_NOT_ENCRYPTED
            )
            self._emit_result(path, status, "", enc_label, 0, time.monotonic() - t0, "", total_files)
            return

        # Locked — requires user password
        candidates = self._ordered_passwords()
        total_pwds = len(candidates)
        self.pdf_started.emit(path, total_pwds)

        found_pwd = ""
        attempts = 0
        pending_bump = 0
        throttle = 25 if total_pwds < 1000 else 50

        for j, pwd in enumerate(candidates):
            if self._stop_event.is_set():
                break
            if not self._pause_event.is_set():
                self._pause_event.wait()
                if self._stop_event.is_set():
                    break

            attempts = j + 1
            pending_bump += 1
            if j % throttle == 0:
                self.pdf_progress.emit(path, attempts)
                self._bump_attempts(pending_bump)
                pending_bump = 0

            if try_password(path, pwd):
                found_pwd = pwd
                self._record_hit(pwd)
                break

        if pending_bump:
            self._bump_attempts(pending_bump)

        if self._stop_event.is_set() and not found_pwd:
            return

        elapsed = time.monotonic() - t0
        if found_pwd:
            self._emit_result(path, self.STATUS_CRACKED, found_pwd, enc_label, attempts, elapsed, "", total_files)
        else:
            self._emit_result(path, self.STATUS_FAILED, "", enc_label, attempts, elapsed, "", total_files)

    def _emit_result(
        self,
        path: str,
        status: str,
        password: str,
        enc_label: str,
        attempts: int,
        elapsed: float,
        error: str,
        total_files: int,
    ) -> None:
        detail = {
            "path": path,
            "status": status,
            "password": password,
            "encryption": enc_label,
            "attempts": attempts,
            "elapsed": elapsed,
            "error": error,
        }
        self.pdf_result_detail.emit(detail)
        self.pdf_result.emit(path, status, password)
        with self._lock:
            self._completed += 1
            done = self._completed
        self.overall_progress.emit(done, total_files)

    def run(self) -> None:
        total = len(self.pdf_paths)
        self._start_time = time.monotonic()
        self._last_stats_emit = self._start_time

        if total == 0:
            self.finished.emit()
            return

        workers = min(self.max_workers, total)
        if workers <= 1:
            for path in self.pdf_paths:
                if self._stop_event.is_set():
                    break
                self._process_one(path, total)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [pool.submit(self._process_one, p, total) for p in self.pdf_paths]
                for f in as_completed(futures):
                    try:
                        f.result()
                    except Exception:
                        pass

        elapsed = max(0.001, time.monotonic() - self._start_time)
        with self._lock:
            att = self._total_attempts
        self.stats_updated.emit(att / elapsed, elapsed, att)
        self.finished.emit()
