"""
Windows 11 Fluent-inspired Dark & Light themes for PDF Pass.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from core.win_integration import (
    apply_window_chrome,
    detect_system_dark_mode,
    resource_path,
)

DARK_TOKENS = {
    "bg": "#111318",
    "sidebar": "#161922",
    "card": "#1b1f2a",
    "elevated": "#222736",
    "input": "#13161f",
    "border": "#2a3042",
    "border_subtle": "#222738",
    "accent": "#3b82f6",
    "accent_hover": "#2563eb",
    "accent_pressed": "#1d4ed8",
    "accent_soft": "rgba(59, 130, 246, 0.14)",
    "teal": "#14b8a6",
    "text": "#f1f5f9",
    "text_secondary": "#94a3b8",
    "text_muted": "#64748b",
    "success": "#22c55e",
    "success_bg": "rgba(34, 197, 94, 0.14)",
    "warning": "#f59e0b",
    "warning_bg": "rgba(245, 158, 11, 0.14)",
    "danger": "#ef4444",
    "danger_hover": "#dc2626",
    "danger_bg": "rgba(239, 68, 68, 0.14)",
    "row_alt": "#161a24",
    "row_hover": "#1f2433",
    "disabled_bg": "#181c26",
    "disabled_text": "#475569",
    "chevron": "assets/chevron_down_dark.svg",
}

LIGHT_TOKENS = {
    "bg": "#f3f5f9",
    "sidebar": "#e9eef5",
    "card": "#ffffff",
    "elevated": "#f8fafc",
    "input": "#ffffff",
    "border": "#d0d9e6",
    "border_subtle": "#e2e8f0",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "accent_pressed": "#1e40af",
    "accent_soft": "rgba(37, 99, 235, 0.10)",
    "teal": "#0d9488",
    "text": "#0f172a",
    "text_secondary": "#475569",
    "text_muted": "#64748b",
    "success": "#16a34a",
    "success_bg": "rgba(22, 163, 74, 0.12)",
    "warning": "#d97706",
    "warning_bg": "rgba(217, 119, 6, 0.12)",
    "danger": "#dc2626",
    "danger_hover": "#b91c1c",
    "danger_bg": "rgba(220, 38, 38, 0.10)",
    "row_alt": "#f8fafc",
    "row_hover": "#eef3fa",
    "disabled_bg": "#edf1f7",
    "disabled_text": "#94a3b8",
    "chevron": "assets/chevron_down_light.svg",
}


def resolve_is_dark(theme_mode: str) -> bool:
    if theme_mode == "light":
        return False
    if theme_mode == "dark":
        return True
    return detect_system_dark_mode()


def get_tokens(is_dark: bool) -> dict[str, str]:
    return DARK_TOKENS if is_dark else LIGHT_TOKENS


def build_palette(is_dark: bool) -> QPalette:
    t = get_tokens(is_dark)
    R = QPalette.ColorRole
    G = QPalette.ColorGroup
    p = QPalette()
    p.setColor(R.Window, QColor(t["bg"]))
    p.setColor(R.WindowText, QColor(t["text"]))
    p.setColor(R.Base, QColor(t["input"]))
    p.setColor(R.AlternateBase, QColor(t["row_alt"]))
    p.setColor(R.Text, QColor(t["text"]))
    p.setColor(R.BrightText, QColor("#ffffff"))
    p.setColor(R.Button, QColor(t["card"]))
    p.setColor(R.ButtonText, QColor(t["text"]))
    p.setColor(R.Highlight, QColor(t["accent"]))
    p.setColor(R.HighlightedText, QColor("#ffffff"))
    p.setColor(R.Link, QColor(t["accent"]))
    p.setColor(R.ToolTipBase, QColor(t["card"]))
    p.setColor(R.ToolTipText, QColor(t["text"]))
    p.setColor(R.PlaceholderText, QColor(t["text_muted"]))
    p.setColor(G.Disabled, R.Text, QColor(t["disabled_text"]))
    p.setColor(G.Disabled, R.WindowText, QColor(t["disabled_text"]))
    p.setColor(G.Disabled, R.ButtonText, QColor(t["disabled_text"]))
    p.setColor(G.Disabled, R.Base, QColor(t["disabled_bg"]))
    return p


def build_stylesheet(is_dark: bool) -> str:
    t = get_tokens(is_dark)
    check_url = resource_path("assets/check.svg").as_posix()
    chevron_url = resource_path(t["chevron"]).as_posix()

    return f"""
