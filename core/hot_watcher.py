"""
HotWatcher — monitors a folder (and optionally subfolders) for new PDFs.

Improvements over naive QFileSystemWatcher:
  - Case-insensitive normalized path tracking (critical on Windows)
  - Optional recursive subfolder monitoring
  - File write-stability check (waits until file size stops growing so large
    browser downloads / Explorer copies are not opened mid-write)
  - Artifact suppression via mark_seen() so unlocked / _back files never loop
  - Periodic fallback scan every 4 seconds in case a network drive misses events
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal


def _norm(p: str | Path) -> str:
    try:
        return str(Path(p).resolve(strict=False)).lower()
    except OSError:
        return str(p).lower()


class HotWatcher(QObject):
    """Watches a directory tree and emits new_pdf_detected once a new PDF stabilizes."""

    new_pdf_detected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(self._on_dir_changed)

        self._watched_dir: str = ""
        self._recursive: bool = False
        self._watched_subdirs: list[str] = []
        self._seen: set[str] = set()          # normalized paths already queued/processed
        self._artifacts: set[str] = set()     # normalized paths of outputs/backups to ignore
        self._stabilizing: dict[str, tuple[int, int]] = {}  # raw_path -> (last_size, stable_ticks)

        self._stability_timer = QTimer(self)
        self._stability_timer.setInterval(450)
        self._stability_timer.timeout.connect(self._check_stabilizing)

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(4000)
        self._poll_timer.timeout.connect(self._poll_scan)

    # ── Public API ─────────────────────────────────────────────────────────

    def start(
        self,
        path: str,
        *,
        recursive: bool = False,
        ignore_paths: list[str] | set[str] | None = None,
    ) -> None:
        self.stop()
        if not path or not Path(path).is_dir():
            return
        self._watched_dir = str(Path(path).resolve())
        self._recursive = recursive
        if ignore_paths:
            for ip in ignore_paths:
                if ip:
                    norm = _norm(ip)
                    self._artifacts.add(norm)
                    self._seen.add(norm)
        self._sync_watched_dirs()
        self._poll_timer.start()
        # Pick up existing PDFs immediately without filtering by timestamp
        self._scan_for_new()

    def set_directory(self, path: str, *, recursive: bool = False) -> None:
        self.start(path, recursive=recursive)

    def stop(self) -> None:
        if self._watched_subdirs:
            try:
                self._watcher.removePaths(self._watched_subdirs)
            except Exception:
                pass
        self._watched_subdirs.clear()
        self._watched_dir = ""
        self._seen.clear()
        self._artifacts.clear()
        self._stabilizing.clear()
        self._stability_timer.stop()
        self._poll_timer.stop()

    def mark_seen(self, path: str) -> None:
        """Mark a created artifact (unlocked copy or backup) so it won't re-trigger."""
        if path:
            norm = _norm(path)
            self._artifacts.add(norm)
            self._seen.add(norm)

    def rescan_existing(self) -> int:
        """Queue all PDFs currently inside the watched directory (ignoring temp files)."""
        if not self._watched_dir:
            return 0
        files = sorted(self._snapshot(self._watched_dir))
        count = 0
        for f in files:
            self._seen.add(_norm(f))
            if f not in self._stabilizing:
                self._stabilizing[f] = (-1, 0)
                count += 1
        if self._stabilizing and not self._stability_timer.isActive():
            self._stability_timer.start()
        return count

    @property
    def watched_dir(self) -> str:
        return self._watched_dir

    @property
    def is_active(self) -> bool:
        return bool(self._watched_dir)

    # ── Internals ──────────────────────────────────────────────────────────

    def _sync_watched_dirs(self) -> None:
        if not self._watched_dir:
            return
        root = Path(self._watched_dir)
        desired: list[str] = []
        if root.is_dir():
            desired.append(str(root))
            if self._recursive:
                try:
                    for sub in root.rglob("*"):
                        if sub.is_dir() and not sub.name.startswith("."):
                            desired.append(str(sub))
                except OSError:
                    pass
        current = set(self._watched_subdirs)
        target = set(desired)
        to_remove = list(current - target)
        to_add = list(target - current)
        if to_remove:
            self._watcher.removePaths(to_remove)
        if to_add:
            self._watcher.addPaths(to_add)
        self._watched_subdirs = desired

    def _snapshot(self, directory: str) -> list[str]:
        root = Path(directory)
        if not root.is_dir():
            return []
        found: list[str] = []
        try:
            it = root.rglob("*") if self._recursive else root.iterdir()
            for p in it:
                if (
                    p.is_file()
                    and p.suffix.lower() == ".pdf"
                    and not p.name.startswith(".pdfpass_")
                    and not p.name.endswith(".tmp.pdf")
                ):
                    found.append(str(p))
        except OSError:
            pass
        return found

    def _on_dir_changed(self, _changed: str) -> None:
        if self._recursive:
            self._sync_watched_dirs()
        self._scan_for_new()

    def _poll_scan(self) -> None:
        if not self._watched_dir:
            return
        if not Path(self._watched_dir).is_dir():
            return
        if self._recursive:
            self._sync_watched_dirs()
        self._scan_for_new()

    def _scan_for_new(self) -> None:
        files = self._snapshot(self._watched_dir)
        present = {_norm(f) for f in files}
        # Prune deleted files so re-adding a file with the same name is detected
        self._seen &= present
        self._artifacts &= present

        for f in sorted(files):
            nf = _norm(f)
            if nf not in self._seen:
                self._seen.add(nf)
                self._stabilizing[f] = (-1, 0)
        if self._stabilizing and not self._stability_timer.isActive():
            self._stability_timer.start()

    def _check_stabilizing(self) -> None:
        ready: list[str] = []
        gone: list[str] = []
        for path, (prev_size, ticks) in list(self._stabilizing.items()):
            p = Path(path)
            if not p.exists():
                gone.append(path)
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if size > 0 and size == prev_size:
                if ticks >= 1:
                    ready.append(path)
                else:
                    self._stabilizing[path] = (size, ticks + 1)
            else:
                self._stabilizing[path] = (size, 0)

        for path in gone:
            self._stabilizing.pop(path, None)
        for path in ready:
            self._stabilizing.pop(path, None)
            self.new_pdf_detected.emit(path)

        if not self._stabilizing:
            self._stability_timer.stop()
