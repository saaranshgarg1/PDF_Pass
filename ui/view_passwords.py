"""
Password Vault & Smart Candidate Generator view.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

import core.config as cfg
from core.password_gen import (
    DATE_FORMATS,
    clean_password_text,
    expand_numeric_pattern,
    generate_case_variants,
    generate_dates,
    generate_pins,
)
from ui.widgets import ToastBanner, make_card


class PasswordVaultView(QWidget):
    passwords_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._load()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        t = QLabel("Password Vault & Generator")
        t.setObjectName("pageTitle")
        sub = QLabel("Manage your reusable password list and generate bank/statement DOB, PIN, or pattern candidates.")
        sub.setObjectName("pageSubtitle")
        root.addWidget(t)
        root.addWidget(sub)

        self._toast = ToastBanner()
        root.addWidget(self._toast)

        # Store file card
        store_card = make_card()
        sl = QHBoxLayout(store_card)
        sl.setContentsMargins(14, 10, 14, 10)
        sl.setSpacing(8)
        sl.addWidget(QLabel("Store file:"))
        self._file_edit = QLineEdit()
        self._file_edit.setProperty("mono", True)
        self._file_edit.setPlaceholderText("(optional) Pick or create a .txt file to sync across sessions")
        btn_browse = QPushButton("Browse…")
        btn_browse.setObjectName("accentOutlineBtn")
        btn_browse.clicked.connect(self._browse_store)
        btn_new = QPushButton("New…")
        btn_new.setObjectName("secondaryBtn")
        btn_new.clicked.connect(self._new_store)
        btn_reload = QPushButton("Reload")
        btn_reload.setObjectName("secondaryBtn")
        btn_reload.clicked.connect(self._reload_store)
        sl.addWidget(self._file_edit, 1)
        sl.addWidget(btn_browse)
        sl.addWidget(btn_new)
        sl.addWidget(btn_reload)
        root.addWidget(store_card)

        # Main split: Vault Editor (left) + Smart Generator (right)
        split = QHBoxLayout()
        split.setSpacing(12)

        # Left: Editor card
        ed_card = make_card()
        el = QVBoxLayout(ed_card)
        el.setContentsMargins(14, 12, 14, 12)
        el.setSpacing(8)

        add_row = QHBoxLayout()
        self._quick_add = QLineEdit()
        self._quick_add.setPlaceholderText("Type a password and press Enter to add…")
        self._quick_add.returnPressed.connect(self._add_single)
        btn_add = QPushButton("+ Add")
        btn_add.clicked.connect(self._add_single)
        add_row.addWidget(self._quick_add, 1)
        add_row.addWidget(btn_add)
        el.addLayout(add_row)

        self._editor = QPlainTextEdit()
        self._editor.setPlaceholderText("One password per line…")
        self._editor.textChanged.connect(self._update_count)
        el.addWidget(self._editor, 1)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(6)
        btn_save = QPushButton("Save Vault")
        btn_save.clicked.connect(self._save_vault)
        btn_append = QPushButton("Import .txt…")
        btn_append.setObjectName("secondaryBtn")
        btn_append.clicked.connect(self._import_txt)
        btn_dedupe = QPushButton("Deduplicate")
        btn_dedupe.setObjectName("secondaryBtn")
        btn_dedupe.clicked.connect(lambda: self._clean("none"))
        btn_sort = QPushButton("Sort A-Z")
        btn_sort.setObjectName("secondaryBtn")
        btn_sort.clicked.connect(lambda: self._clean("alpha"))
        btn_case = QPushButton("+ Case Variants")
        btn_case.setObjectName("secondaryBtn")
        btn_case.clicked.connect(self._expand_case)
        btn_clear = QPushButton("Clear")
        btn_clear.setObjectName("secondaryBtn")
        btn_clear.clicked.connect(self._editor.clear)
        for b in (btn_save, btn_append, btn_dedupe, btn_sort, btn_case, btn_clear):
            tools_row.addWidget(b)
        el.addLayout(tools_row)

        self._count_lbl = QLabel("0 passwords")
        self._count_lbl.setObjectName("mutedLabel")
        el.addWidget(self._count_lbl)

        split.addWidget(ed_card, 3)

        # Right: Smart Generator card
        gen_card = make_card()
        gl = QVBoxLayout(gen_card)
        gl.setContentsMargins(14, 12, 14, 12)
        gl.setSpacing(10)

        gh = QLabel("Smart Candidate Generator")
        gh.setObjectName("sectionTitle")
        gl.addWidget(gh)

        tabs = QTabWidget()
        tabs.addTab(self._build_date_tab(), "Dates / DOB")
        tabs.addTab(self._build_pin_tab(), "PIN Range")
        tabs.addTab(self._build_pattern_tab(), "Pattern")
        gl.addWidget(tabs, 1)

        # Recent hits section
        hits_hdr = QHBoxLayout()
        hl = QLabel("Recent Cracked Hits (auto-tried first)")
        hl.setObjectName("mutedLabel")
        btn_clear_hits = QPushButton("Clear Cache")
        btn_clear_hits.setObjectName("tableBtn")
        btn_clear_hits.clicked.connect(self._clear_hits)
        hits_hdr.addWidget(hl, 1)
        hits_hdr.addWidget(btn_clear_hits)
        gl.addLayout(hits_hdr)

        self._hits_lbl = QLabel("None yet.")
        self._hits_lbl.setObjectName("monoLabel")
        self._hits_lbl.setWordWrap(True)
        gl.addWidget(self._hits_lbl)

        split.addWidget(gen_card, 2)
        root.addLayout(split, 1)

    def _build_date_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        desc = QLabel("Great for bank statements & tax PDFs (e.g. NAME + DDMMYYYY or DDMM).")
        desc.setObjectName("mutedLabel")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("From:"))
        self._dt_from = QDateEdit(QDate(1990, 1, 1))
        self._dt_from.setCalendarPopup(True)
        self._dt_from.setDisplayFormat("yyyy-MM-dd")
        r1.addWidget(self._dt_from, 1)
        r1.addWidget(QLabel("To:"))
        self._dt_to = QDateEdit(QDate(1995, 12, 31))
        self._dt_to.setCalendarPopup(True)
        self._dt_to.setDisplayFormat("yyyy-MM-dd")
        r1.addWidget(self._dt_to, 1)
        lay.addLayout(r1)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Format:"))
        self._dt_fmt = QComboBox()
        for key, _code, ex in DATE_FORMATS:
            self._dt_fmt.addItem(f"{key}  ({ex})", key)
        r2.addWidget(self._dt_fmt, 1)
        lay.addLayout(r2)

        r3 = QHBoxLayout()
        self._dt_prefix = QLineEdit()
        self._dt_prefix.setPlaceholderText("Prefix (e.g. JOHN)")
        self._dt_suffix = QLineEdit()
        self._dt_suffix.setPlaceholderText("Suffix (optional)")
        r3.addWidget(self._dt_prefix)
        r3.addWidget(self._dt_suffix)
        lay.addLayout(r3)

        btn = QPushButton("Generate & Append to Vault")
        btn.clicked.connect(self._gen_dates)
        lay.addWidget(btn)
        lay.addStretch()
        return w

    def _build_pin_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Start:"))
        self._pin_start = QSpinBox()
        self._pin_start.setRange(0, 999999)
        self._pin_start.setValue(0)
        r1.addWidget(self._pin_start)
        r1.addWidget(QLabel("End:"))
        self._pin_end = QSpinBox()
        self._pin_end.setRange(0, 999999)
        self._pin_end.setValue(9999)
        r1.addWidget(self._pin_end)
        r1.addWidget(QLabel("Digits:"))
        self._pin_width = QSpinBox()
        self._pin_width.setRange(1, 10)
        self._pin_width.setValue(4)
        r1.addWidget(self._pin_width)
        lay.addLayout(r1)

        r2 = QHBoxLayout()
        self._pin_prefix = QLineEdit()
        self._pin_prefix.setPlaceholderText("Prefix (optional)")
        self._pin_suffix = QLineEdit()
        self._pin_suffix.setPlaceholderText("Suffix (optional)")
        r2.addWidget(self._pin_prefix)
        r2.addWidget(self._pin_suffix)
        lay.addLayout(r2)

        btn = QPushButton("Generate PINs & Append")
        btn.clicked.connect(self._gen_pins)
        lay.addWidget(btn)
        lay.addStretch()
        return w

    def _build_pattern_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        desc = QLabel("Use {start-end} ranges. Example: RAHU{01-31}{01-12} or INV_{000-999}")
        desc.setObjectName("mutedLabel")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self._pat_edit = QLineEdit()
        self._pat_edit.setProperty("mono", True)
        self._pat_edit.setPlaceholderText("RAHU{01-31}{01-12}")
        lay.addWidget(self._pat_edit)

        btn = QPushButton("Expand Pattern & Append")
        btn.clicked.connect(self._gen_pattern)
        lay.addWidget(btn)
        lay.addStretch()
        return w

    # ── Logic ───────────────────────────────────────────────────────────────

    def _load(self) -> None:
        store = cfg.load_password_store_path()
        self._file_edit.setText(store)
        if store and Path(store).is_file():
            try:
                self._editor.setPlainText(Path(store).read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                self._editor.setPlainText(cfg.load_last_passwords())
        else:
            self._editor.setPlainText(cfg.load_last_passwords())
        self.refresh_hits()
        self._update_count()

    def refresh_hits(self) -> None:
        hits = cfg.load_recent_hit_passwords()
        if hits:
            preview = ", ".join(hits[:8])
            if len(hits) > 8:
                preview += f" (+{len(hits) - 8} more)"
            self._hits_lbl.setText(preview)
        else:
            self._hits_lbl.setText("None yet.")

    def _clear_hits(self) -> None:
        cfg.clear_recent_hit_passwords()
        self.refresh_hits()
        self._toast.show_message("Cleared recent hit cache.", "info")

    def _update_count(self) -> None:
        lines = [l for l in self._editor.toPlainText().splitlines() if l.strip()]
        self._count_lbl.setText(f"{len(lines):,} passwords in vault")

    def _append_candidates(self, items: list[str]) -> None:
        if not items:
            self._toast.show_message("No candidates generated.", "warning")
            return
        existing = self._editor.toPlainText().strip()
        combined = (existing + "\n" + "\n".join(items)) if existing else "\n".join(items)
        cleaned, _orig, final = clean_password_text(combined, dedupe=True)
        self._editor.setPlainText(cleaned)
        self._save_vault(silent=True)
        self._toast.show_message(f"Added candidates — vault now has {final:,} unique passwords.", "success")

    def _add_single(self) -> None:
        pwd = self._quick_add.text().strip()
        if not pwd:
            return
        self._quick_add.clear()
        self._append_candidates([pwd])

    def _clean(self, sort_mode: str) -> None:
        cleaned, orig, final = clean_password_text(
            self._editor.toPlainText(), dedupe=True, sort_mode=sort_mode
        )
        self._editor.setPlainText(cleaned)
        removed = orig - final
        self._toast.show_message(f"Cleaned: {final:,} unique passwords ({removed:,} duplicates removed).", "info")

    def _expand_case(self) -> None:
        words = [l.strip() for l in self._editor.toPlainText().splitlines() if l.strip()]
        if not words:
            return
        variants = generate_case_variants(words)
        self._append_candidates(variants)

    def _gen_dates(self) -> None:
        qd1 = self._dt_from.date()
        qd2 = self._dt_to.date()
        d1 = date(qd1.year(), qd1.month(), qd1.day())
        d2 = date(qd2.year(), qd2.month(), qd2.day())
        items = generate_dates(
            d1,
            d2,
            fmt_key=self._dt_fmt.currentData(),
            prefix=self._dt_prefix.text(),
            suffix=self._dt_suffix.text(),
        )
        self._append_candidates(items)

    def _gen_pins(self) -> None:
        items = generate_pins(
            self._pin_start.value(),
            self._pin_end.value(),
            width=self._pin_width.value(),
            prefix=self._pin_prefix.text(),
            suffix=self._pin_suffix.text(),
        )
        self._append_candidates(items)

    def _gen_pattern(self) -> None:
        pat = self._pat_edit.text().strip()
        if not pat:
            return
        items = expand_numeric_pattern(pat)
        self._append_candidates(items)

    def _browse_store(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Password Store File", self._file_edit.text() or str(Path.home()),
            "Text Files (*.txt);;All Files (*)"
        )
        if path:
            self._file_edit.setText(path)
            cfg.save_password_store_path(path)
            self._reload_store()

    def _new_store(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Create Password Store File", str(Path.home() / "passwords.txt"),
            "Text Files (*.txt);;All Files (*)"
        )
        if path:
            self._file_edit.setText(path)
            self._save_vault()

    def _reload_store(self) -> None:
        path = self._file_edit.text().strip()
        if not path or not Path(path).is_file():
            self._toast.show_message("Store file not found.", "warning")
            return
        try:
            self._editor.setPlainText(Path(path).read_text(encoding="utf-8", errors="ignore"))
            self._toast.show_message(f"Loaded {Path(path).name}.", "info")
        except OSError as exc:
            QMessageBox.warning(self, "Read Error", str(exc))

    def _import_txt(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Wordlist", "", "Text Files (*.txt);;All Files (*)"
        )
        if not path:
            return
        try:
            lines = Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()
            self._append_candidates(lines)
        except OSError as exc:
            QMessageBox.warning(self, "Read Error", str(exc))

    def _save_vault(self, *, silent: bool = False) -> None:
        text = self._editor.toPlainText()
        cfg.save_last_passwords(text)
        store = self._file_edit.text().strip()
        cfg.save_password_store_path(store)
        if store:
            try:
                Path(store).parent.mkdir(parents=True, exist_ok=True)
                Path(store).write_text(text, encoding="utf-8")
            except OSError as exc:
                QMessageBox.warning(self, "Save Error", f"Could not write store file:\n{exc}")
                return
        self.passwords_changed.emit()
        if not silent:
            cnt = len([l for l in text.splitlines() if l.strip()])
            self._toast.show_message(f"Saved {cnt:,} passwords.", "success")