/* ── Global ── */
QWidget {{
    font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", "Ubuntu", sans-serif;
    font-size: 9.5pt;
    color: {t["text"]};
}}

QMainWindow, QDialog, QMessageBox {{
    background-color: {t["bg"]};
}}

QLabel {{
    color: {t["text"]};
    background-color: transparent;
}}

QLabel#pageTitle {{
    font-size: 16pt;
    font-weight: 700;
    color: {t["text"]};
}}

QLabel#pageSubtitle {{
    font-size: 9.5pt;
    color: {t["text_secondary"]};
}}

QLabel#sectionTitle {{
    font-size: 10pt;
    font-weight: 700;
    color: {t["text"]};
}}

QLabel#mutedLabel {{
    font-size: 9pt;
    color: {t["text_secondary"]};
}}

QLabel#monoLabel {{
    font-family: "Cascadia Code", "Consolas", "JetBrains Mono", monospace;
    font-size: 9pt;
    color: {t["text"]};
}}

QLabel#pillAccent {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border: 1px solid {t["accent"]};
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}}

QLabel#pillSuccess {{
    background-color: {t["success_bg"]};
    color: {t["success"]};
    border: 1px solid {t["success"]};
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}}

QLabel#pillWarning {{
    background-color: {t["warning_bg"]};
    color: {t["warning"]};
    border: 1px solid {t["warning"]};
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}}

QLabel#pillDanger {{
    background-color: {t["danger_bg"]};
    color: {t["danger"]};
    border: 1px solid {t["danger"]};
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 8.5pt;
    font-weight: 600;
}}

/* ── Sidebar ── */
QFrame#sidebar {{
    background-color: {t["sidebar"]};
    border-right: 1px solid {t["border"]};
}}

QPushButton#navBtn {{
    background-color: transparent;
    color: {t["text_secondary"]};
    border: none;
    border-left: 3px solid transparent;
    border-radius: 6px;
    padding: 9px 14px;
    text-align: left;
    font-weight: 500;
    font-size: 9.5pt;
    min-height: 22px;
    min-width: 0px;
}}

QPushButton#navBtn:hover {{
    background-color: {t["elevated"]};
    color: {t["text"]};
}}

QPushButton#navBtn[active="true"] {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border-left: 3px solid {t["accent"]};
    font-weight: 700;
}}

/* ── Cards & Containers ── */
QFrame#card {{
    background-color: {t["card"]};
    border: 1px solid {t["border"]};
    border-radius: 10px;
}}

QFrame#previewCard {{
    background-color: {t["elevated"]};
    border: 1px solid {t["border"]};
    border-radius: 8px;
}}

QFrame#dropZone {{
    background-color: {t["card"]};
    border: 1.5px dashed {t["border"]};
    border-radius: 10px;
}}

QFrame#dropZone[dragging="true"] {{
    border: 2px dashed {t["accent"]};
    background-color: {t["accent_soft"]};
}}

QFrame#toastBanner {{
    background-color: {t["elevated"]};
    border: 1px solid {t["border"]};
    border-left: 4px solid {t["accent"]};
    border-radius: 6px;
}}

QFrame#toastBanner[level="success"] {{
    border-left: 4px solid {t["success"]};
}}

QFrame#toastBanner[level="warning"] {{
    border-left: 4px solid {t["warning"]};
}}

QFrame#toastBanner[level="error"] {{
    border-left: 4px solid {t["danger"]};
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

/* ── Buttons ── */
QPushButton {{
    background-color: {t["accent"]};
    color: #ffffff;
    border: none;
    padding: 6px 16px;
    border-radius: 6px;
    min-height: 30px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {t["accent_hover"]};
}}

QPushButton:pressed {{
    background-color: {t["accent_pressed"]};
}}

QPushButton:disabled {{
    background-color: {t["disabled_bg"]};
    color: {t["disabled_text"]};
}}

QPushButton#secondaryBtn {{
    background-color: {t["elevated"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    font-weight: 500;
}}

