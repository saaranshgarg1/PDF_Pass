"""
Persistent JSON conversion history and audit log with CSV/JSON export.
"""

from __future__ import annotations

import csv
import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QStandardPaths

MAX_HISTORY_ENTRIES = 1000


@dataclass
class HistoryEntry:
    id: str
    timestamp: str
    source_path: str
    output_path: str
    backup_path: str
    status: str            # unlocked | restricted_stripped | failed | skipped | error | locked
    password: str
    encryption: str
    mode: str              # quick | batch | hot_folder | tools
    note: str = ""
    undone: bool = False

    @property
    def source_name(self) -> str:
        return Path(self.source_path).name

    @property
    def output_name(self) -> str:
        return Path(self.output_path).name if self.output_path else ""


def default_history_path() -> Path:
    loc = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    base = Path(loc) if loc else (Path.home() / ".pdfpass")
    base.mkdir(parents=True, exist_ok=True)
    return base / "history.json"


class HistoryStore:
    """Thread-safe-enough single-process JSON-backed history store."""

    def __init__(self, file_path: Path | str | None = None):
        self._path = Path(file_path) if file_path else default_history_path()
        self._entries: list[HistoryEntry] = []
        self.load()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> list[HistoryEntry]:
        if not self._path.exists():
            self._entries = []
            return self._entries
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            items = raw if isinstance(raw, list) else []
            out: list[HistoryEntry] = []
            for d in items:
                if not isinstance(d, dict):
                    continue
                out.append(HistoryEntry(
                    id=str(d.get("id") or uuid.uuid4().hex[:12]),
                    timestamp=str(d.get("timestamp", "")),
                    source_path=str(d.get("source_path", "")),
                    output_path=str(d.get("output_path", "")),
                    backup_path=str(d.get("backup_path", "")),
                    status=str(d.get("status", "")),
                    password=str(d.get("password", "")),
                    encryption=str(d.get("encryption", "")),
                    mode=str(d.get("mode", "quick")),
                    note=str(d.get("note", "")),
                    undone=bool(d.get("undone", False)),
                ))
            self._entries = out[:MAX_HISTORY_ENTRIES]
        except Exception:
            self._entries = []
        return self._entries

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(e) for e in self._entries[:MAX_HISTORY_ENTRIES]]
        self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def add(
        self,
        *,
        source_path: str,
        output_path: str = "",
        backup_path: str = "",
        status: str,
        password: str = "",
        encryption: str = "",
        mode: str = "quick",
        note: str = "",
    ) -> HistoryEntry:
        entry = HistoryEntry(
            id=uuid.uuid4().hex[:12],
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            source_path=source_path,
            output_path=output_path,
            backup_path=backup_path or "",
            status=status,
            password=password,
            encryption=encryption,
            mode=mode,
            note=note,
            undone=False,
        )
        self._entries.insert(0, entry)
        if len(self._entries) > MAX_HISTORY_ENTRIES:
            self._entries = self._entries[:MAX_HISTORY_ENTRIES]
        self._save()
        return entry

    def all_entries(self) -> list[HistoryEntry]:
        return list(self._entries)

    def mark_undone(self, entry_id: str) -> bool:
        for e in self._entries:
            if e.id == entry_id:
                e.undone = True
                self._save()
                return True
        return False

    def clear(self) -> None:
        self._entries.clear()
        self._save()

    def stats(self) -> dict[str, int]:
        unlocked = sum(1 for e in self._entries if e.status in ("unlocked", "restricted_stripped") and not e.undone)
        failed = sum(1 for e in self._entries if e.status in ("failed", "error"))
        protected = sum(1 for e in self._entries if e.status == "locked")
        return {
            "total": len(self._entries),
            "unlocked": unlocked,
            "failed": failed,
            "protected": protected,
        }

    def export_csv(self, file_path: str, *, include_passwords: bool = False) -> int:
        fields = [
            "timestamp", "mode", "status", "encryption",
            "source_path", "output_path", "backup_path", "undone", "note",
        ]
        if include_passwords:
            fields.insert(4, "password")
        with open(file_path, "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for e in self._entries:
                row = asdict(e)
                if not include_passwords:
                    row.pop("password", None)
                writer.writerow({k: row.get(k, "") for k in fields})
        return len(self._entries)

    def export_json(self, file_path: str, *, include_passwords: bool = False) -> int:
        rows = []
        for e in self._entries:
            d = asdict(e)
            if not include_passwords:
                d["password"] = "[REDACTED]" if d["password"] else ""
            rows.append(d)
        Path(file_path).write_text(json.dumps(rows, indent=2), encoding="utf-8")
        return len(rows)
