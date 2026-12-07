from pathlib import Path

from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar,
    QListWidget, QListWidgetItem, QWizard, QFrame
)
from PySide6.QtGui import QColor, QFont

from core.worker import BruteforceWorker


class ProcessPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Processing")
        self.setSubTitle("Attempting to unlock your PDF files. Please wait…")
        self._worker: BruteforceWorker | None = None
        self._started = False
        self._done = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 10, 16, 10)

        # ── Overall progress ──────────────────────────────────────────────
        overall_lbl = QLabel("Overall progress:")
        overall_lbl.setStyleSheet("font-weight: 700; font-size: 10pt; color: #a0aec0;")
        layout.addWidget(overall_lbl)

        self.overall_bar = QProgressBar()
        self.overall_bar.setRange(0, 1)
        self.overall_bar.setValue(0)
        self.overall_bar.setFixedHeight(26)
        layout.addWidget(self.overall_bar)

        # ── Current file ──────────────────────────────────────────────────
        self.lbl_current = QLabel("Preparing…")
        self.lbl_current.setStyleSheet(
            "color: #4f8ef7; font-size: 9.5pt; font-weight: 600;"
        )
        layout.addWidget(self.lbl_current)

        # ── Per-file progress ─────────────────────────────────────────────
        self.file_bar = QProgressBar()
        self.file_bar.setRange(0, 0)
        self.file_bar.setFormat("Waiting…")
        self.file_bar.setFixedHeight(20)
        layout.addWidget(self.file_bar)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        # ── Activity log ──────────────────────────────────────────────────
        log_lbl = QLabel("Activity log:")
        log_lbl.setStyleSheet("font-weight: 700; font-size: 10pt; color: #a0aec0;")
        layout.addWidget(log_lbl)

        self.log = QListWidget()
        self.log.setAlternatingRowColors(True)
        mono = QFont("JetBrains Mono, Consolas", 9)
        self.log.setFont(mono)
        layout.addWidget(self.log)

    def initializePage(self):
        if self._started:
            return
        self._started = True
        self._done = False
        self.log.clear()

        wizard = self.wizard()
        total = len(wizard.pdf_paths)

        if total == 0:
            # Reached without picking any PDFs (e.g. jumped in from Quick
            # Convert's password manager) — nothing to do.
            self.lbl_current.setText("No PDF files selected.")
            self.file_bar.setRange(0, 1)
            self.file_bar.setFormat("Nothing to process")
            self._done = True
            self.overall_bar.setRange(0, 1)
            self.overall_bar.setValue(0)
            self.completeChanged.emit()
            return

        self.overall_bar.setRange(0, total)
        self.overall_bar.setValue(0)
        self.overall_bar.setFormat(f"%v / {total} PDFs")

        self._worker = BruteforceWorker(wizard.pdf_paths, wizard.passwords)
        self._worker.pdf_started.connect(self._on_pdf_started)
        self._worker.pdf_progress.connect(self._on_pdf_progress)
        self._worker.pdf_result.connect(self._on_pdf_result)
        self._worker.overall_progress.connect(self._on_overall)
        self._worker.finished.connect(self._on_finished)

        wizard.button(QWizard.WizardButton.NextButton).setEnabled(False)
        wizard.button(QWizard.WizardButton.BackButton).setEnabled(False)

        self._worker.start()

    def cleanupPage(self):
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait(5000)
        self._worker = None
        self._started = False
        self._done = False
        self.wizard().results = {}

    def _on_pdf_started(self, path: str, total_pwds: int):
        name = Path(path).name
        self.lbl_current.setText(f"🔍  Processing: {name}")
        self.file_bar.setRange(0, total_pwds)
        self.file_bar.setValue(0)
        self.file_bar.setFormat(f"Attempt %v / {total_pwds:,}")

    def _on_pdf_progress(self, path: str, attempt: int):
        self.file_bar.setValue(attempt)
        name = Path(path).name
        self.lbl_current.setText(
            f"🔍  Processing: {name}  —  attempt {attempt:,}"
        )

    def _on_pdf_result(self, path: str, status: str, password: str):
        name = Path(path).name
        self.wizard().results[path] = {"status": status, "password": password}

        if status == BruteforceWorker.STATUS_CRACKED:
            text = f"✅  [CRACKED]       {name}  →  {password!r}"
            color = "#68d391"
        elif status == BruteforceWorker.STATUS_NOT_ENCRYPTED:
            text = f"ℹ️  [NOT ENCRYPTED] {name}"
            color = "#a0aec0"
        elif status == BruteforceWorker.STATUS_ERROR:
            text = f"❌  [ERROR]         {name}  →  could not read file"
            color = "#fc8181"
        else:
            text = f"🔴  [FAILED]        {name}  →  no matching password found"
            color = "#fc8181"

        item = QListWidgetItem(text)
        item.setForeground(QColor(color))
        self.log.addItem(item)
        self.log.scrollToBottom()

    def _on_overall(self, done: int, total: int):
        self.overall_bar.setValue(done)

    def _on_finished(self):
        self._done = True
        self.lbl_current.setText("✅  Processing complete.")
        self.file_bar.setRange(0, 1)
        self.file_bar.setValue(1)
        self.file_bar.setFormat("Done")

        wizard = self.wizard()
        wizard.button(QWizard.WizardButton.NextButton).setEnabled(True)
        wizard.button(QWizard.WizardButton.BackButton).setEnabled(True)
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        return self._done
