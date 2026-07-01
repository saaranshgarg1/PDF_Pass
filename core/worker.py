from PySide6.QtCore import QThread, Signal
from .pdf_engine import is_encrypted, try_password


class BruteforceWorker(QThread):
    STATUS_CRACKED = "cracked"
    STATUS_FAILED = "failed"
    STATUS_NOT_ENCRYPTED = "not_encrypted"
    STATUS_ERROR = "error"

    pdf_started = Signal(str, int)       # path, total_passwords
    pdf_progress = Signal(str, int)      # path, attempt_num (throttled)
    pdf_result = Signal(str, str, str)   # path, status, password
    overall_progress = Signal(int, int)  # completed, total
    finished = Signal()

    def __init__(self, pdf_paths: list, passwords: list, parent=None):
        super().__init__(parent)
        self.pdf_paths = pdf_paths
        self.passwords = passwords
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        total = len(self.pdf_paths)

        for i, path in enumerate(self.pdf_paths):
            if self._stop:
                break

            try:
                encrypted = is_encrypted(path)
            except Exception:
                self.pdf_result.emit(path, self.STATUS_ERROR, "")
                self.overall_progress.emit(i + 1, total)
                continue

            if not encrypted:
                self.pdf_result.emit(path, self.STATUS_NOT_ENCRYPTED, "")
                self.overall_progress.emit(i + 1, total)
                continue

            self.pdf_started.emit(path, len(self.passwords))
            found = False

            for j, pwd in enumerate(self.passwords):
                if self._stop:
                    break
                if j % 50 == 0:
                    self.pdf_progress.emit(path, j + 1)
                if try_password(path, pwd):
                    self.pdf_result.emit(path, self.STATUS_CRACKED, pwd)
                    found = True
                    break

            if not found and not self._stop:
                self.pdf_result.emit(path, self.STATUS_FAILED, "")

            self.overall_progress.emit(i + 1, total)

        self.finished.emit()
