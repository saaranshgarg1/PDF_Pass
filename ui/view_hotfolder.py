"""
Hot Folder Monitor view — watch a folder (optionally recursive) and auto-unlock
any new PDFs using the configured password vault and output/rename rules.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import core.config as cfg
from core.win_integration import open_file, reveal_in_explorer
from ui.widgets import ToastBanner, make_card


class HotFolderView(QWidget):
    config_changed = Signal()
    rescan_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self.load_from_config()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel("Hot Folder Monitor")
        t.setObjectName("pageTitle")
        sub = QLabel("Automatically unlock any PDF dropped into a watched folder using your vault and rename rules.")
        sub.setObjectName("pageSubtitle")
        col.addWidget(t)
        col.addWidget(sub)
        hdr.addLayout(col, 1)

        self._status_pill = QLabel("Inactive")
        self._status_pill.setObjectName("pillWarning")
        hdr.addWidget(self._status_pill)
        root.addLayout(hdr)

        self._toast = ToastBanner()
        root.addWidget(self._toast)

        # Config card
        card = make_card()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        self._chk_enabled = QCheckBox("Enable Hot Folder automatic monitoring")
        cl.addWidget(self._chk_enabled)

        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self._dir_edit = QLineEdit()
        self._dir_edit.setProperty("mono", True)
        self._dir_edit.setPlaceholderText("Select a folder to watch for new PDFs…")
        btn_browse = QPushButton("Browse…")
        btn_browse.setObjectName("accentOutlineBtn")
        btn_browse.clicked.connect(self._browse_dir)
        btn_open = QPushButton("Open Folder")
        btn_open.setObjectName("secondaryBtn")
        btn_open.clicked.connect(self._open_folder)
        path_row.addWidget(self._dir_edit, 1)
        path_row.addWidget(btn_browse)
        path_row.addWidget(btn_open)
        cl.addLayout(path_row)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(16)
        self._chk_recursive = QCheckBox("Watch subfolders recursively")
        self._chk_notify = QCheckBox("Show tray notification when unlocked")
        opts_row.addWidget(self._chk_recursive)
        opts_row.addWidget(self._chk_notify)
        opts_row.addStretch()
        cl.addLayout(opts_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self._btn_apply = QPushButton("Save & Apply Watcher")
        self._btn_apply.clicked.connect(self._save_and_apply)
        self._btn_rescan = QPushButton("Scan Existing PDFs Now")
        self._btn_rescan.setObjectName("secondaryBtn")
        self._btn_rescan.clicked.connect(self.rescan_requested.emit)
        btn_row.addWidget(self._btn_apply)
        btn_row.addWidget(self._btn_rescan)
        btn_row.addStretch()
        cl.addLayout(btn_row)

        root.addWidget(card)

        # Live activity log table
        log_hdr = QHBoxLayout()
        lbl = QLabel("Live Hot Folder Activity")
        lbl.setObjectName("sectionTitle")
        btn_clear = QPushButton("Clear Log")
        btn_clear.setObjectName("secondaryBtn")
        btn_clear.clicked.connect(lambda: self._table.setRowCount(0))
        log_hdr.addWidget(lbl)
        log_hdr.addStretch()
        log_hdr.addWidget(btn_clear)
        root.addLayout(log_hdr)

        self._table = QTableWidget()
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels(["Time", "Source File", "Status", "Output / Details", "Actions"])
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(1, 200)
        self._table.setColumnWidth(4, 140)
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.verticalHeader().setVisible(False)
        root.addWidget(self._table, 1)

    def load_from_config(self) -> None:
        self._chk_enabled.setChecked(cfg.load_hot_dir_enabled())
        self._dir_edit.setText(cfg.load_hot_dir_path())
        self._chk_recursive.setChecked(cfg.load_hot_dir_recursive())
        self._chk_notify.setChecked(cfg.load_hot_dir_notify())
        self._update_pill()

    def _update_pill(self) -> None:
        enabled = cfg.load_hot_dir_enabled()
        path = cfg.load_hot_dir_path()
        if enabled and path and Path(path).is_dir():
            self._status_pill.setText("Watching")
            self._status_pill.setObjectName("pillSuccess")
        elif enabled:
            self._status_pill.setText("Folder Not Set")
            self._status_pill.setObjectName("pillWarning")
        else:
            self._status_pill.setText("Inactive")
            self._status_pill.setObjectName("pillWarning")
        self._status_pill.style().unpolish(self._status_pill)
        self._status_pill.style().polish(self._status_pill)

    def _browse_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Hot Folder", self._dir_edit.text() or str(Path.home())
        )
        if folder:
            self._dir_edit.setText(folder)

    def _open_folder(self) -> None:
        p = self._dir_edit.text().strip()
        if p and Path(p).is_dir():
            reveal_in_explorer(p)

    def _save_and_apply(self) -> None:
        cfg.save_hot_dir_enabled(self._chk_enabled.isChecked())
        cfg.save_hot_dir_path(self._dir_edit.text().strip())
        cfg.save_hot_dir_recursive(self._chk_recursive.isChecked())
        cfg.save_hot_dir_notify(self._chk_notify.isChecked())
        self._update_pill()
        self.config_changed.emit()
        self._toast.show_message("Hot Folder settings applied.", "success")

    def add_event(self, source_path: str, status: str, detail: str, output_path: str = "") -> None:
        self._table.insertRow(0)
        ts = datetime.now().strftime("%H:%M:%S")
        self._table.setItem(0, 0, QTableWidgetItem(ts))

        src_item = QTableWidgetItem(Path(source_path).name)
        src_item.setToolTip(source_path)
        self._table.setItem(0, 1, src_item)

        st_item = QTableWidgetItem(status)
        st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        sl = status.lower()
        if "unlocked" in sl or "stripped" in sl:
            st_item.setForeground(QColor("#22c55e"))
        elif "fail" in sl or "error" in sl:
            st_item.setForeground(QColor("#ef4444"))
        else:
            st_item.setForeground(QColor("#3b82f6"))
        self._table.setItem(0, 2, st_item)

        det_item = QTableWidgetItem(detail)
        det_item.setToolTip(output_path or detail)
        self._table.setItem(0, 3, det_item)

        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(4)
        if output_path and Path(output_path).exists():
            b1 = QPushButton("Open")
            b1.setObjectName("tableBtn")
            b1.clicked.connect(lambda _=False, p=output_path: open_file(p))
            b2 = QPushButton("Folder")
            b2.setObjectName("tableBtn")
            b2.clicked.connect(lambda _=False, p=output_path: reveal_in_explorer(p))
            lay.addWidget(b1)
            lay.addWidget(b2)
        else:
            lbl = QLabel("—")
            lbl.setObjectName("mutedLabel")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(lbl)
        self._table.setCellWidget(0, 4, box)
        self._table.setRowHeight(0, 34)
