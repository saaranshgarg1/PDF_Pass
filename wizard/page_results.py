from pathlib import Path

from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
    QMessageBox, QAbstractItemView, QFrame, QGroupBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont

from core.pdf_engine import save_unlocked, resolve_output_path
import core.config as cfg
from core.worker import BruteforceWorker

_STATUS_META = {
    BruteforceWorker.STATUS_CRACKED:       ("✅  Cracked",         "#68d391"),
    BruteforceWorker.STATUS_FAILED:        ("🔴  Not Found",       "#fc8181"),
    BruteforceWorker.STATUS_NOT_ENCRYPTED: ("ℹ️  Not Encrypted",   "#a0aec0"),
    BruteforceWorker.STATUS_ERROR:         ("❌  Read Error",       "#fc8181"),
}

_ROW_DATA = Qt.ItemDataRole.UserRole


class ResultsPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Results")
        self.setSubTitle(
            "Processing complete. "
            "Review results and save unlocked PDFs using your configured output settings."
        )
        self._table: QTableWidget | None = None
        self._summary: QLabel | None = None
        self._btn_all: QPushButton | None = None
        self._out_info_label: QLabel | None = None
        self._layout_built = False

    def initializePage(self):
        if not self._layout_built:
            self._build_layout()
            self._layout_built = True
        self._refresh_output_info()
        self._populate()

    def _build_layout(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 8, 16, 8)

        # ── Summary row ───────────────────────────────────────────────────
        self._summary = QLabel()
        self._summary.setStyleSheet(
            "font-size: 11pt; font-weight: 700; color: #4f8ef7;"
        )
        layout.addWidget(self._summary)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        # ── Output info panel ─────────────────────────────────────────────
        info_grp = QGroupBox("OUTPUT CONFIGURATION")
        info_layout = QVBoxLayout(info_grp)
        info_layout.setSpacing(4)

        self._out_info_label = QLabel()
        self._out_info_label.setWordWrap(True)
        self._out_info_label.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        info_layout.addWidget(self._out_info_label)

        tip = QLabel("Change output naming and location in ⚙ Settings (from the welcome page)")
        tip.setStyleSheet("color: #4f8ef7; font-size: 8.5pt; font-style: italic;")
        info_layout.addWidget(tip)

        layout.addWidget(info_grp)

        line2 = QFrame()
        line2.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line2)

        # ── Results table ─────────────────────────────────────────────────
        self._table = QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(
            ["Filename", "Status", "Password Found", "Action"]
        )
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(3, 170)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        layout.addWidget(self._table)

        # ── Bottom row ────────────────────────────────────────────────────
        bottom = QHBoxLayout()
        bottom.addStretch()
        self._btn_all = QPushButton("Save All Cracked PDFs")
        self._btn_all.setFixedHeight(36)
        self._btn_all.hide()
        self._btn_all.clicked.connect(self._save_all)
        bottom.addWidget(self._btn_all)
        layout.addLayout(bottom)

    # ── Output info ───────────────────────────────────────────────────────

    def _refresh_output_info(self):
        if self._out_info_label is None:
            return
        s = cfg.load_output_settings()

        if s["mode"] == "absolute":
            loc = s["abs_dir"] or "(not set)"
        elif s["mode"] == "relative":
            loc = f"<original dir>/{s['rel_dir']}"
        else:
            loc = "Same directory as original"
        out_name = f"{s['out_prefix']}<name>{s['out_suffix']}.pdf"
        if s["rename_original"]:
            orig_name = f"{s['orig_prefix']}<name>{s['orig_suffix']}.pdf  (original renamed)"
        else:
            orig_name = "(original untouched)"

        self._out_info_label.setText(
            f"📁  Location: {loc}\n"
            f"📄  Unlocked copy: {out_name}\n"
            f"🔒  Original: {orig_name}"
        )

    # ── Populate table ────────────────────────────────────────────────────

    def _populate(self):
        results = self.wizard().results
        total = len(results)
        cracked = sum(
            1 for r in results.values()
            if r["status"] == BruteforceWorker.STATUS_CRACKED
        )
        failed = sum(
            1 for r in results.values()
            if r["status"] == BruteforceWorker.STATUS_FAILED
        )
        not_enc = sum(
            1 for r in results.values()
            if r["status"] == BruteforceWorker.STATUS_NOT_ENCRYPTED
        )

        self._summary.setText(
            f"Total: {total}    ✅ Cracked: {cracked}    "
            f"🔴 Not Found: {failed}    ℹ️ Not Encrypted: {not_enc}"
        )

        self._table.clearContents()
        self._table.setRowCount(total)

        bold = QFont()
        bold.setBold(True)
        mono = QFont("JetBrains Mono, Consolas", 9)

        for row, (path, data) in enumerate(results.items()):
            name = Path(path).name
            status = data["status"]
            password = data["password"]

            name_item = QTableWidgetItem(name)
            name_item.setToolTip(path)
            name_item.setData(_ROW_DATA, {"path": path, "password": password})
            self._table.setItem(row, 0, name_item)

            label, color = _STATUS_META.get(status, ("Unknown", "#a0aec0"))
            st_item = QTableWidgetItem(label)
            st_item.setForeground(QColor(color))
            st_item.setFont(bold)
            st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 1, st_item)

            pwd_item = QTableWidgetItem(password if password else "—")
            if password:
                pwd_item.setFont(mono)
            pwd_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 2, pwd_item)

            if status == BruteforceWorker.STATUS_CRACKED:
                btn = QPushButton("🔓  Remove Password")
                btn.setObjectName("dangerBtn")
                btn.setFixedHeight(28)
                btn.clicked.connect(
                    lambda _checked, p=path, pw=password, r=row:
                    self._save_one(p, pw, r)
                )
                self._table.setCellWidget(row, 3, btn)
            else:
                dash = QTableWidgetItem("—")
                dash.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._table.setItem(row, 3, dash)

        self._table.resizeRowsToContents()

        if cracked > 0:
            self._btn_all.setText(f"💾  Save All {cracked} Cracked PDFs")
            self._btn_all.show()
        else:
            self._btn_all.hide()

    # ── Output path resolution ────────────────────────────────────────────

    def _settings(self) -> dict:
        return cfg.load_output_settings()

    # ── Save actions ──────────────────────────────────────────────────────

    def _save_one(self, path: str, password: str, row: int):
        s = self._settings()
        out_path = resolve_output_path(path, s)

        try:
            save_unlocked(path, password, s)
            self._mark_saved(row, out_path)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Failed to remove password:\n{exc}")

    def _save_all(self):
        errors = []
        saved = 0
        s = self._settings()

        for row in range(self._table.rowCount()):
            btn = self._table.cellWidget(row, 3)
            if btn is None or not btn.isEnabled():
                continue
            data = self._table.item(row, 0).data(_ROW_DATA)
            path = data["path"]
            password = data["password"]

            try:
                out_path = save_unlocked(path, password, s)
                self._mark_saved(row, out_path)
                saved += 1
            except Exception as exc:
                errors.append(f"{Path(path).name}: {exc}")

        msg = f"Saved {saved} unlocked PDF(s)."
        if errors:
            msg += f"\n\nErrors ({len(errors)}):\n" + "\n".join(errors[:5])
            if len(errors) > 5:
                msg += f"\n… and {len(errors) - 5} more"
        QMessageBox.information(self, "Complete", msg)

    def _mark_saved(self, row: int, out_path: str):
        btn = self._table.cellWidget(row, 3)
        if btn:
            btn.setText("✅  Saved")
            btn.setEnabled(False)
            btn.setObjectName("successBtn")
            btn.setStyleSheet(
                "background-color: #276749; color: #9ae6b4;"
                "border-radius: 5px; padding: 3px 10px; font-weight: 700;"
            )
            btn.setToolTip(f"Saved to: {out_path}")
