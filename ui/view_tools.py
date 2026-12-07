"""
PDF Tools view:
  Tab 1: PDF Security Inspector (encryption, pages, permissions matrix, metadata)
  Tab 2: Protect / Encrypt PDF (AES-256 / AES-128, user/owner password, permissions)
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.history import HistoryStore
from core.pdf_engine import encrypt_pdf, format_size, inspect_pdf
from core.win_integration import reveal_in_explorer
from ui.widgets import ToastBanner, make_card


class PDFToolsView(QWidget):
    history_updated = Signal()

    def __init__(self, history: HistoryStore, parent=None):
        super().__init__(parent)
        self._history = history
        self._setup_ui()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        t = QLabel("PDF Tools")
        t.setObjectName("pageTitle")
        sub = QLabel("Inspect encryption & permission flags, or protect PDFs with AES-256 encryption.")
        sub.setObjectName("pageSubtitle")
        root.addWidget(t)
        root.addWidget(sub)

        self._toast = ToastBanner()
        root.addWidget(self._toast)

        tabs = QTabWidget()
        tabs.addTab(self._build_inspector_tab(), "Security Inspector")
        tabs.addTab(self._build_protect_tab(), "Protect / Encrypt PDF")
        root.addWidget(tabs, 1)

    # ── Tab 1: Inspector ────────────────────────────────────────────────────

    def _build_inspector_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        pick = QHBoxLayout()
        pick.setSpacing(8)
        self._insp_path = QLineEdit()
        self._insp_path.setProperty("mono", True)
        self._insp_path.setPlaceholderText("Select a PDF file to inspect…")
        btn_pick = QPushButton("Browse PDF…")
        btn_pick.setObjectName("accentOutlineBtn")
        btn_pick.clicked.connect(self._browse_inspect)
        self._insp_pwd = QLineEdit()
        self._insp_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self._insp_pwd.setPlaceholderText("Password (if locked)")
        self._insp_pwd.setFixedWidth(180)
        btn_run = QPushButton("Inspect")
        btn_run.clicked.connect(self._run_inspect)
        pick.addWidget(self._insp_path, 1)
        pick.addWidget(btn_pick)
        pick.addWidget(self._insp_pwd)
        pick.addWidget(btn_run)
        lay.addLayout(pick)

        split = QHBoxLayout()
        split.setSpacing(12)

        # Left summary card
        meta_card = make_card()
        form = QFormLayout(meta_card)
        form.setContentsMargins(14, 12, 14, 12)
        form.setSpacing(8)
        self._f_status = QLabel("—")
        self._f_enc = QLabel("—")
        self._f_ver = QLabel("—")
        self._f_pages = QLabel("—")
        self._f_size = QLabel("—")
        self._f_title = QLabel("—")
        self._f_author = QLabel("—")
        self._f_producer = QLabel("—")
        for lbl in (
            self._f_status, self._f_enc, self._f_ver, self._f_pages,
            self._f_size, self._f_title, self._f_author, self._f_producer,
        ):
            lbl.setWordWrap(True)
        form.addRow("Status:", self._f_status)
        form.addRow("Encryption:", self._f_enc)
        form.addRow("PDF Version:", self._f_ver)
        form.addRow("Pages:", self._f_pages)
        form.addRow("File Size:", self._f_size)
        form.addRow("Title:", self._f_title)
        form.addRow("Author:", self._f_author)
        form.addRow("Producer:", self._f_producer)
        split.addWidget(meta_card, 1)

        # Right permissions table
        self._perm_table = QTableWidget()
        self._perm_table.setColumnCount(2)
        self._perm_table.setHorizontalHeaderLabels(["Permission", "Allowed"])
        self._perm_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._perm_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._perm_table.verticalHeader().setVisible(False)
        self._perm_table.setAlternatingRowColors(True)
        split.addWidget(self._perm_table, 1)

        lay.addLayout(split, 1)
        return w

    def _browse_inspect(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select PDF to Inspect", "", "PDF Files (*.pdf)")
        if path:
            self._insp_path.setText(path)
            self._run_inspect()

    def _run_inspect(self) -> None:
        path = self._insp_path.text().strip()
        if not path or not Path(path).is_file():
            self._toast.show_message("Select a valid PDF file first.", "warning")
            return
        info = inspect_pdf(path, password=self._insp_pwd.text())
        if info.error:
            self._f_status.setText(f"Error: {info.error}")
            self._perm_table.setRowCount(0)
            return

        if info.needs_user_password:
            self._f_status.setText("Locked (User Password Required)")
        elif info.has_owner_restrictions:
            self._f_status.setText("Owner-Restricted (Opens without password)")
        elif info.is_encrypted:
            self._f_status.setText("Encrypted (Unlocked with provided password)")
        else:
            self._f_status.setText("Unencrypted / Open")

        self._f_enc.setText(info.encryption_label)
        self._f_ver.setText(info.pdf_version or "—")
        self._f_pages.setText(str(info.page_count) if info.page_count is not None else "—")
        self._f_size.setText(format_size(info.size_bytes))
        self._f_title.setText(info.title or "—")
        self._f_author.setText(info.author or "—")
        self._f_producer.setText(info.producer or info.creator or "—")

        self._perm_table.setRowCount(len(info.permissions))
        for r, (k, allowed) in enumerate(info.permissions.items()):
            self._perm_table.setItem(r, 0, QTableWidgetItem(k))
            val = QTableWidgetItem("Allowed" if allowed else "Restricted")
            val.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            val.setForeground(QColor("#22c55e" if allowed else "#ef4444"))
            self._perm_table.setItem(r, 1, val)

    # ── Tab 2: Protect / Encrypt ────────────────────────────────────────────

    def _build_protect_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        card = make_card()
        form = QFormLayout(card)
        form.setContentsMargins(16, 14, 16, 14)
        form.setSpacing(10)

        src_row = QHBoxLayout()
        self._enc_src = QLineEdit()
        self._enc_src.setProperty("mono", True)
        self._enc_src.setPlaceholderText("Select source PDF…")
        b_src = QPushButton("Browse…")
        b_src.setObjectName("accentOutlineBtn")
        b_src.clicked.connect(self._browse_enc_src)
        src_row.addWidget(self._enc_src, 1)
        src_row.addWidget(b_src)
        form.addRow("Source PDF:", src_row)

        dst_row = QHBoxLayout()
        self._enc_dst = QLineEdit()
        self._enc_dst.setProperty("mono", True)
        self._enc_dst.setPlaceholderText("Output encrypted PDF path…")
        b_dst = QPushButton("Save As…")
        b_dst.setObjectName("secondaryBtn")
        b_dst.clicked.connect(self._browse_enc_dst)
        dst_row.addWidget(self._enc_dst, 1)
        dst_row.addWidget(b_dst)
        form.addRow("Output PDF:", dst_row)

        self._enc_user_pwd = QLineEdit()
        self._enc_user_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self._enc_user_pwd.setPlaceholderText("Password required to open PDF (optional if owner-only)")
        form.addRow("User Password:", self._enc_user_pwd)

        self._enc_owner_pwd = QLineEdit()
        self._enc_owner_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self._enc_owner_pwd.setPlaceholderText("Optional separate owner/permissions password")
        form.addRow("Owner Password:", self._enc_owner_pwd)

        self._enc_algo = QComboBox()
        self._enc_algo.addItem("AES-256 (Recommended, PDF 1.7/2.0)", True)
        self._enc_algo.addItem("AES-128 (Legacy compatible)", False)
        form.addRow("Encryption:", self._enc_algo)

        perm_row = QHBoxLayout()
        perm_row.setSpacing(14)
        self._p_print = QCheckBox("Allow Printing")
        self._p_print.setChecked(True)
        self._p_copy = QCheckBox("Allow Copying Text")
        self._p_copy.setChecked(False)
        self._p_mod = QCheckBox("Allow Editing")
        self._p_mod.setChecked(False)
        self._p_ann = QCheckBox("Allow Comments")
        self._p_ann.setChecked(True)
        for cb in (self._p_print, self._p_copy, self._p_mod, self._p_ann):
            perm_row.addWidget(cb)
        perm_row.addStretch()
        form.addRow("Permissions:", perm_row)

        lay.addWidget(card)

        btn_row = QHBoxLayout()
        btn_enc = QPushButton("Encrypt & Save PDF")
        btn_enc.setMinimumHeight(36)
        btn_enc.clicked.connect(self._run_encrypt)
        btn_row.addWidget(btn_enc)
        btn_row.addStretch()
        lay.addLayout(btn_row)
        lay.addStretch()
        return w

    def _browse_enc_src(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Source PDF", "", "PDF Files (*.pdf)")
        if path:
            self._enc_src.setText(path)
            p = Path(path)
            self._enc_dst.setText(str(p.parent / f"{p.stem}_protected.pdf"))

    def _browse_enc_dst(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Encrypted PDF As", self._enc_dst.text() or str(Path.home() / "protected.pdf"),
            "PDF Files (*.pdf)"
        )
        if path:
            self._enc_dst.setText(path)

    def _run_encrypt(self) -> None:
        src = self._enc_src.text().strip()
        dst = self._enc_dst.text().strip()
        user_pwd = self._enc_user_pwd.text()
        owner_pwd = self._enc_owner_pwd.text()

        if not src or not Path(src).is_file():
            self._toast.show_message("Select a valid source PDF.", "warning")
            return
        if not dst:
            self._toast.show_message("Choose an output path.", "warning")
            return
        if not user_pwd and not owner_pwd:
            self._toast.show_message("Enter at least a User or Owner password.", "warning")
            return

        aes_256 = bool(self._enc_algo.currentData())
        try:
            saved = encrypt_pdf(
                src,
                dst,
                user_pwd,
                owner_password=owner_pwd,
                aes_256=aes_256,
                allow_print=self._p_print.isChecked(),
                allow_copy=self._p_copy.isChecked(),
                allow_modify=self._p_mod.isChecked(),
                allow_annotate=self._p_ann.isChecked(),
            )
            self._history.add(
                source_path=src,
                output_path=saved,
                status="locked",
                encryption="AES-256" if aes_256 else "AES-128",
                mode="tools",
                note="Encrypted via PDF Tools",
            )
            self.history_updated.emit()
            self._toast.show_message(f"Encrypted PDF saved to {Path(saved).name}.", "success")
            reveal_in_explorer(saved)
        except Exception as exc:
            QMessageBox.critical(self, "Encryption Failed", str(exc))
