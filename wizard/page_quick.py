"""
Quick Convert — one-screen flow.

Pick or drop PDFs, hit Convert, done. Passwords come from the configured
password store; output follows the configured settings. No wizard steps.
"""

from pathlib import Path

from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QListWidget, QListWidgetItem, QMessageBox, QFrame,
    QGroupBox
)
from PySide6.QtGui import QColor, QFont

from core.worker import BruteforceWorker
from core.pdf_engine import save_unlocked
from core.config import load_output_settings, load_passwords_from_store, load_last_passwords
from .page_add_pdfs import PDFListWidget


class QuickConvertPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Quick Convert")
        self.setSubTitle(
            "Drop in PDFs and convert immediately using your configured "
            "password store and output settings."
        )
        self._worker: BruteforceWorker | None = None
        self._running = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 8, 16, 8)

        # ── Config summary ────────────────────────────────────────────────
        cfg_grp = QGroupBox("USING YOUR SETTINGS")
        cfg_layout = QVBoxLayout(cfg_grp)
        cfg_layout.setSpacing(4)

        self._pwd_summary = QLabel()
        self._pwd_summary.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        cfg_layout.addWidget(self._pwd_summary)

        self._out_summary = QLabel()
        self._out_summary.setWordWrap(True)
        self._out_summary.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        cfg_layout.addWidget(self._out_summary)

        cfg_btns = QHBoxLayout()
        self._btn_manage_pwd = QPushButton("🔑 Manage Passwords")
        self._btn_manage_pwd.setObjectName("secondaryBtn")
        self._btn_manage_pwd.setFixedHeight(28)
        self._btn_manage_pwd.clicked.connect(self._open_password_manager)
        self._btn_settings = QPushButton("⚙ Change Settings")
        self._btn_settings.setObjectName("secondaryBtn")
        self._btn_settings.setFixedHeight(28)
        self._btn_settings.clicked.connect(self._open_settings)
        cfg_btns.addWidget(self._btn_manage_pwd)
        cfg_btns.addWidget(self._btn_settings)
        cfg_btns.addStretch()
        cfg_layout.addLayout(cfg_btns)

        layout.addWidget(cfg_grp)

        # ── File list ─────────────────────────────────────────────────────
        hint = QLabel("Drop PDF files onto the list, or use Add Files / Add Folder:")
        hint.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        layout.addWidget(hint)

        self.list_widget = PDFListWidget()
        self.list_widget.model().rowsInserted.connect(self._on_list_changed)
        self.list_widget.model().rowsRemoved.connect(self._on_list_changed)
        layout.addWidget(self.list_widget)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_add_files = QPushButton("＋ Add Files…")
        self.btn_add_folder = QPushButton("📁 Add Folder…")
        self.btn_remove = QPushButton("Remove Selected")
        self.btn_remove.setObjectName("secondaryBtn")
        self.btn_clear = QPushButton("Clear All")
        self.btn_clear.setObjectName("secondaryBtn")
        for b in (self.btn_add_files, self.btn_add_folder,
                  self.btn_remove, self.btn_clear):
            b.setFixedHeight(32)
        self.btn_add_files.clicked.connect(self._add_files)
        self.btn_add_folder.clicked.connect(self._add_folder)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear.clicked.connect(self._clear_all)
        btn_row.addWidget(self.btn_add_files)
        btn_row.addWidget(self.btn_add_folder)
        btn_row.addWidget(self.btn_remove)
        btn_row.addWidget(self.btn_clear)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # ── Convert + progress ────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        action_row = QHBoxLayout()
        self.btn_convert = QPushButton("🚀  Convert Now")
        self.btn_convert.setFixedHeight(40)
        self.btn_convert.setMinimumWidth(180)
        self.btn_convert.clicked.connect(self._start_convert)
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("secondaryBtn")
        self.btn_stop.setFixedHeight(36)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_convert)
        self.status_label = QLabel("Ready.")
        self.status_label.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        action_row.addWidget(self.btn_convert)
        action_row.addWidget(self.btn_stop)
        action_row.addStretch()
        action_row.addWidget(self.status_label)
        layout.addLayout(action_row)

        self.overall_bar = QProgressBar()
        self.overall_bar.setRange(0, 1)
        self.overall_bar.setValue(0)
        self.overall_bar.setFixedHeight(22)
        layout.addWidget(self.overall_bar)

        # ── Log ───────────────────────────────────────────────────────────
        self.log = QListWidget()
        self.log.setAlternatingRowColors(True)
        mono = QFont("JetBrains Mono, Consolas", 9)
        self.log.setFont(mono)
        layout.addWidget(self.log)

    # ── Config summary ─────────────────────────────────────────────────────

    def initializePage(self):
        self._refresh_summaries()

    def _refresh_summaries(self):
        from core.config import load_password_store_path
        store = load_password_store_path()
        pwds = load_passwords_from_store()
        if not pwds:
            pwds = [p for p in load_last_passwords().splitlines() if p.strip()]
        if store:
            src = Path(store).name
            self._pwd_summary.setText(
                f"🔑  Passwords: {len(pwds):,} from store file  ({store})"
                if pwds else f"⚠️  Password store set but empty or unreadable  ({store})"
            )
        else:
            self._pwd_summary.setText(
                f"🔑  Passwords: {len(pwds):,} from last session (no store file set)"
                if pwds else "⚠️  No passwords configured — set up a password store first"
            )

        s = load_output_settings()
        if s["mode"] == "absolute":
            loc = s["abs_dir"] or "(not set)"
        elif s["mode"] == "relative":
            loc = f"<original dir>/{s['rel_dir']}"
        else:
            loc = "same directory as original"
        out_name = f"{s['out_prefix']}<name>{s['out_suffix']}.pdf"
        if s["rename_original"]:
            orig = f", original → {s['orig_prefix']}<name>{s['orig_suffix']}.pdf"
        else:
            orig = ", original untouched"
        self._out_summary.setText(
            f"📁  Output: {loc}  ·  unlocked copy: {out_name}{orig}"
        )

    def _open_password_manager(self):
        wiz = self.wizard()
        if wiz is not None and hasattr(wiz, "jump_to"):
            wiz.jump_to(2)  # PAGE_PASSWORDS

    def _open_settings(self):
        wiz = self.wizard()
        if wiz is not None and hasattr(wiz, "_open_settings"):
            wiz._open_settings()  # modal settings dialog

    # ── File list actions ──────────────────────────────────────────────────

    def _add_files(self):
        from PySide6.QtWidgets import QFileDialog
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select PDF Files", "", "PDF Files (*.pdf)"
        )
        for p in paths:
            self.list_widget.add_pdf(p)

    def _add_folder(self):
        from PySide6.QtWidgets import QFileDialog
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            for pdf in sorted(Path(folder).rglob("*.pdf")):
                self.list_widget.add_pdf(str(pdf))

    def _remove_selected(self):
        for item in self.list_widget.selectedItems():
            self.list_widget.takeItem(self.list_widget.row(item))

    def _clear_all(self):
        self.list_widget.clear()

    def _on_list_changed(self):
        count = self.list_widget.count()
        self.btn_convert.setEnabled(count > 0 and not self._running)
        if count == 0:
            self.status_label.setText("Ready.")
        elif count == 1:
            self.status_label.setText("1 file ready.")
        else:
            self.status_label.setText(f"{count} files ready.")

    # ── Conversion ─────────────────────────────────────────────────────────

    def _collect_passwords(self) -> list:
        pwds = load_passwords_from_store()
        if not pwds:
            pwds = [p for p in load_last_passwords().splitlines() if p.strip()]
        if not pwds:
            wiz = self.wizard()
            if wiz is not None:
                pwds = list(getattr(wiz, "passwords", []))
        return pwds

    def _start_convert(self):
        paths = self.list_widget.all_paths()
        if not paths:
            return

        passwords = self._collect_passwords()
        if not passwords:
            QMessageBox.warning(
                self, "No Passwords",
                "No passwords configured.\n\n"
                "Set up a password store file first — click "
                "'🔑 Manage Passwords' to create one."
            )
            return

        self._running = True
        self._set_controls_running(True)
        self.log.clear()
        self.overall_bar.setRange(0, len(paths))
        self.overall_bar.setValue(0)
        self.overall_bar.setFormat(f"%v / {len(paths)} PDFs")
        self.status_label.setText("Converting…")

        self._worker = BruteforceWorker(paths, passwords)
        self._worker.pdf_result.connect(self._on_result)
        self._worker.overall_progress.connect(self._on_overall)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _stop_convert(self):
        if self._worker and self._worker.isRunning():
            self._worker.stop()

    def _set_controls_running(self, running: bool):
        self.btn_convert.setEnabled(not running and self.list_widget.count() > 0)
        self.btn_stop.setEnabled(running)
        self.btn_add_files.setEnabled(not running)
        self.btn_add_folder.setEnabled(not running)
        self.btn_remove.setEnabled(not running)
        self.btn_clear.setEnabled(not running)

    def _on_result(self, path: str, status: str, password: str):
        name = Path(path).name

        if status == BruteforceWorker.STATUS_CRACKED:
            try:
                out_path = save_unlocked(path, password, load_output_settings())
                text = f"✅  {name}  →  saved: {out_path}"
                color = "#68d391"
            except Exception as exc:
                text = f"⚠️  {name}  →  cracked ({password!r}) but save failed: {exc}"
                color = "#f6ad55"
        elif status == BruteforceWorker.STATUS_NOT_ENCRYPTED:
            text = f"ℹ️  {name}  →  not encrypted, skipped"
            color = "#a0aec0"
        elif status == BruteforceWorker.STATUS_ERROR:
            text = f"❌  {name}  →  could not read file"
            color = "#fc8181"
        else:
            text = f"🔴  {name}  →  no matching password found"
            color = "#fc8181"

        item = QListWidgetItem(text)
        item.setForeground(QColor(color))
        self.log.addItem(item)
        self.log.scrollToBottom()

    def _on_overall(self, done: int, total: int):
        self.overall_bar.setValue(done)

    def _on_finished(self):
        self._running = False
        self._set_controls_running(False)
        self._refresh_summaries()
        self.status_label.setText("Done. Drop more PDFs to convert again.")

    # ── Lifecycle ──────────────────────────────────────────────────────────

    def cleanupPage(self):
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait(3000)
        self._worker = None
        self._running = False

    def nextId(self) -> int:
        return -1  # self-contained flow — Next becomes Finish

    def isComplete(self) -> bool:
        return not self._running