QPushButton#secondaryBtn:hover {{
    background-color: {t["row_hover"]};
    border-color: {t["accent"]};
}}

QPushButton#secondaryBtn:disabled {{
    background-color: {t["disabled_bg"]};
    color: {t["disabled_text"]};
    border-color: {t["border_subtle"]};
}}

QPushButton#accentOutlineBtn {{
    background-color: transparent;
    color: {t["accent"]};
    border: 1px solid {t["accent"]};
    font-weight: 600;
    padding: 5px 12px;
    min-height: 26px;
}}

QPushButton#accentOutlineBtn:hover {{
    background-color: {t["accent_soft"]};
}}

QPushButton#successBtn {{
    background-color: {t["success"]};
    color: #ffffff;
    font-weight: 600;
}}

QPushButton#dangerBtn {{
    background-color: {t["danger"]};
    color: #ffffff;
    font-weight: 600;
}}

QPushButton#dangerBtn:hover {{
    background-color: {t["danger_hover"]};
}}

QPushButton#chipBtn {{
    background-color: {t["elevated"]};
    color: {t["accent"]};
    border: 1px solid {t["border"]};
    border-radius: 12px;
    padding: 2px 9px;
    min-height: 20px;
    min-width: 0px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 8.5pt;
    font-weight: 600;
}}

QPushButton#chipBtn:hover {{
    background-color: {t["accent_soft"]};
    border-color: {t["accent"]};
}}

QPushButton#tableBtn {{
    background-color: {t["elevated"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 5px;
    padding: 3px 9px;
    min-height: 22px;
    min-width: 0px;
    font-size: 8.5pt;
    font-weight: 500;
}}

QPushButton#tableBtn:hover {{
    border-color: {t["accent"]};
    color: {t["accent"]};
}}

QPushButton#tablePrimaryBtn {{
    background-color: {t["accent"]};
    color: #ffffff;
    border: none;
    border-radius: 5px;
    padding: 3px 10px;
    min-height: 22px;
    min-width: 0px;
    font-size: 8.5pt;
    font-weight: 600;
}}

QPushButton#tablePrimaryBtn:hover {{
    background-color: {t["accent_hover"]};
}}

