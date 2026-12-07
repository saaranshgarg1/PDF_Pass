from PySide6.QtWidgets import QWizard, QMessageBox

from .page_welcome import WelcomePage
from .page_add_pdfs import AddPDFsPage
from .page_passwords import PasswordListPage
from .page_process import ProcessPage
from .page_results import ResultsPage
from .page_settings import SettingsDialog
from .page_quick import QuickConvertPage
from core.hot_watcher import HotWatcher
import core.config as cfg

PAGE_WELCOME = 0
PAGE_ADD_PDFS = 1
PAGE_PASSWORDS = 2
PAGE_PROCESS = 3
PAGE_RESULTS = 4
PAGE_QUICK = 5


class PDFPassWizard(QWizard):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Pass — Bulk PDF Unlocker")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setMinimumSize(900, 640)
        self.resize(1020, 700)

        # ── Shared state (loaded from config) ──────────────────────────────
        self.pdf_paths: list[str] = []
        self.passwords: list[str] = []
        self.results: dict[str, dict] = {}

        # Output settings live in cfg.load_output_settings() — single source
        # of truth shared by Results, Quick Convert and Hot Directory.
        self.hot_dir_enabled: bool = cfg.load_hot_dir_enabled()
        self.hot_dir_path: str = cfg.load_hot_dir_path()

        # ── Pages ──────────────────────────────────────────────────────────
        self.setPage(PAGE_WELCOME,   WelcomePage())
        self.setPage(PAGE_ADD_PDFS,  AddPDFsPage())
        self.setPage(PAGE_PASSWORDS, PasswordListPage())
        self.setPage(PAGE_PROCESS,   ProcessPage())
        self.setPage(PAGE_RESULTS,   ResultsPage())
        self.setPage(PAGE_QUICK,     QuickConvertPage())

        self.setStartId(PAGE_WELCOME)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
        self.setOption(QWizard.WizardOption.HaveHelpButton, False)

        # ── Hot watcher ────────────────────────────────────────────────────
        self._hot_watcher = HotWatcher(self)
        self._hot_watcher.new_pdf_detected.connect(self._on_hot_pdf)
        self.apply_hot_watcher()

    # ── Safe navigation ─────────────────────────────────────────────────────

    def closeEvent(self, event):
        """Stop the watcher and any in-flight hot-dir worker before exit."""
        self._hot_watcher.stop()
        worker = getattr(self, "_current_hot_worker", None)
        if worker is not None and worker.isRunning():
            worker.stop()
            worker.wait(2000)
        super().closeEvent(event)

    def jump_to(self, page_id: int) -> None:
        """
        Jump to any wizard page from anywhere.

        QWizard's setCurrentId treats a lower id as a Backward step and
        blindly pops history entries that aren't the target — corrupting
        the history and crashing at exit. To stay safe we restart the
        wizard (clean reset) before any downward or already-visited jump,
        then walk Forward to the target.
        """
        if page_id == self.currentId():
            return
        if page_id < self.currentId() or page_id in self.visitedIds():
            self.restart()
        if page_id != self.startId():
            self.setCurrentId(page_id)

    def go_quick_convert(self):
        """Jump from the welcome hub to the Quick Convert flow."""
        self.jump_to(PAGE_QUICK)

    # ── Hot directory ─────────────────────────────────────────────────────

    def apply_hot_watcher(self):
        if self.hot_dir_enabled and self.hot_dir_path:
            self._hot_watcher.start(self.hot_dir_path)
        else:
            self._hot_watcher.stop()

    def _on_hot_pdf(self, path: str):
        """Called when a new PDF lands in the hot directory."""
        add_page: AddPDFsPage = self.page(PAGE_ADD_PDFS)
        added = add_page.list_widget.add_pdf(path)

        if path not in self.pdf_paths:
            self.pdf_paths.append(path)

        if not added:
            return  # already queued

        # Process silently using session list or the password store
        passwords = self.passwords or cfg.load_passwords_from_store()
        if passwords:
            self._auto_process_hot(path, passwords)

    def _auto_process_hot(self, path: str, passwords: list):
        """
        Silently process a single hot-dir PDF in the background using the
        password list. Shows a message box when done.
        """
        from core.worker import BruteforceWorker
        from core.pdf_engine import save_unlocked
        from pathlib import Path

        # Snapshot the watched dir so we can ignore the artifacts this
        # conversion creates (unlocked copy / renamed original) — otherwise
        # the watcher would see them as new PDFs and reprocess forever.
        watched = Path(self.hot_dir_path) if self.hot_dir_path else None
        before = (
            {str(p) for p in watched.iterdir() if p.suffix.lower() == ".pdf"}
            if watched and watched.is_dir() else set()
        )

        worker = BruteforceWorker([path], passwords, self)
        self._current_hot_worker = worker  # keep reference

        def _mark_artifacts_seen():
            if not (watched and watched.is_dir()):
                return
            after = {str(p) for p in watched.iterdir() if p.suffix.lower() == ".pdf"}
            for new_path in after - before:
                self._hot_watcher.mark_seen(new_path)

        def on_result(p, status, password):
            if status == BruteforceWorker.STATUS_CRACKED:
                src = Path(p)
                try:
                    out_path = save_unlocked(p, password, cfg.load_output_settings())
                    _mark_artifacts_seen()
                    msg = (
                        f"🔓 Hot Dir — Unlocked!\n\n"
                        f"File: {src.name}\n"
                        f"Password: {password!r}\n"
                        f"Saved to: {out_path}"
                    )
                    QMessageBox.information(self, "Hot Directory — PDF Unlocked", msg)
                except Exception as exc:
                    QMessageBox.warning(
                        self, "Hot Directory — Save Error",
                        f"Cracked {src.name} but could not save:\n{exc}"
                    )
            elif status == BruteforceWorker.STATUS_NOT_ENCRYPTED:
                QMessageBox.information(
                    self, "Hot Directory",
                    f"{Path(p).name} is not encrypted — no action needed."
                )

        worker.pdf_result.connect(on_result)
        worker.start()

    # ── Settings shortcut ─────────────────────────────────────────────────

    def _open_settings(self):
        """Open the settings dialog (modal, usable from any page)."""
        dlg = SettingsDialog(self)
        dlg.exec()
