from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QGridLayout
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

import core.config as cfg


class ActionButton(QPushButton):
    """Large landing-page action button with title + description."""

    def __init__(self, emoji: str, title: str, desc: str, color: str, parent=None):
        super().__init__(parent)
        self.setFixedHeight(86)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                color: #ffffff;
                border: none;
                border-radius: 12px;
                padding: 10px 16px;
                text-align: left;
                font-weight: 700;
                font-size: 12pt;
            }}
            QPushButton:hover   {{ border: 2px solid #ffffff; }}
            QPushButton:pressed {{ border: 2px solid #ffffff; }}
        """)
        self.setText(f"{emoji}  {title}\n{desc}")
        self.setToolTip(desc)


class WelcomePage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Welcome to PDF Pass")
        self.setSubTitle(
            "Bulk PDF password unlocker — crack, unlock and save PDFs automatically."
        )
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 14, 20, 14)

        # ── Hero row ──────────────────────────────────────────────────────
        top = QHBoxLayout()
        top.setSpacing(20)

        logo = QLabel("PDF\nPass")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(110, 80)
        f = QFont()
        f.setPointSize(20)
        f.setBold(True)
        logo.setFont(f)
        logo.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            " stop:0 #4f8ef7, stop:1 #38b2ac);"
            "color: white; border-radius: 14px; padding: 6px;"
        )
        top.addWidget(logo)

        tagline = QLabel(
            "<b style='font-size:12pt; color:#4f8ef7;'>"
            "Open any password-protected PDF — automatically.</b><br><br>"
            "Pick a flow below, or just drop PDFs into your Hot Directory "
            "and they're unlocked the moment they land."
        )
        tagline.setWordWrap(True)
        tagline.setTextFormat(Qt.TextFormat.RichText)
        tagline.setStyleSheet("font-size: 10.5pt; line-height: 1.5;")
        top.addWidget(tagline, 1)
        layout.addLayout(top)

        # ── Action buttons ────────────────────────────────────────────────
        grid = QGridLayout()
        grid.setSpacing(12)

        self.btn_quick = ActionButton(
            "🚀", "Quick Convert",
            "Pick files, hit convert, done — uses your configured settings.",
            "#38a169"
        )
        self.btn_quick.clicked.connect(self._go_quick)

        self.btn_wizard = ActionButton(
            "🧭", "Step-by-Step Wizard",
            "Full control: pick files, review passwords, watch progress, choose what to save.",
            "#4f8ef7"
        )
        self.btn_wizard.clicked.connect(self._go_wizard)

        self.btn_settings = ActionButton(
            "⚙", "Settings",
            "Output naming & location, hot directory, password store, theme.",
            "#4a5578"
        )
        self.btn_settings.clicked.connect(self._go_settings)

        grid.addWidget(self.btn_quick, 0, 0)
        grid.addWidget(self.btn_wizard, 0, 1)
        grid.addWidget(self.btn_settings, 1, 0, 1, 2)
        layout.addLayout(grid)

        # ── Hot directory status card ─────────────────────────────────────
        hot_card = QFrame()
        hot_card.setObjectName("card")
        hot_layout = QHBoxLayout(hot_card)
        hot_layout.setContentsMargins(12, 8, 12, 8)
        hot_layout.setSpacing(10)

        hot_icon = QLabel("🔥")
        hot_icon.setStyleSheet("font-size: 16pt; background: transparent; border: none;")
        hot_layout.addWidget(hot_icon)

        self._hot_status = QLabel()
        self._hot_status.setWordWrap(True)
        hot_layout.addWidget(self._hot_status, 1)

        self._btn_hot_cfg = QPushButton("Configure…")
        self._btn_hot_cfg.setObjectName("hotBtn")
        self._btn_hot_cfg.setFixedHeight(30)
        self._btn_hot_cfg.clicked.connect(self._go_settings)
        hot_layout.addWidget(self._btn_hot_cfg)

        layout.addWidget(hot_card)

        layout.addStretch()

        # ── Compat note ───────────────────────────────────────────────────
        compat = QLabel(
            "✓  Supports all PDF encryption: "
            "RC4 40-bit · RC4 128-bit · AES 128-bit · AES 256-bit  (PDF 1.0 – PDF 2.0)"
        )
        compat.setStyleSheet(
            "color: #68d391; font-size: 8.5pt; font-weight: 600;"
            "background-color: rgba(56,178,172,0.08);"
            "border: 1px solid rgba(56,178,172,0.3);"
            "border-radius: 6px; padding: 6px 12px;"
        )
        compat.setWordWrap(True)
        layout.addWidget(compat)

    # ── Navigation ─────────────────────────────────────────────────────────

    def _go_quick(self):
        wiz = self.wizard()
        if wiz is not None and hasattr(wiz, "go_quick_convert"):
            wiz.go_quick_convert()

    def _go_wizard(self):
        wiz = self.wizard()
        if wiz is not None:
            wiz.next()

    def _go_settings(self):
        wiz = self.wizard()
        if wiz is not None and hasattr(wiz, "_open_settings"):
            wiz._open_settings()

    # ── Status ─────────────────────────────────────────────────────────────

    def initializePage(self):
        enabled = cfg.load_hot_dir_enabled()
        path = cfg.load_hot_dir_path()
        store = cfg.load_password_store_path()
        pwds = len(cfg.load_passwords_from_store())

        if enabled and path:
            if pwds:
                self._hot_status.setText(
                    f"<b style='color:#68d391;'>Hot Directory is ACTIVE</b> "
                    f"— PDFs dropped in <b>{path}</b> are unlocked automatically "
                    f"using your password store ({pwds:,} passwords)."
                )
            else:
                self._hot_status.setText(
                    f"<b style='color:#f6ad55;'>Hot Directory active but no passwords</b> "
                    f"— watching <b>{path}</b>, but the password store is empty. "
                    "Add passwords in Settings → Manage Passwords."
                )
        elif enabled:
            self._hot_status.setText(
                "<b style='color:#f6ad55;'>Hot Directory enabled but no folder set</b> "
                "— pick a folder in Settings."
            )
        else:
            self._hot_status.setText(
                "<b style='color:#718096;'>Hot Directory is off.</b> "
                "Enable it in Settings to auto-unlock any PDF dropped into a watched folder."
            )
