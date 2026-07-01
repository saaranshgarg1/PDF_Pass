from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class WelcomePage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Welcome to PDF Pass")
        self.setSubTitle(
            "Bulk PDF password unlocker — crack and remove passwords from any number of PDFs."
        )
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(16, 16, 16, 16)

        # Logo + tagline row
        top = QHBoxLayout()

        logo = QLabel("PDF\nPass")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(110, 80)
        f = QFont()
        f.setPointSize(20)
        f.setBold(True)
        logo.setFont(f)
        logo.setStyleSheet(
            "background-color: #0078d7; color: white;"
            "border-radius: 10px; padding: 6px;"
        )
        top.addWidget(logo)
        top.addSpacing(20)

        tagline = QLabel(
            "<b>Open any password-protected PDF without knowing the password</b><br><br>"
            "Supply a wordlist, let PDF Pass try every combination, "
            "then save clean unlocked copies — all in one step."
        )
        tagline.setWordWrap(True)
        tagline.setTextFormat(Qt.TextFormat.RichText)
        tagline.setStyleSheet("font-size: 10pt; color: #1a1a2e;")
        top.addWidget(tagline, 1)
        layout.addLayout(top)

        # Divider
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #d0d0d0;")
        layout.addWidget(line)

        # Steps
        steps_lbl = QLabel("<b>How it works — 4 steps:</b>")
        steps_lbl.setTextFormat(Qt.TextFormat.RichText)
        steps_lbl.setStyleSheet("font-size: 10pt;")
        layout.addWidget(steps_lbl)

        steps = [
            ("1", "#0078d7", "Add PDF files",
             "Single file or an entire folder — drag & drop supported."),
            ("2", "#0078d7", "Load password list",
             "Paste passwords manually or load a .txt wordlist file."),
            ("3", "#0078d7", "Automatic bruteforce",
             "Each password is tested against each PDF. Progress shown live."),
            ("4", "#1a7f37", "Review & save",
             "Cracked passwords shown per file. One click to save unlocked copy."),
        ]

        for num, color, title, desc in steps:
            row = QHBoxLayout()
            row.setSpacing(12)

            badge = QLabel(num)
            badge.setFixedSize(28, 28)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet(
                f"background-color: {color}; color: white;"
                "border-radius: 14px; font-weight: bold; font-size: 10pt;"
            )
            row.addWidget(badge)

            txt = QLabel(f"<b>{title}</b> — {desc}")
            txt.setTextFormat(Qt.TextFormat.RichText)
            txt.setWordWrap(True)
            txt.setStyleSheet("font-size: 9pt;")
            row.addWidget(txt, 1)
            layout.addLayout(row)

        layout.addStretch()

        # Compat note
        compat = QLabel(
            "Supports all PDF encryption: RC4 40-bit · RC4 128-bit · "
            "AES 128-bit · AES 256-bit  (PDF 1.0 – PDF 2.0)"
        )
        compat.setStyleSheet(
            "color: #555; font-size: 8pt; "
            "background-color: #f5f5f5; border-radius: 4px; padding: 6px 10px;"
        )
        compat.setWordWrap(True)
        layout.addWidget(compat)
