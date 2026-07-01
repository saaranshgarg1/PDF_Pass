from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QPlainTextEdit, QFileDialog, QMessageBox
)

from core.config import load_last_passwords, save_last_passwords


class PasswordListPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Password List")
        self.setSubTitle(
            "Enter the passwords to try — one per line. "
            "You can also load a wordlist from a .txt file."
        )
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(16, 8, 16, 8)

        hint = QLabel("One password per line:")
        hint.setStyleSheet("color: #555555; font-size: 9pt;")
        layout.addWidget(hint)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText(
            "password123\nqwerty\n123456\nletmein\n..."
        )
        self.text_edit.textChanged.connect(self._on_changed)
        layout.addWidget(self.text_edit)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.btn_load = QPushButton("Load from .txt File…")
        self.btn_load.setFixedHeight(32)

        self.btn_clear = QPushButton("Clear")
        self.btn_clear.setObjectName("secondaryBtn")
        self.btn_clear.setFixedHeight(32)

        btn_row.addWidget(self.btn_load)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_clear)
        layout.addLayout(btn_row)

        self.status_label = QLabel("No passwords loaded.")
        self.status_label.setStyleSheet("color: #555555; font-size: 9pt;")
        layout.addWidget(self.status_label)

        self.btn_load.clicked.connect(self._load_file)
        self.btn_clear.clicked.connect(self.text_edit.clear)

    def initializePage(self):
        if not self.text_edit.toPlainText().strip():
            saved = load_last_passwords()
            if saved:
                self.text_edit.setPlainText(saved)

    def _load_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Password List", "",
            "Text Files (*.txt);;All Files (*)"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                content = fh.read()
            existing = self.text_edit.toPlainText().strip()
            if existing:
                self.text_edit.setPlainText(existing + "\n" + content)
            else:
                self.text_edit.setPlainText(content)
        except Exception as exc:
            QMessageBox.warning(self, "Load Error", f"Could not read file:\n{exc}")

    def _get_passwords(self) -> list:
        return [
            line.strip()
            for line in self.text_edit.toPlainText().splitlines()
            if line.strip()
        ]

    def _on_changed(self):
        count = len(self._get_passwords())
        if count == 0:
            self.status_label.setText("No passwords loaded.")
        elif count == 1:
            self.status_label.setText("1 password loaded.")
        else:
            self.status_label.setText(f"{count:,} passwords loaded.")
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        return len(self._get_passwords()) > 0

    def validatePage(self) -> bool:
        passwords = self._get_passwords()
        self.wizard().passwords = passwords
        save_last_passwords(self.text_edit.toPlainText())
        return True
