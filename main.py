import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPalette, QColor

from wizard.main_wizard import PDFPassWizard
from ui.styles import STYLESHEET


def _light_palette() -> QPalette:
    R = QPalette.ColorRole
    G = QPalette.ColorGroup
    p = QPalette()
    p.setColor(R.Window,          QColor("#f0f0f0"))
    p.setColor(R.WindowText,      QColor("#1a1a1a"))
    p.setColor(R.Base,            QColor("#ffffff"))
    p.setColor(R.AlternateBase,   QColor("#f5f8fc"))
    p.setColor(R.Text,            QColor("#1a1a1a"))
    p.setColor(R.BrightText,      QColor("#ffffff"))
    p.setColor(R.Button,          QColor("#e8e8e8"))
    p.setColor(R.ButtonText,      QColor("#1a1a1a"))
    p.setColor(R.Highlight,       QColor("#cce4f7"))
    p.setColor(R.HighlightedText, QColor("#000000"))
    p.setColor(R.Link,            QColor("#0078d7"))
    p.setColor(R.ToolTipBase,     QColor("#ffffdc"))
    p.setColor(R.ToolTipText,     QColor("#1a1a1a"))
    p.setColor(R.Light,           QColor("#ffffff"))
    p.setColor(R.Midlight,        QColor("#e8e8e8"))
    p.setColor(R.Dark,            QColor("#a0a0a0"))
    p.setColor(R.Mid,             QColor("#c0c0c0"))
    p.setColor(R.Shadow,          QColor("#606060"))
    p.setColor(R.PlaceholderText, QColor("#999999"))
    # Disabled group
    p.setColor(G.Disabled, R.Text,       QColor("#888888"))
    p.setColor(G.Disabled, R.WindowText, QColor("#888888"))
    p.setColor(G.Disabled, R.ButtonText, QColor("#888888"))
    p.setColor(G.Disabled, R.Base,       QColor("#f0f0f0"))
    return p


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PDF Pass")
    app.setOrganizationName("PDFPass")
    app.setStyle("Fusion")
    app.setPalette(_light_palette())
    app.setStyleSheet(STYLESHEET)

    wizard = PDFPassWizard()
    wizard.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
