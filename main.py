"""
PDF Pass — Commercial Bulk PDF Password Studio entry point.
Supports command-line PDF paths (from Windows Explorer right-click menu)
and --minimized startup flag.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

import core.config as cfg
from core.win_integration import apply_window_chrome, resource_path, set_app_user_model_id
from ui.main_window import MainWindow
from ui.styles import apply_app_theme


def _parse_args(argv: list[str]) -> tuple[bool, list[str]]:
    minimized = False
    files: list[str] = []
    for arg in argv[1:]:
        if arg == "--minimized":
            minimized = True
        else:
            p = Path(arg)
            if p.is_file() and p.suffix.lower() == ".pdf":
                files.append(str(p))
            elif p.is_dir():
                files.extend(str(f) for f in sorted(p.rglob("*.pdf")))
    return minimized, files


def main() -> None:
    set_app_user_model_id()

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(cfg.APP_NAME)
    app.setApplicationVersion(cfg.APP_VERSION)
    app.setOrganizationName(cfg.ORG_NAME)
    app.setStyle("Fusion")

    icon_file = resource_path("assets/icon.png")
    if icon_file.exists():
        app.setWindowIcon(QIcon(str(icon_file)))

    is_dark = apply_app_theme(app, cfg.load_theme())

    minimized, initial_files = _parse_args(sys.argv)
    window = MainWindow(initial_files=initial_files)
    apply_window_chrome(window, is_dark)

    if minimized and cfg.load_minimize_to_tray():
        window.hide()
    else:
        window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
