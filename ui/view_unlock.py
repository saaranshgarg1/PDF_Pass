"""
Unlock Studio — primary workspace for adding PDFs, configuring output/rename
rules, cracking passwords with multi-threaded worker, and saving/undoing results.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import core.config as cfg
from core.history import HistoryStore
from core.naming import preview_plan
from core.pdf_engine import (
    check_pdf_status,
    format_size,
    save_unlocked_detail,
    undo_unlock,
)
from core.win_integration import open_file, reveal_in_explorer
from core.worker import BruteforceWorker
from ui.widgets import OutputConfigDialog, StatCard, ToastBanner, make_card


@dataclass
class QueueItem:
    path: str
    size_bytes: int = 0
    kind: str = "pending"        # pending | locked | owner_restricted | open | error
    encryption: str = "—"
    status: str = "Queued"
    password: str = ""
    output_path: str = ""
    backup_path: str = ""
    saved: bool = False
    undone: bool = False
    note: str = ""


class DropTableWidget(QTableWidget):
    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        paths: list[str] = []
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if not local:
                continue
            p = Path(local)
            if p.is_dir():
                for pdf in sorted(p.rglob("*.pdf")):
                    paths.append(str(pdf))
            elif p.is_file() and p.suffix.lower() == ".pdf":
                paths.append(str(p))
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()


class UnlockStudioView(QWidget):
    history_updated = Signal()
    open_passwords_requested = Signal()
    queue_count_changed = Signal(int)

    def __init__(self, history: HistoryStore, parent=None):
        super().__init__(parent)
        self._history = history
        self._items: list[QueueItem] = []
        self._path_to_row: dict[str, int] = {}
        self._worker: BruteforceWorker | None = None
        self._running = False
        self._batch_override_dir: str | None = None
        self._batch_index = 0
        self._reveal_passwords = not cfg.load_mask_passwords()
        self._clipboard_timer = QTimer(self)
        self._clipboard_timer.setSingleShot(True)
        self._clipboard_timer.timeout.connect(self._clear_clipboard_if_match)
        self._last_copied_pwd = ""

        self._setup_ui()
        self.refresh_config_summary()

    # ── UI Construction ────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # Header
        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        t = QLabel("Unlock Studio")
        t.setObjectName("pageTitle")
        sub = QLabel("Drop locked PDFs, configure where to save & how to rename, and unlock in bulk.")
        sub.setObjectName("pageSubtitle")
        title_col.addWidget(t)
        title_col.addWidget(sub)
        hdr.addLayout(title_col, 1)

        self._pwd_pill = QLabel("0 passwords")
        self._pwd_pill.setObjectName("pillAccent")
        self._btn_edit_pwds = QPushButton("Manage Passwords")
        self._btn_edit_pwds.setObjectName("secondaryBtn")
        self._btn_edit_pwds.clicked.connect(self.open_passwords_requested.emit)
        hdr.addWidget(self._pwd_pill)
        hdr.addWidget(self._btn_edit_pwds)
        root.addLayout(hdr)

        self._toast = ToastBanner()
        root.addWidget(self._toast)

        # KPI Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self._kpi_total = StatCard("Queued PDFs", "0")
        self._kpi_unlocked = StatCard("Unlocked", "0", accent="#22c55e")
        self._kpi_failed = StatCard("Failed", "0", accent="#ef4444")
        self._kpi_speed = StatCard("Speed", "—", accent="#3b82f6")
        for c in (self._kpi_total, self._kpi_unlocked, self._kpi_failed, self._kpi_speed):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        # Output & Rename Summary Bar (C1 & C2 right in the main workflow)
        out_card = make_card()
        out_lay = QHBoxLayout(out_card)
        out_lay.setContentsMargins(14, 10, 14, 10)
        out_lay.setSpacing(12)

        out_info = QVBoxLayout()
        out_info.setSpacing(2)
        self._lbl_loc = QLabel()
        self._lbl_loc.setStyleSheet("font-weight: 600;")
        self._lbl_naming = QLabel()
        self._lbl_naming.setObjectName("mutedLabel")
        self._lbl_preview = QLabel()
        self._lbl_preview.setObjectName("monoLabel")
        self._lbl_preview.setWordWrap(True)
        out_info.addWidget(self._lbl_loc)
        out_info.addWidget(self._lbl_naming)
        out_info.addWidget(self._lbl_preview)
        out_lay.addLayout(out_info, 1)

        out_actions = QVBoxLayout()
        out_actions.setSpacing(6)
        self._btn_cfg_out = QPushButton("Configure Output & Rename…")
        self._btn_cfg_out.setObjectName("accentOutlineBtn")
        self._btn_cfg_out.clicked.connect(self._open_output_dialog)
        self._chk_auto_save = QCheckBox("Auto-save when cracked")
        self._chk_auto_save.setChecked(True)
        out_actions.addWidget(self._btn_cfg_out)
        out_actions.addWidget(self._chk_auto_save)
        out_lay.addLayout(out_actions)
        root.addWidget(out_card)

        # Toolbar
        tb = QHBoxLayout()
        tb.setSpacing(8)
        self._btn_add_files = QPushButton("+ Add PDFs…")
        self._btn_add_files.clicked.connect(self._browse_files)
        self._btn_add_folder = QPushButton("Add Folder…")
        self._btn_add_folder.setObjectName("secondaryBtn")
        self._btn_add_folder.clicked.connect(self._browse_folder)
        self._btn_remove = QPushButton("Remove Selected")
        self._btn_remove.setObjectName("secondaryBtn")
        self._btn_remove.clicked.connect(self._remove_selected)
        self._btn_clear = QPushButton("Clear Queue")
        self._btn_clear.setObjectName("secondaryBtn")
        self._btn_clear.clicked.connect(self._clear_queue)

        self._chk_reveal = QCheckBox("Show passwords")
        self._chk_reveal.setChecked(self._reveal_passwords)
        self._chk_reveal.toggled.connect(self._on_reveal_toggled)

        tb.addWidget(self._btn_add_files)
        tb.addWidget(self._btn_add_folder)
        tb.addWidget(self._btn_remove)
        tb.addWidget(self._btn_clear)
        tb.addStretch()
        tb.addWidget(self._chk_reveal)
        root.addLayout(tb)

        # Queue Table (supports drag & drop)
        self._table = DropTableWidget()
        self._table.files_dropped.connect(self.add_pdfs)
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(
            ["PDF File", "Info", "Status", "Password", "Result / Output", "Actions"]
        )
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(0, 210)
        self._table.setColumnWidth(5, 190)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._show_row_menu)
        root.addWidget(self._table, 1)

        # Progress & Bottom Action Bar
        prog_row = QHBoxLayout()
        prog_row.setSpacing(10)
        self._progress = QProgressBar()
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        self._progress.setFormat("Drop PDF files onto the table or click + Add PDFs")
        self._lbl_telemetry = QLabel("")
        self._lbl_telemetry.setObjectName("mutedLabel")
        prog_row.addWidget(self._progress, 1)
        prog_row.addWidget(self._lbl_telemetry)
        root.addLayout(prog_row)

        act_row = QHBoxLayout()
        act_row.setSpacing(8)

        self._btn_start = QPushButton("Unlock All")
        self._btn_start.setMinimumWidth(140)
        self._btn_start.setMinimumHeight(36)
        self._btn_start.setEnabled(False)
        self._btn_start.clicked.connect(self._start_unlock)

        self._btn_pause = QPushButton("Pause")
        self._btn_pause.setObjectName("secondaryBtn")
        self._btn_pause.setMinimumHeight(36)
        self._btn_pause.setEnabled(False)
        self._btn_pause.clicked.connect(self._toggle_pause)

        self._btn_stop = QPushButton("Stop")
        self._btn_stop.setObjectName("dangerBtn")
        self._btn_stop.setMinimumHeight(36)
        self._btn_stop.setEnabled(False)
        self._btn_stop.clicked.connect(self._stop_unlock)

        self._btn_save_all = QPushButton("Save All Cracked")
        self._btn_save_all.setObjectName("successBtn")
        self._btn_save_all.setMinimumHeight(36)
        self._btn_save_all.hide()
        self._btn_save_all.clicked.connect(self._save_all_unsaved)

        self._btn_undo_all = QPushButton("Undo Last Batch")
        self._btn_undo_all.setObjectName("secondaryBtn")
        self._btn_undo_all.setMinimumHeight(36)
        self._btn_undo_all.hide()
        self._btn_undo_all.clicked.connect(self._undo_all_saved)

        act_row.addWidget(self._btn_start)
        act_row.addWidget(self._btn_pause)
        act_row.addWidget(self._btn_stop)
        act_row.addStretch()
        act_row.addWidget(self._btn_undo_all)
        act_row.addWidget(self._btn_save_all)
        root.addLayout(act_row)

    # ── Public API ──────────────────────────────────────────────────────────

    def refresh_config_summary(self) -> None:
        pwds = cfg.load_effective_passwords()
        if pwds:
            self._pwd_pill.setText(f"{len(pwds):,} passwords ready")
            self._pwd_pill.setObjectName("pillSuccess")
        else:
            self._pwd_pill.setText("No passwords configured")
            self._pwd_pill.setObjectName("pillWarning")
        self._pwd_pill.style().unpolish(self._pwd_pill)
        self._pwd_pill.style().polish(self._pwd_pill)

        s = cfg.load_output_settings()
        loc, naming = cfg.describe_output_settings(s)
        self._lbl_loc.setText(f"Save to: {loc}")
        self._lbl_naming.setText(f"Naming: {naming}")

        sample = self._items[0].path if self._items else str(Path.home() / "Documents" / "report.pdf")
        plan = preview_plan(sample, s)
        bkp_part = f" | Backup: {plan.backup_name}" if plan.backup_name else ""
        self._lbl_preview.setText(f"Example: {plan.source_name} -> {plan.output_name}{bkp_part}")

    def add_pdfs(self, paths: list[str]) -> int:
        added = 0
        for raw in paths:
            p = str(Path(raw).resolve())
            key = p.lower()
            if key in self._path_to_row:
                continue
            if not Path(p).is_file() or Path(p).suffix.lower() != ".pdf":
                continue

            size = 0
            try:
                size = Path(p).stat().st_size
            except OSError:
                pass

            kind, enc, err = check_pdf_status(p)
            status_map = {
                "locked": "Locked (Ready)",
                "owner_restricted": "Owner Restricted",
                "open": "Not Encrypted",
                "error": f"Error: {err[:36]}",
            }
            item = QueueItem(
                path=p,
                size_bytes=size,
                kind=kind,
                encryption=enc,
                status=status_map.get(kind, "Queued"),
                note=err,
            )
            row = len(self._items)
            self._items.append(item)
            self._path_to_row[key] = row
            self._table.insertRow(row)
            self._render_row(row)
            added += 1

        if added:
            self._update_kpis()
            self.refresh_config_summary()
            self._btn_start.setEnabled(not self._running and len(self._items) > 0)
            self.queue_count_changed.emit(len(self._items))
        return added

    def shutdown(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait(3000)

    # ── Queue Management ────────────────────────────────────────────────────

    def _browse_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select PDF Files", "", "PDF Files (*.pdf)"
        )
        if paths:
            self.add_pdfs(paths)

    def _browse_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Folder Containing PDFs")
        if not folder:
            return
        pdfs = [str(p) for p in sorted(Path(folder).rglob("*.pdf"))]
        added = self.add_pdfs(pdfs)
        if added == 0:
            self._toast.show_message("No new PDF files found in that folder.", "warning")

    def _remove_selected(self) -> None:
        if self._running:
            return
        rows = sorted({idx.row() for idx in self._table.selectedIndexes()}, reverse=True)
        for r in rows:
            self._items.pop(r)
            self._table.removeRow(r)
        self._rebuild_index()
        self._update_kpis()
        self.queue_count_changed.emit(len(self._items))

    def _clear_queue(self) -> None:
        if self._running:
            return
        self._items.clear()
        self._path_to_row.clear()
        self._table.setRowCount(0)
        self._btn_save_all.hide()
        self._btn_undo_all.hide()
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        self._progress.setFormat("Drop PDF files onto the table or click + Add PDFs")
        self._lbl_telemetry.setText("")
        self._update_kpis()
        self.queue_count_changed.emit(0)

    def _rebuild_index(self) -> None:
        self._path_to_row = {it.path.lower(): i for i, it in enumerate(self._items)}
        for i in range(len(self._items)):
            self._render_row(i)
        self._btn_start.setEnabled(not self._running and len(self._items) > 0)

    def _open_output_dialog(self) -> None:
        sample = self._items[0].path if self._items else None
        dlg = OutputConfigDialog(sample_source=sample, parent=self)
        if dlg.exec():
            self.refresh_config_summary()
            self._toast.show_message("Output location & rename settings saved.", "success")

    # ── Table Rendering ─────────────────────────────────────────────────────

    def _render_row(self, row: int) -> None:
        it = self._items[row]
        mono = QFont("Cascadia Code, Consolas, monospace", 9)

        # Col 0: Filename
        name_item = QTableWidgetItem(Path(it.path).name)
        name_item.setToolTip(it.path)
        self._table.setItem(row, 0, name_item)

        # Col 1: Encryption + Size
        info_txt = f"{it.encryption} · {format_size(it.size_bytes)}"
        info_item = QTableWidgetItem(info_txt)
        info_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self._table.setItem(row, 1, info_item)

        # Col 2: Status
        st_item = QTableWidgetItem(it.status)
        st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        st_lower = it.status.lower()
        if "saved" in st_lower or "cracked" in st_lower or "stripped" in st_lower:
            st_item.setForeground(QColor("#22c55e"))
        elif "fail" in st_lower or "error" in st_lower or "not found" in st_lower:
            st_item.setForeground(QColor("#ef4444"))
        elif "unlocking" in st_lower or "trying" in st_lower or "restricted" in st_lower:
            st_item.setForeground(QColor("#3b82f6"))
        elif "undone" in st_lower or "skipped" in st_lower:
            st_item.setForeground(QColor("#f59e0b"))
        self._table.setItem(row, 2, st_item)

        # Col 3: Password
        if it.password:
            shown = it.password if self._reveal_passwords else ("•" * min(12, max(6, len(it.password))))
        elif it.kind == "owner_restricted" and it.saved:
            shown = "(owner-only)"
        else:
            shown = "—"
        pwd_item = QTableWidgetItem(shown)
        pwd_item.setFont(mono)
        pwd_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self._table.setItem(row, 3, pwd_item)

        # Col 4: Result / Output
        if it.output_path:
            out_txt = Path(it.output_path).name
            if it.backup_path:
                out_txt += f"  (orig -> {Path(it.backup_path).name})"
            out_item = QTableWidgetItem(out_txt)
            out_item.setToolTip(
                f"Output: {it.output_path}" + (f"\nBackup: {it.backup_path}" if it.backup_path else "")
            )
        else:
            out_item = QTableWidgetItem(it.note or "—")
        self._table.setItem(row, 4, out_item)

        # Col 5: Actions widget
        self._table.setCellWidget(row, 5, self._build_row_actions(row))
        self._table.setRowHeight(row, 36)

    def _build_row_actions(self, row: int) -> QWidget:
        it = self._items[row]
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(4)

        if it.saved and it.output_path and not it.undone:
            b_open = QPushButton("Open")
            b_open.setObjectName("tableBtn")
            b_open.clicked.connect(lambda _=False, p=it.output_path: open_file(p))
            lay.addWidget(b_open)

            b_rev = QPushButton("Folder")
            b_rev.setObjectName("tableBtn")
            b_rev.clicked.connect(lambda _=False, p=it.output_path: reveal_in_explorer(p))
            lay.addWidget(b_rev)

            if it.backup_path:
                b_undo = QPushButton("Undo")
                b_undo.setObjectName("tableBtn")
                b_undo.clicked.connect(lambda _=False, r=row: self._undo_row(r))
                lay.addWidget(b_undo)
        elif (it.password or it.kind == "owner_restricted") and not it.saved and not self._running:
            b_save = QPushButton("Save Unlocked")
            b_save.setObjectName("tablePrimaryBtn")
            b_save.clicked.connect(lambda _=False, r=row: self._save_row(r))
            lay.addWidget(b_save)
        else:
            lbl = QLabel("—")
            lbl.setObjectName("mutedLabel")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(lbl)

        return box

    def _show_row_menu(self, pos) -> None:
        idx = self._table.indexAt(pos)
        if not idx.isValid():
            return
        row = idx.row()
        it = self._items[row]
        menu = QMenu(self)
        if it.password:
            act_cp = menu.addAction("Copy Password")
            act_cp.triggered.connect(lambda: self._copy_password(it.password))
        if it.output_path:
            act_open = menu.addAction("Open Unlocked PDF")
            act_open.triggered.connect(lambda: open_file(it.output_path))
            act_rev = menu.addAction("Reveal Output in Explorer")
            act_rev.triggered.connect(lambda: reveal_in_explorer(it.output_path))
        act_src = menu.addAction("Reveal Source in Explorer")
        act_src.triggered.connect(lambda: reveal_in_explorer(it.path))
        if it.saved and it.backup_path and not it.undone:
            act_undo = menu.addAction("Undo Unlock & Restore Original")
            act_undo.triggered.connect(lambda: self._undo_row(row))
        menu.exec(self._table.viewport().mapToGlobal(pos))

    def _on_reveal_toggled(self, checked: bool) -> None:
        self._reveal_passwords = checked
        for i in range(len(self._items)):
            self._render_row(i)

    def _copy_password(self, pwd: str) -> None:
        cb = QApplication.clipboard()
        cb.setText(pwd)
        self._last_copied_pwd = pwd
        secs = cfg.load_clipboard_clear_secs()
        if secs > 0:
            self._clipboard_timer.start(secs * 1000)
            self._toast.show_message(f"Password copied (auto-clears in {secs}s).", "info", 3000)
        else:
            self._toast.show_message("Password copied to clipboard.", "info", 2500)

    def _clear_clipboard_if_match(self) -> None:
        cb = QApplication.clipboard()
        if cb.text() == self._last_copied_pwd:
            cb.clear()
        self._last_copied_pwd = ""

    # ── Processing & Saving ─────────────────────────────────────────────────

    def _resolve_batch_ask_dir(self) -> bool:
        s = cfg.load_output_settings()
        if s["mode"] != "ask":
            self._batch_override_dir = None
            return True
        start_dir = cfg.load_last_ask_dir() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Choose Output Folder for This Batch", start_dir)
        if not folder:
            return False
        cfg.save_last_ask_dir(folder)
        self._batch_override_dir = folder
        return True

    def _start_unlock(self) -> None:
        if not self._items or self._running:
            return

        passwords = cfg.load_effective_passwords()
        has_locked = any(it.kind == "locked" for it in self._items)
        if has_locked and not passwords:
            QMessageBox.warning(
                self,
                "No Passwords Configured",
                "Your Password Vault is empty. Add passwords in the Passwords tab first.",
            )
            self.open_passwords_requested.emit()
            return

        if self._chk_auto_save.isChecked() and not self._resolve_batch_ask_dir():
            return

        targets = [it.path for it in self._items if not it.saved]
        if not targets:
            targets = [it.path for it in self._items]

        self._batch_index = 0
        self._running = True
        self._set_running_ui(True)
        self._progress.setRange(0, len(targets))
        self._progress.setValue(0)
        self._progress.setFormat(f"0 / {len(targets)} PDFs")

        self._worker = BruteforceWorker(
            targets,
            passwords,
            self,
            max_workers=cfg.load_worker_threads(),
            priority_passwords=cfg.load_recent_hit_passwords(),
            smart_cache=cfg.load_smart_password_cache(),
            strip_owner_restrictions=cfg.load_strip_owner_restrictions(),
        )
        self._worker.pdf_started.connect(self._on_pdf_started)
        self._worker.pdf_progress.connect(self._on_pdf_progress)
        self._worker.pdf_result_detail.connect(self._on_pdf_result_detail)
        self._worker.overall_progress.connect(self._on_overall_progress)
        self._worker.stats_updated.connect(self._on_stats_updated)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _toggle_pause(self) -> None:
        if not self._worker or not self._worker.isRunning():
            return
        if self._worker.is_paused:
            self._worker.resume()
            self._btn_pause.setText("Pause")
        else:
            self._worker.pause()
            self._btn_pause.setText("Resume")

    def _stop_unlock(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._btn_stop.setEnabled(False)

    def _set_running_ui(self, running: bool) -> None:
        self._btn_start.setEnabled(not running and len(self._items) > 0)
        self._btn_pause.setEnabled(running)
        self._btn_pause.setText("Pause")
        self._btn_stop.setEnabled(running)
        self._btn_add_files.setEnabled(not running)
        self._btn_add_folder.setEnabled(not running)
        self._btn_remove.setEnabled(not running)
        self._btn_clear.setEnabled(not running)
        self._btn_cfg_out.setEnabled(not running)

    def _on_pdf_started(self, path: str, total_pwds: int) -> None:
        row = self._path_to_row.get(path.lower())
        if row is not None:
            self._items[row].status = f"Trying 0/{total_pwds:,}…"
            self._render_row(row)

    def _on_pdf_progress(self, path: str, attempt: int) -> None:
        row = self._path_to_row.get(path.lower())
        if row is not None:
            self._items[row].status = f"Trying #{attempt:,}…"
            item = self._table.item(row, 2)
            if item:
                item.setText(self._items[row].status)

    def _on_pdf_result_detail(self, detail: dict[str, Any]) -> None:
        path = detail["path"]
        status = detail["status"]
        password = detail["password"]
        enc = detail["encryption"]
        err = detail["error"]

        row = self._path_to_row.get(path.lower())
        if row is None:
            return
        it = self._items[row]
        it.encryption = enc or it.encryption
        it.password = password

        if status in (BruteforceWorker.STATUS_CRACKED, BruteforceWorker.STATUS_OWNER_RESTRICTED):
            if password:
                cfg.record_hit_password(password)
            it.kind = "owner_restricted" if status == BruteforceWorker.STATUS_OWNER_RESTRICTED else "locked"
            if self._chk_auto_save.isChecked():
                self._save_row(row, silent=True)
            else:
                it.status = "Cracked (Ready)" if password else "Restricted (Ready)"
                self._render_row(row)
        elif status == BruteforceWorker.STATUS_NOT_ENCRYPTED:
            it.status = "Not Encrypted"
            it.note = "Already unlocked"
            self._render_row(row)
        elif status == BruteforceWorker.STATUS_ERROR:
            it.status = "Read Error"
            it.note = err
            self._render_row(row)
            self._history.add(
                source_path=path, status="error", encryption=enc, mode="batch", note=err
            )
            self.history_updated.emit()
        else:
            it.status = "Not Found"
            it.note = f"No match ({detail['attempts']:,} tried)"
            self._render_row(row)
            self._history.add(
                source_path=path, status="failed", encryption=enc, mode="batch", note=it.note
            )
            self.history_updated.emit()

        self._update_kpis()

    def _on_overall_progress(self, done: int, total: int) -> None:
        self._progress.setRange(0, max(1, total))
        self._progress.setValue(done)
        self._progress.setFormat(f"{done} / {total} PDFs")

    def _on_stats_updated(self, rate: float, elapsed: float, total_att: int) -> None:
        self._kpi_speed.set_value(f"{rate:,.0f}/s" if rate > 0 else "—")
        self._lbl_telemetry.setText(f"{total_att:,} attempts · {elapsed:.1f}s")

    def _on_finished(self) -> None:
        self._running = False
        self._set_running_ui(False)
        for i in range(len(self._items)):
            self._render_row(i)
        self._update_kpis()

        unsaved = sum(1 for it in self._items if (it.password or it.kind == "owner_restricted") and not it.saved)
        undoable = sum(1 for it in self._items if it.saved and it.backup_path and not it.undone)
        self._btn_save_all.setVisible(unsaved > 0)
        self._btn_save_all.setText(f"Save All Cracked ({unsaved})")
        self._btn_undo_all.setVisible(undoable > 0)

        saved_cnt = sum(1 for it in self._items if it.saved and not it.undone)
        self._toast.show_message(
            f"Batch finished — {saved_cnt} unlocked & saved.",
            "success" if saved_cnt else "info",
        )

    def _save_row(self, row: int, *, silent: bool = False) -> bool:
        it = self._items[row]
        s = cfg.load_output_settings()
        override = self._batch_override_dir
        if not silent and s["mode"] == "ask" and not override:
            if not self._resolve_batch_ask_dir():
                return False
            override = self._batch_override_dir

        self._batch_index += 1
        try:
            res = save_unlocked_detail(
                it.path,
                it.password,
                s,
                override_dir=override,
                index=self._batch_index,
            )
            if res.action == "skipped":
                it.status = "Skipped (Exists)"
                it.output_path = res.output_path
                it.note = "Skipped per conflict policy"
            else:
                it.saved = True
                it.undone = False
                it.output_path = res.output_path
                it.backup_path = res.backup_path or ""
                it.status = "Saved (Verified)" if res.verified else "Saved"
                hist_status = "restricted_stripped" if not it.password else "unlocked"
                self._history.add(
                    source_path=it.path,
                    output_path=res.output_path,
                    backup_path=res.backup_path or "",
                    status=hist_status,
                    password=it.password,
                    encryption=it.encryption,
                    mode="batch",
                )
                self.history_updated.emit()
            self._render_row(row)
            self._update_kpis()
            return True
        except Exception as exc:
            it.status = "Save Error"
            it.note = str(exc)
            self._render_row(row)
            if not silent:
                QMessageBox.critical(self, "Save Error", f"Failed to unlock {Path(it.path).name}:\n{exc}")
            return False

    def _save_all_unsaved(self) -> None:
        if not self._resolve_batch_ask_dir():
            return
        ok = 0
        for r, it in enumerate(self._items):
            if (it.password or it.kind == "owner_restricted") and not it.saved:
                if self._save_row(r, silent=True):
                    ok += 1
        self._btn_save_all.hide()
        undoable = sum(1 for it in self._items if it.saved and it.backup_path and not it.undone)
        self._btn_undo_all.setVisible(undoable > 0)
        self._toast.show_message(f"Saved {ok} unlocked PDF(s).", "success")

    def _undo_row(self, row: int) -> None:
        it = self._items[row]
        ok, msg = undo_unlock(it.output_path, it.backup_path, it.path)
        if ok:
            it.undone = True
            it.saved = False
            it.status = "Undone"
            it.note = msg
            self._render_row(row)
            self._update_kpis()
            self._toast.show_message(msg, "warning")
        else:
            QMessageBox.warning(self, "Undo Failed", msg)

    def _undo_all_saved(self) -> None:
        restored = 0
        for r, it in enumerate(self._items):
            if it.saved and it.backup_path and not it.undone:
                ok, _ = undo_unlock(it.output_path, it.backup_path, it.path)
                if ok:
                    it.undone = True
                    it.saved = False
                    it.status = "Undone"
                    self._render_row(r)
                    restored += 1
        self._btn_undo_all.hide()
        self._update_kpis()
        self._toast.show_message(f"Restored {restored} original PDF(s).", "warning")

    def _update_kpis(self) -> None:
        total = len(self._items)
        unlocked = sum(1 for it in self._items if it.saved and not it.undone)
        failed = sum(1 for it in self._items if it.status in ("Not Found", "Read Error", "Save Error"))
        self._kpi_total.set_value(str(total))
        self._kpi_unlocked.set_value(str(unlocked))
        self._kpi_failed.set_value(str(failed))
