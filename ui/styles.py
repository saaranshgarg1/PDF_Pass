STYLESHEET = """
/* ── Global ── */
QWidget {
    font-family: "Segoe UI", "Ubuntu", Arial, sans-serif;
    font-size: 9pt;
    color: #1a1a1a;
    background-color: transparent;
}

QWizard, QDialog {
    background-color: #f0f0f0;
}

QWizardPage {
    background-color: #f0f0f0;
    color: #1a1a1a;
}

QLabel {
    color: #1a1a1a;
    background-color: transparent;
}

/* ── Buttons ── */
QPushButton {
    background-color: #0078d7;
    color: #ffffff;
    border: none;
    padding: 5px 14px;
    border-radius: 3px;
    min-height: 28px;
    min-width: 60px;
}
QPushButton:hover   { background-color: #106ebe; }
QPushButton:pressed { background-color: #005a9e; }
QPushButton:disabled {
    background-color: #d0d0d0;
    color: #888888;
}

QPushButton[objectName="secondaryBtn"] {
    background-color: #e8e8e8;
    color: #1a1a1a;
    border: 1px solid #b8b8b8;
}
QPushButton[objectName="secondaryBtn"]:hover   { background-color: #d5d5d5; }
QPushButton[objectName="secondaryBtn"]:pressed { background-color: #c0c0c0; }
QPushButton[objectName="secondaryBtn"]:disabled { color: #999999; }

QPushButton[objectName="removeBtn"] {
    background-color: #c42b1c;
    color: #ffffff;
    padding: 3px 10px;
    min-height: 24px;
    min-width: 40px;
}
QPushButton[objectName="removeBtn"]:hover   { background-color: #a81c0e; }
QPushButton[objectName="removeBtn"]:pressed { background-color: #8e1609; }
QPushButton[objectName="removeBtn"]:disabled {
    background-color: #d0d0d0;
    color: #888888;
}

QPushButton[objectName="successBtn"] {
    background-color: #1a7f37;
    color: #ffffff;
    padding: 3px 10px;
    min-height: 24px;
    min-width: 40px;
}

QPushButton[objectName="changeBtn"] {
    background-color: #e8e8e8;
    color: #0078d7;
    border: 1px solid #b8b8b8;
    padding: 3px 10px;
    min-height: 24px;
    min-width: 40px;
    font-weight: bold;
}
QPushButton[objectName="changeBtn"]:hover { background-color: #d5d5d5; }

/* ── Text inputs ── */
QPlainTextEdit, QTextEdit, QLineEdit {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid #bbbbbb;
    border-radius: 3px;
    padding: 4px;
    font-family: Consolas, "Courier New", monospace;
    selection-background-color: #cce4f7;
    selection-color: #000000;
}
QPlainTextEdit:focus, QTextEdit:focus, QLineEdit:focus {
    border-color: #0078d7;
}

/* ── List / Table ── */
QListWidget {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid #bbbbbb;
    border-radius: 3px;
    alternate-background-color: #f5f8fc;
    outline: none;
}
QListWidget::item            { padding: 3px 8px; color: #1a1a1a; }
QListWidget::item:selected   { background-color: #cce4f7; color: #000000; }
QListWidget::item:hover:!selected { background-color: #eef4fc; }

QTableWidget {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid #bbbbbb;
    gridline-color: #e0e0e0;
    alternate-background-color: #f5f8fc;
    outline: none;
}
QTableWidget::item          { padding: 4px 8px; color: #1a1a1a; }
QTableWidget::item:selected { background-color: #cce4f7; color: #000000; }

QHeaderView::section {
    background-color: #eeeeee;
    color: #1a1a1a;
    border: none;
    border-right: 1px solid #d0d0d0;
    border-bottom: 1px solid #d0d0d0;
    padding: 5px 8px;
    font-weight: bold;
}

/* ── Progress ── */
QProgressBar {
    border: 1px solid #bbbbbb;
    border-radius: 3px;
    background-color: #e8e8e8;
    text-align: center;
    height: 22px;
    color: #1a1a1a;
}
QProgressBar::chunk {
    background-color: #0078d7;
    border-radius: 2px;
}

/* ── Scrollbars ── */
QScrollBar:vertical {
    border: none;
    background: #f0f0f0;
    width: 10px;
}
QScrollBar::handle:vertical {
    background: #c0c0c0;
    border-radius: 5px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover { background: #a0a0a0; }
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical { height: 0; }

/* ── Misc ── */
QFrame[frameShape="4"],   /* HLine */
QFrame[frameShape="5"] {  /* VLine */
    color: #d0d0d0;
}

QToolTip {
    background-color: #ffffdc;
    color: #1a1a1a;
    border: 1px solid #c0c0c0;
    padding: 3px 6px;
}
"""
