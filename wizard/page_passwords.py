from pathlib import Path

from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QPlainTextEdit, QFileDialog, QMessageBox,
    QLineEdit, QFrame, QGroupBox
)
from PySide6.QtCore import Qt

import core.config as cfg


class PasswordListPage(QWizardPage):
    """
    Password store manager.

    The user picks one plaintext file that holds all their passwords.
    The text area below is a live editor for that file — type, paste,
    delete lines (add/subtract), then Save to write it back. If no store
    file is set, the list is kept for this session only.
    """

    def __init__(self):
        super().__init__()
        self.setTitle("Password Store")
        self.setSubTitle(
            "Pick the plaintext file that stores all your passwords, then edit it "
            "right here — add or remove passwords and save back to the file."
        )
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 8, 16, 8)

        # ── Store file ────────────────────────────────────────────────────
        store_grp = QGroupBox("PASSWORD STORE FILE")
        store_layout = QVBoxLayout(store_grp)
        store_layout.setSpacing(8)

        file_row = QHBoxLayout()
        self._file_edit = QLineEdit()
        self._file_edit.setPlaceholderText("No store file set — passwords kept for this session only")
        self._file_edit.editingFinished.connect(self._on_file_changed)
        btn_browse = QPushButton("Browse…")
        btn_browse.setObjectName("accentOutlineBtn")
        btn_browse.setFixedHeight(30)
        btn_browse.setFixedWidth(90)
        btn_browse.clicked.connect(self._browse_store)
        btn_new = QPushButton("New…")
        btn_new.setObjectName("accentOutlineBtn")
        btn_new.setFixedHeight(30)
        btn_new.setFixedWidth(90)
        btn_new.clicked.connect(self._new_store)
        file_row.addWidget(self._file_edit, 1)
        file_row.addWidget(btn_browse)
        file_row.addWidget(btn_new)
        store_layout.addLayout(file_row)

        hint = QLabel(
            "Every line in this file is one password. This file is also used by "
            "Quick Convert and the Hot Directory — keep it updated here."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        store_layout.addWidget(hint)

        layout.addWidget(store_grp)

        # ── Quick add ─────────────────────────────────────────────────────
        add_row = QHBoxLayout()
        self._quick_add = QLineEdit()
        self._quick_add.setPlaceholderText("Type a password and press Enter to add it to the list…")
        self._quick_add.returnPressed.connect(self._quick_add_password)
        btn_add = QPushButton("＋ Add")
        btn_add.setFixedHeight(30)
        btn_add.clicked.connect(self._quick_add_password)
        add_row.addWidget(self._quick_add, 1)
        add_row.addWidget(btn_add)
        layout.addLayout(add_row)

        # ── Editor ────────────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        editor_lbl = QLabel("Passwords (one per line — edit freely, then save):")
        editor_lbl.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        layout.addWidget(editor_lbl)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText(
            "password123\nqwerty\n123456\nletmein\n..."
        )
        self.text_edit.textChanged.connect(self._on_changed)
        layout.addWidget(self.text_edit)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_save = QPushButton("💾 Save to Store File")
        self.btn_save.setToolTip("Write the list back to the store file")
        self.btn_save.clicked.connect(self._save_to_store)

        self.btn_reload = QPushButton("⟳ Reload from File")
        self.btn_reload.setObjectName("secondaryBtn")
        self.btn_reload.setToolTip("Discard edits and reload the store file")
        self.btn_reload.clicked.connect(self._reload_store)

        self.btn_load_extra = QPushButton("＋ Append from File…")
        self.btn_load_extra.setObjectName("secondaryBtn")
        self.btn_load_extra.clicked.connect(self._load_extra_file)

        self.btn_clear = QPushButton("Clear List")
        self.btn_clear.setObjectName("secondaryBtn")
        self.btn_clear.clicked.connect(self.text_edit.clear)

        for b in (self.btn_save, self.btn_reload, self.btn_load_extra, self.btn_clear):
            b.setFixedHeight(32)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_reload)
        btn_row.addWidget(self.btn_load_extra)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_clear)
        layout.addLayout(btn_row)

        self.status_label = QLabel("No passwords loaded.")
        self.status_label.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        layout.addWidget(self.status_label)

    # ── Store file actions ─────────────────────────────────────────────────

    def _browse_store(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Password Store File",
            self._file_edit.text() or str(Path.home()),
            "Text Files (*.txt);;All Files (*)"
        )
        if path:
            self._file_edit.setText(path)
            self._on_file_changed(load=True)

    def _new_store(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Create Password Store File",
            str(Path.home() / "passwords.txt"),
            "Text Files (*.txt);;All Files (*)"
        )
        if path:
            existing = self.text_edit.toPlainText().strip()
            try:
                Path(path).parent.mkdir(parents=True, exist_ok=True)
                Path(path).touch(exist_ok=True)
                if existing:
                    Path(path).write_text(existing + "\n", encoding="utf-8")
            except OSError as exc:
                QMessageBox.warning(self, "Error", f"Could not create file:\n{exc}")
                return
            self._file_edit.setText(path)
            self._sync_store_buttons()
            cfg.save_password_store_path(path)

    def _on_file_changed(self, load: bool = False):
        """File path edited by hand — persist it, optionally load contents."""
        path = self._file_edit.text().strip()
        if path:
            cfg.save_password_store_path(path)
            if load or not self.text_edit.toPlainText().strip():
                self._reload_store()
        self._sync_store_buttons()

    def _reload_store(self):
        path = self._file_edit.text().strip()
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            QMessageBox.warning(self, "Load Error", f"Could not read file:\n{exc}")
            return
        self.text_edit.setPlainText(content)

    def _save_to_store(self):
        path = self._file_edit.text().strip()
        if not path:
            QMessageBox.information(
                self, "No Store File",
                "Set a store file above first, then save."
            )
            return
        try:
            content = self.text_edit.toPlainText()
            Path(path).write_text(content, encoding="utf-8")
            cfg.save_password_store_path(path)
        except OSError as exc:
            QMessageBox.warning(self, "Save Error", f"Could not write file:\n{exc}")
            return
        self._flash_status(f"💾 Saved {len(self._get_passwords()):,} passwords to {Path(path).name}")

    def _load_extra_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Append Password List", "",
            "Text Files (*.txt);;All Files (*)"
        )
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            QMessageBox.warning(self, "Load Error", f"Could not read file:\n{exc}")
            return
        existing = self.text_edit.toPlainText().strip()
        self.text_edit.setPlainText(
            existing + "\n" + content if existing else content
        )

    # ── Quick add ──────────────────────────────────────────────────────────

    def _quick_add_password(self):
        pwd = self._quick_add.text().strip()
        if not pwd:
            return
        existing = self.text_edit.toPlainText()
        if pwd in {line.strip() for line in existing.splitlines()}:
            self._quick_add.clear()
            return
        self.text_edit.setPlainText(
            (existing.rstrip("\n") + "\n" + pwd) if existing.strip() else pwd
        )
        self._quick_add.clear()
        self._quick_add.setFocus()

    # ── State / lifecycle ──────────────────────────────────────────────────

    def _sync_store_buttons(self):
        has_store = bool(self._file_edit.text().strip())
        self.btn_save.setEnabled(True)
        self.btn_reload.setEnabled(has_store)

    def _flash_status(self, msg: str):
        base = self._get_passwords()
        count = f"{len(base):,} password" + ("s" if len(base) != 1 else "")
        self.status_label.setText(f"{msg}  ·  {count} in list")

    def initializePage(self):
        store_path = cfg.load_password_store_path()
        if store_path:
            self._file_edit.setText(store_path)
        self._sync_store_buttons()

        if not self.text_edit.toPlainText().strip():
            if store_path and Path(store_path).is_file():
                self._reload_store()
            else:
                saved = cfg.load_last_passwords()
                if saved:
                    self.text_edit.setPlainText(saved)

        self._on_changed()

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
        cfg.save_last_passwords(self.text_edit.toPlainText())

        # Keep the store file in sync when one is set
        path = self._file_edit.text().strip()
        if path:
            try:
                Path(path).write_text(self.text_edit.toPlainText(), encoding="utf-8")
                cfg.save_password_store_path(path)
            except OSError:
                pass  # non-fatal — session list still valid

        cfg.save_passwords_mode("file" if path else "manual")
        return True
