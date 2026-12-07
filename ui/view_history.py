"""
Conversion History & Audit Log view — searchable, filterable, exportable
to CSV/JSON, with one-click Reveal / Open / Undo.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.history import HistoryEntry, HistoryStore
from core.pdf_engine import undo_unlock
from core.win_integration import open_file, reveal_in_explorer
from ui.widgets import StatCard, ToastBanner


class HistoryView(QWidget):
    def __init__(self, history: HistoryStore, parent=None):
        super().__init__(parent)
        self._history = history
        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        t = QLabel("History & Audit Log")
        t.setObjectName("pageTitle")
        sub = QLabel("Track every unlocked, protected, or failed PDF with one-click restore and CSV/JSON export.")
        sub.setObjectName("pageSubtitle")
        root.addWidget(t)
        root.addWidget(sub)

        self._toast = ToastBanner()
        root.addWidget(self._toast)

        # KPIs
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self._k_total = StatCard("Total Events", "0")
        self._k_unlocked = StatCard("Unlocked", "0", accent="#22c55e")
        self._k_protected = StatCard("Protected", "0", accent="#3b82f6")
        self._k_failed = StatCard("Failed / Errors", "0", accent="#ef4444")
        for c in (self._k_total, self._k_unlocked, self._k_protected, self._k_failed):
            kpi_row.addWidget(c, 1)
        root.addLayout(kpi_row)

        # Filter & Export bar
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter by filename or path…")
        self._search.textChanged.connect(self._render_table)

        self._status_filter = QComboBox()
        self._status_filter.addItem("All statuses", "")
        self._status_filter.addItem("Unlocked", "unlocked")
        self._status_filter.addItem("Owner Restricted Stripped", "restricted_stripped")
        self._status_filter.addItem("Protected / Encrypted", "locked")
        self._status_filter.addItem("Failed / Error", "failed")
        self._status_filter.currentIndexChanged.connect(self._render_table)

        self._chk_export_pwd = QCheckBox("Include passwords in export")

        btn_csv = QPushButton("Export CSV")
        btn_csv.setObjectName("secondaryBtn")
        btn_csv.clicked.connect(self._export_csv)
        btn_json = QPushButton("Export JSON")
        btn_json.setObjectName("secondaryBtn")
        btn_json.clicked.connect(self._export_json)
        btn_clear = QPushButton("Clear History")
        btn_clear.setObjectName("secondaryBtn")
        btn_clear.clicked.connect(self._clear_history)

        bar.addWidget(self._search, 1)
        bar.addWidget(self._status_filter)
        bar.addWidget(self._chk_export_pwd)
        bar.addWidget(btn_csv)
        bar.addWidget(btn_json)
        bar.addWidget(btn_clear)
        root.addLayout(bar)

        # Table
        self._table = QTableWidget()
        self._table.setColumnCount(7)
        self._table.setHorizontalHeaderLabels(
            ["Timestamp", "Mode", "Source File", "Status", "Encryption", "Output / Backup", "Actions"]
        )
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(2, 180)
        self._table.setColumnWidth(6, 175)
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.verticalHeader().setVisible(False)
        root.addWidget(self._table, 1)

    def refresh(self) -> None:
        st = self._history.stats()
        self._k_total.set_value(str(st["total"]))
        self._k_unlocked.set_value(str(st["unlocked"]))
        self._k_protected.set_value(str(st["protected"]))
        self._k_failed.set_value(str(st["failed"]))
        self._render_table()

    def _filtered_entries(self) -> list[HistoryEntry]:
        q = self._search.text().strip().lower()
        sf = self._status_filter.currentData() or ""
        out: list[HistoryEntry] = []
        for e in self._history.all_entries():
            if sf:
                if sf == "failed":
                    if e.status not in ("failed", "error"):
                        continue
                elif e.status != sf:
                    continue
            if q and q not in e.source_path.lower() and q not in e.output_path.lower():
                continue
            out.append(e)
        return out

    def _render_table(self) -> None:
        entries = self._filtered_entries()
        self._table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            self._table.setItem(r, 0, QTableWidgetItem(e.timestamp))
            m = QTableWidgetItem(e.mode)
            m.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(r, 1, m)

            s_item = QTableWidgetItem(e.source_name)
            s_item.setToolTip(e.source_path)
            self._table.setItem(r, 2, s_item)

            st_label = "Undone" if e.undone else e.status.replace("_", " ").title()
            st_item = QTableWidgetItem(st_label)
            st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if e.undone:
                st_item.setForeground(QColor("#f59e0b"))
            elif e.status in ("unlocked", "restricted_stripped"):
                st_item.setForeground(QColor("#22c55e"))
            elif e.status == "locked":
                st_item.setForeground(QColor("#3b82f6"))
            else:
                st_item.setForeground(QColor("#ef4444"))
            self._table.setItem(r, 3, st_item)

            enc = QTableWidgetItem(e.encryption or "—")
            enc.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(r, 4, enc)

            out_txt = e.output_name or e.note or "—"
            if e.backup_path:
                out_txt += f"  (orig -> {Path(e.backup_path).name})"
            o_item = QTableWidgetItem(out_txt)
            o_item.setToolTip(e.output_path or e.note)
            self._table.setItem(r, 5, o_item)

            box = QWidget()
            lay = QHBoxLayout(box)
            lay.setContentsMargins(4, 2, 4, 2)
            lay.setSpacing(4)
            if e.output_path and Path(e.output_path).exists() and not e.undone:
                b1 = QPushButton("Open")
                b1.setObjectName("tableBtn")
                b1.clicked.connect(lambda _=False, p=e.output_path: open_file(p))
                b2 = QPushButton("Folder")
                b2.setObjectName("tableBtn")
                b2.clicked.connect(lambda _=False, p=e.output_path: reveal_in_explorer(p))
                lay.addWidget(b1)
                lay.addWidget(b2)
            if e.backup_path and Path(e.backup_path).exists() and not e.undone:
                b3 = QPushButton("Undo")
                b3.setObjectName("tableBtn")
                b3.clicked.connect(lambda _=False, ent=e: self._undo_entry(ent))
                lay.addWidget(b3)
            self._table.setCellWidget(r, 6, box)
            self._table.setRowHeight(r, 34)

    def _undo_entry(self, entry: HistoryEntry) -> None:
        ok, msg = undo_unlock(entry.output_path, entry.backup_path, entry.source_path)
        if ok:
            self._history.mark_undone(entry.id)
            self.refresh()
            self._toast.show_message(msg, "warning")
        else:
            QMessageBox.warning(self, "Undo Failed", msg)

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export History CSV", str(Path.home() / "pdfpass_history.csv"), "CSV Files (*.csv)"
        )
        if not path:
            return
        n = self._history.export_csv(path, include_passwords=self._chk_export_pwd.isChecked())
        self._toast.show_message(f"Exported {n} records to {Path(path).name}.", "success")

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export History JSON", str(Path.home() / "pdfpass_history.json"), "JSON Files (*.json)"
        )
        if not path:
            return
        n = self._history.export_json(path, include_passwords=self._chk_export_pwd.isChecked())
        self._toast.show_message(f"Exported {n} records to {Path(path).name}.", "success")

    def _clear_history(self) -> None:
        ans = QMessageBox.question(self, "Clear History", "Clear all conversion history records?")
        if ans == QMessageBox.StandardButton.Yes:
            self._history.clear()
            self.refresh()
            self._toast.show_message("History cleared.", "info")