/* ── Inputs ── */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDateEdit {{
    background-color: {t["input"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    padding: 5px 9px;
    selection-background-color: {t["accent"]};
    selection-color: #ffffff;
}}

QPlainTextEdit, QLineEdit[mono="true"] {{
    font-family: "Cascadia Code", "Consolas", "JetBrains Mono", monospace;
    font-size: 9pt;
}}

QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDateEdit:focus {{
    border: 1.5px solid {t["accent"]};
}}

QLineEdit:disabled, QPlainTextEdit:disabled, QSpinBox:disabled, QDateEdit:disabled {{
    background-color: {t["disabled_bg"]};
    color: {t["disabled_text"]};
    border-color: {t["border_subtle"]};
}}

/* ── ComboBox ── */
QComboBox {{
    background-color: {t["input"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    padding: 5px 28px 5px 10px;
    min-height: 26px;
}}

QComboBox:focus {{
    border: 1.5px solid {t["accent"]};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox::down-arrow {{
    image: url("{chevron_url}");
    width: 12px;
    height: 12px;
}}

QComboBox QAbstractItemView {{
    background-color: {t["card"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    selection-background-color: {t["accent"]};
    selection-color: #ffffff;
    outline: none;
}}

/* ── CheckBox & RadioButton ── */
QCheckBox, QRadioButton {{
    color: {t["text"]};
    spacing: 8px;
}}

QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px;
    height: 16px;
}}

QCheckBox::indicator:unchecked {{
    border: 1.5px solid {t["border"]};
    border-radius: 4px;
    background-color: {t["input"]};
}}

QCheckBox::indicator:unchecked:hover {{
    border-color: {t["accent"]};
}}

QCheckBox::indicator:checked {{
    border: 1.5px solid {t["accent"]};
    border-radius: 4px;
    background-color: {t["accent"]};
    image: url("{check_url}");
}}

QRadioButton::indicator:unchecked {{
    border: 1.5px solid {t["border"]};
    border-radius: 8px;
    background-color: {t["input"]};
}}

QRadioButton::indicator:unchecked:hover {{
    border-color: {t["accent"]};
}}

QRadioButton::indicator:checked {{
    border: 1.5px solid {t["accent"]};
    border-radius: 8px;
    background: qradialgradient(
        cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 #ffffff, stop:0.42 #ffffff,
        stop:0.46 {t["accent"]}, stop:1 {t["accent"]}
    );
}}

QCheckBox:disabled, QRadioButton:disabled {{
    color: {t["disabled_text"]};
}}

/* ── Tables & Lists ── */
QTableWidget, QListWidget {{
    background-color: {t["card"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 8px;
    gridline-color: {t["border_subtle"]};
    alternate-background-color: {t["row_alt"]};
    outline: none;
}}

QTableWidget::item, QListWidget::item {{
    padding: 5px 8px;
    color: {t["text"]};
}}

QTableWidget::item:selected, QListWidget::item:selected {{
    background-color: {t["accent_soft"]};
    color: {t["text"]};
}}

QHeaderView::section {{
    background-color: {t["elevated"]};
    color: {t["text_secondary"]};
    border: none;
    border-right: 1px solid {t["border_subtle"]};
    border-bottom: 1px solid {t["border"]};
    padding: 7px 10px;
    font-weight: 700;
    font-size: 8.5pt;
}}

/* ── ProgressBar ── */
QProgressBar {{
    background-color: {t["elevated"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    text-align: center;
    height: 20px;
    color: {t["text"]};
    font-weight: 600;
    font-size: 8.5pt;
}}

QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t["accent"]}, stop:1 {t["teal"]});
    border-radius: 5px;
}}

/* ── Tabs ── */
QTabWidget::pane {{
    border: 1px solid {t["border"]};
    border-radius: 8px;
    background-color: {t["card"]};
    top: -1px;
}}

QTabBar::tab {{
    background-color: transparent;
    color: {t["text_secondary"]};
    padding: 8px 16px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 600;
}}

QTabBar::tab:selected {{
    color: {t["accent"]};
    border-bottom: 2px solid {t["accent"]};
}}

QTabBar::tab:hover:!selected {{
    color: {t["text"]};
}}

/* ── GroupBox ── */
QGroupBox {{
    background-color: {t["card"]};
    border: 1px solid {t["border"]};
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 12px 10px 12px;
    font-weight: 700;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 8px;
    left: 12px;
    color: {t["accent"]};
    font-size: 8.5pt;
}}

/* ── Menus & Tooltips ── */
QMenu {{
    background-color: {t["card"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    border-radius: 6px;
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 20px;
    border-radius: 4px;
}}

QMenu::item:selected {{
    background-color: {t["accent"]};
    color: #ffffff;
}}

QToolTip {{
    background-color: {t["card"]};
    color: {t["text"]};
    border: 1px solid {t["border"]};
    padding: 5px 8px;
    border-radius: 5px;
    font-size: 8.5pt;
}}

/* ── Scrollbars ── */
QScrollBar:vertical {{
    border: none;
    background: transparent;
    width: 8px;
}}

QScrollBar::handle:vertical {{
    background: {t["border"]};
    border-radius: 4px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: {t["text_muted"]};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar:horizontal {{
    border: none;
    background: transparent;
    height: 8px;
}}

QScrollBar::handle:horizontal {{
    background: {t["border"]};
    border-radius: 4px;
    min-width: 28px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {t["text_muted"]};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* ── Separators ── */
QFrame[frameShape="4"], QFrame[frameShape="5"] {{
    color: {t["border_subtle"]};
}}
"""


def apply_app_theme(
    app: QApplication,
    theme_mode: str,
    windows: list[QWidget] | None = None,
) -> bool:
    """Apply palette, QSS stylesheet, and Windows DWM chrome. Returns is_dark."""
    is_dark = resolve_is_dark(theme_mode)
    app.setPalette(build_palette(is_dark))
    app.setStyleSheet(build_stylesheet(is_dark))
    for win in windows or app.topLevelWidgets():
        apply_window_chrome(win, is_dark)
    return is_dark


DARK_STYLESHEET = build_stylesheet(True)
LIGHT_STYLESHEET = build_stylesheet(False)
STYLESHEET = DARK_STYLESHEET
