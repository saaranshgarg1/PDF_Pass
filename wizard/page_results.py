from pathlib import Path

from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
    QMessageBox, QAbstractItemView, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont

from core.pdf_engine import remove_password
from core.config import load_last_output_dir, save_last_output_dir
from core.worker import BruteforceWorker

_STATUS_META = {
    BruteforceWorker.STATUS_CRACKED:       ("Cracked  ✓",      "#1a7f37"),
    BruteforceWorker.STATUS_FAILED:        ("Not Found  ✗",    "#c42b1c"),
    BruteforceWorker.STATUS_NOT_ENCRYPTED: ("Not Encrypted",   "#555555"),
    BruteforceWorker.STATUS_ERROR:         ("Read Error  ⚠",   "#c42b1c"),
}

_ROW_DATA = Qt.ItemDataRole.UserRole


class ResultsPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Results")
        self.setSubTitle(
            "Processing complete. "
            "Unlocked PDFs are saved to the output folder below."
        )
        self._table: QTableWidget | None = None
        self._summary: QLabel | None = None
        self._btn_all: QPushButton | None = None
        self._out_dir_label: QLabel | None = None
        self._out_dir: str = load_last_output_dir()
        self._layout_built = False

    def initializePage(self):
        if not self._layout_built:
            self._build_layout()
            self._layout_built = True
        # Refresh output dir (may have been loaded before QSettings is ready)
        if not self._out_dir:
            self._out_dir = load_last_output_dir()
        self._refresh_out_dir_label()
        self._populate()

    def _build_layout(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(16, 8, 16, 8)

        # Summary row
        self._summary = QLabel()
        self._summary.setStyleSheet(
            "font-size: 10pt; font-weight: bold; color: #1a1a2e;"
        )
        layout.addWidget(self._summary)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        # Output dir row
        out_row = QHBoxLayout()
        out_row.setSpacing(8)

        out_lbl = QLabel("Output folder:")
        out_lbl.setStyleSheet("font-weight: bold; color: #1a1a1a;")
        out_lbl.setFixedWidth(100)
        out_row.addWidget(out_lbl)

        self._out_dir_label = QLabel()
        self._out_dir_label.setStyleSheet(
            "color: #1a1a1a; background-color: #ffffff;"
            "border: 1px solid #bbbbbb; border-radius: 3px; padding: 3px 6px;"
        )
        self._out_dir_label.setWordWrap(False)
        out_row.addWidget(self._out_dir_label, 1)

        btn_change = QPushButton("Change…")
        btn_change.setObjectName("changeBtn")
        btn_change.setFixedHeight(28)
        btn_change.setFixedWidth(80)
        btn_change.clicked.connect(self._change_out_dir)
        out_row.addWidget(btn_change)
        layout.addLayout(out_row)

        hint = QLabel(
            "Files saved as  <filename>_unlocked.pdf  in the output folder above."
        )
        hint.setStyleSheet("color: #666666; font-size: 8pt;")
        layout.addWidget(hint)

        line2 = QFrame()
        line2.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line2)

        # Results table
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
        self._table.setColumnWidth(3, 155)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        layout.addWidget(self._table)

        # Bottom row
        bottom = QHBoxLayout()
        bottom.addStretch()
        self._btn_all = QPushButton("Save All Cracked PDFs")
        self._btn_all.setFixedHeight(34)
        self._btn_all.hide()
        self._btn_all.clicked.connect(self._save_all)
        bottom.addWidget(self._btn_all)
        layout.addLayout(bottom)

    def _refresh_out_dir_label(self):
        if self._out_dir_label is None:
            return
        if self._out_dir:
            self._out_dir_label.setText(self._out_dir)
            self._out_dir_label.setStyleSheet(
                "color: #1a1a1a; background-color: #ffffff;"
                "border: 1px solid #bbbbbb; border-radius: 3px; padding: 3px 6px;"
            )
        else:
            self._out_dir_label.setText("(not set — will prompt on first save)")
            self._out_dir_label.setStyleSheet(
                "color: #888888; background-color: #ffffff;"
                "border: 1px solid #bbbbbb; border-radius: 3px; padding: 3px 6px;"
            )

    def _change_out_dir(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder",
            self._out_dir or str(Path.home())
        )
        if folder:
            self._out_dir = folder
            save_last_output_dir(folder)
            self._refresh_out_dir_label()

    def _resolve_out_dir(self, source_path: str) -> str | None:
        """Return current output dir, prompting if not set."""
        if self._out_dir and Path(self._out_dir).exists():
            return self._out_dir
        # No dir set yet — ask once
        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder",
            str(Path(source_path).parent)
        )
        if folder:
            self._out_dir = folder
            save_last_output_dir(folder)
            self._refresh_out_dir_label()
        return folder or None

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
            f"Total: {total}    Cracked: {cracked}    "
            f"Not Found: {failed}    Not Encrypted: {not_enc}"
        )

        self._table.clearContents()
        self._table.setRowCount(total)

        bold = QFont()
        bold.setBold(True)
        mono = QFont("Consolas", 9)

        for row, (path, data) in enumerate(results.items()):
            name = Path(path).name
            status = data["status"]
            password = data["password"]

            name_item = QTableWidgetItem(name)
            name_item.setToolTip(path)
            name_item.setData(_ROW_DATA, {"path": path, "password": password})
            self._table.setItem(row, 0, name_item)

            label, color = _STATUS_META.get(status, ("Unknown", "#555555"))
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
                btn = QPushButton("Remove Password")
                btn.setObjectName("removeBtn")
                btn.setFixedHeight(26)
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
            self._btn_all.setText(f"Save All {cracked} Cracked PDFs")
            self._btn_all.show()
        else:
            self._btn_all.hide()

    def _save_one(self, path: str, password: str, row: int):
        out_dir = self._resolve_out_dir(path)
        if not out_dir:
            return

        p = Path(path)
        out = str(Path(out_dir) / f"{p.stem}_unlocked{p.suffix}")

        try:
            remove_password(path, password, out)
            self._mark_saved(row)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"Failed to remove password:\n{exc}")

    def _save_all(self):
        # Resolve once for all
        if not self._out_dir or not Path(self._out_dir).exists():
            folder = QFileDialog.getExistingDirectory(
                self, "Select Output Folder", str(Path.home())
            )
            if not folder:
                return
            self._out_dir = folder
            save_last_output_dir(folder)
            self._refresh_out_dir_label()

        errors = []
        saved = 0

        for row in range(self._table.rowCount()):
            btn = self._table.cellWidget(row, 3)
            if btn is None or not btn.isEnabled():
                continue
            data = self._table.item(row, 0).data(_ROW_DATA)
            path = data["path"]
            password = data["password"]
            p = Path(path)
            out = str(Path(self._out_dir) / f"{p.stem}_unlocked{p.suffix}")
            try:
                remove_password(path, password, out)
                self._mark_saved(row)
                saved += 1
            except Exception as exc:
                errors.append(f"{p.name}: {exc}")

        msg = f"Saved {saved} unlocked PDF(s) to:\n{self._out_dir}"
        if errors:
            msg += f"\n\nErrors ({len(errors)}):\n" + "\n".join(errors[:5])
            if len(errors) > 5:
                msg += f"\n… and {len(errors) - 5} more"
        QMessageBox.information(self, "Complete", msg)

    def _mark_saved(self, row: int):
        btn = self._table.cellWidget(row, 3)
        if btn:
            btn.setText("Saved  ✓")
            btn.setEnabled(False)
            btn.setObjectName("successBtn")
            btn.setStyleSheet(
                "background-color: #1a7f37; color: #ffffff;"
                "border-radius: 3px; padding: 3px 10px;"
            )
