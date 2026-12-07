"""
PDF Pass — Main Commercial Windows 11 Desktop Shell.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QAction, QCloseEvent, QDragEnterEvent, QDropEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import core.config as cfg
from core.history import HistoryStore
from core.hot_watcher import HotWatcher
from core.pdf_engine import save_unlocked_detail
from core.win_integration import apply_window_chrome, resource_path
from core.worker import BruteforceWorker
from ui.styles import apply_app_theme
from ui.view_history import HistoryView
from ui.view_hotfolder import HotFolderView
from ui.view_passwords import PasswordVaultView
from ui.view_settings import SettingsView
from ui.view_tools import PDFToolsView
from ui.view_unlock import UnlockStudioView


class MainWindow(QMainWindow):
    def __init__(self, initial_files: list[str] | None = None):
        super().__init__()
        self.setWindowTitle(f"PDF Pass {cfg.APP_VERSION} — Bulk PDF Password Studio")
        self.setMinimumSize(1020, 680)
        self.resize(1180, 760)
        self.setAcceptDrops(True)

        icon_file = resource_path("assets/icon.png")
        if icon_file.exists():
            self._app_icon = QIcon(str(icon_file))
            self.setWindowIcon(self._app_icon)
        else:
            self._app_icon = QIcon()

        self._history = HistoryStore()
        self._hot_watcher = HotWatcher(self)
        self._hot_watcher.new_pdf_detected.connect(self._on_hot_pdf)
        self._hot_workers: list[BruteforceWorker] = []
        self._force_quit = False

        self._setup_ui()
        self._setup_tray()
        self._restore_geometry()
        self._apply_hot_watcher()

        if initial_files:
            self.add_files_and_focus(initial_files)

    # ── Layout & Navigation ─────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # Left Navigation Rail
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(215)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(12, 16, 12, 14)
        sb.setSpacing(6)

        # Brand header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        if not self._app_icon.isNull():
            icon_lbl = QLabel()
            icon_lbl.setPixmap(self._app_icon.pixmap(32, 32))
            brand_row.addWidget(icon_lbl)
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        b_name = QLabel("PDF Pass")
        b_name.setStyleSheet("font-size: 13pt; font-weight: 700;")
        b_ver = QLabel(f"v{cfg.APP_VERSION} Studio")
        b_ver.setObjectName("mutedLabel")
        brand_col.addWidget(b_name)
        brand_col.addWidget(b_ver)
        brand_row.addLayout(brand_col, 1)
        sb.addLayout(brand_row)
        sb.addSpacing(12)

        # Views
        self._stack = QStackedWidget()
        self._view_unlock = UnlockStudioView(self._history)
        self._view_passwords = PasswordVaultView()
        self._view_hot = HotFolderView()
        self._view_tools = PDFToolsView(self._history)
        self._view_history = HistoryView(self._history)
        self._view_settings = SettingsView()

        views = [
            ("Unlock Studio", self._view_unlock),
            ("Password Vault", self._view_passwords),
            ("Hot Folder", self._view_hot),
            ("PDF Tools", self._view_tools),
            ("History & Logs", self._view_history),
            ("Settings", self._view_settings),
        ]

        self._nav_buttons: list[QPushButton] = []
        for idx, (label, widget) in enumerate(views):
            self._stack.addWidget(widget)
            btn = QPushButton(label)
            btn.setObjectName("navBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self.switch_tab(i))
            self._nav_buttons.append(btn)
            sb.addWidget(btn)

        sb.addStretch()

        # Hot folder mini-status in sidebar footer
        self._sb_hot_badge = QLabel("Hot Folder: Off")
        self._sb_hot_badge.setObjectName("mutedLabel")
        self._sb_hot_badge.setWordWrap(True)
        sb.addWidget(self._sb_hot_badge)

        shell.addWidget(sidebar)
        shell.addWidget(self._stack, 1)

        # Cross-view signal wiring
        self._view_unlock.open_passwords_requested.connect(lambda: self.switch_tab(1))
        self._view_unlock.history_updated.connect(self._view_history.refresh)
        self._view_unlock.history_updated.connect(self._view_passwords.refresh_hits)
        self._view_passwords.passwords_changed.connect(self._view_unlock.refresh_config_summary)
        self._view_tools.history_updated.connect(self._view_history.refresh)
        self._view_hot.config_changed.connect(self._apply_hot_watcher)
        self._view_hot.rescan_requested.connect(self._rescan_hot_folder)
        self._view_settings.settings_saved.connect(self._on_settings_saved)
        self._view_settings.theme_changed.connect(self._on_theme_changed)

        self.switch_tab(0)

    def switch_tab(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 0:
            self._view_unlock.refresh_config_summary()
        elif index == 4:
            self._view_history.refresh()
        elif index == 5:
            self._view_settings.load_from_config()

    def add_files_and_focus(self, paths: list[str]) -> None:
        self.switch_tab(0)
        self._view_unlock.add_pdfs(paths)

    # ── Global Drag & Drop ──────────────────────────────────────────────────

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        paths: list[str] = []
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if not local:
                continue
            p = Path(local)
            if p.is_dir():
                paths.extend(str(f) for f in sorted(p.rglob("*.pdf")))
            elif p.is_file() and p.suffix.lower() == ".pdf":
                paths.append(str(p))
        if paths:
            self.add_files_and_focus(paths)
            event.acceptProposedAction()

    # ── Theme & Settings ────────────────────────────────────────────────────

    def _on_theme_changed(self, theme_mode: str) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            is_dark = apply_app_theme(app, theme_mode, [self])
            apply_window_chrome(self, is_dark)

    def _on_settings_saved(self) -> None:
        self._view_unlock.refresh_config_summary()
        self._view_hot.load_from_config()

    # ── System Tray ─────────────────────────────────────────────────────────

    def _setup_tray(self) -> None:
        self._tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self._app_icon, self)
        tray.setToolTip("PDF Pass")
        menu = QMenu()
        act_show = QAction("Open PDF Pass", self)
        act_show.triggered.connect(self._restore_from_tray)
        act_quit = QAction("Exit", self)
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_show)
        menu.addSeparator()
        menu.addAction(act_quit)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _notify_tray(self, title: str, msg: str) -> None:
        if self._tray and cfg.load_hot_dir_notify():
            self._tray.showMessage(title, msg, QSystemTrayIcon.MessageIcon.Information, 4000)

    def _quit_app(self) -> None:
        self._force_quit = True
        self.close()

    # ── Hot Folder Background Engine ────────────────────────────────────────

    def _apply_hot_watcher(self) -> None:
        enabled = cfg.load_hot_dir_enabled()
        path = cfg.load_hot_dir_path()
        recursive = cfg.load_hot_dir_recursive()
        if enabled and path and Path(path).is_dir():
            known_backups = [
                e.backup_path for e in self._history.all_entries() if e.backup_path
            ]
            self._hot_watcher.start(path, recursive=recursive, ignore_paths=known_backups)
            self._sb_hot_badge.setText(f"Hot Folder: Active\n{Path(path).name}")
        else:
            self._hot_watcher.stop()
            self._sb_hot_badge.setText("Hot Folder: Off")

    def _rescan_hot_folder(self) -> None:
        if not self._hot_watcher.is_active:
            self._apply_hot_watcher()
        n = self._hot_watcher.rescan_existing()
        self._view_hot.add_event(
            cfg.load_hot_dir_path() or ".",
            "Rescan",
            f"Queued {n} existing PDF(s) for checking.",
        )

    def _on_hot_pdf(self, path: str) -> None:
        passwords = cfg.load_effective_passwords()
        worker = BruteforceWorker(
            [path],
            passwords,
            self,
            max_workers=1,
            priority_passwords=cfg.load_recent_hit_passwords(),
            smart_cache=cfg.load_smart_password_cache(),
            strip_owner_restrictions=cfg.load_strip_owner_restrictions(),
        )
        self._hot_workers.append(worker)

        def on_detail(d: dict) -> None:
            p = d["path"]
            st = d["status"]
            pwd = d["password"]
            enc = d["encryption"]
            err = d["error"]

            if st in (BruteforceWorker.STATUS_CRACKED, BruteforceWorker.STATUS_OWNER_RESTRICTED):
                if pwd:
                    cfg.record_hit_password(pwd)
                settings = cfg.load_output_settings()
                # Avoid modal dialogs in background hot folder mode
                if settings["mode"] == "ask":
                    settings = dict(settings, mode="same_dir")
                try:
                    res = save_unlocked_detail(p, pwd, settings)
                    self._hot_watcher.mark_seen(res.output_path)
                    if res.backup_path:
                        self._hot_watcher.mark_seen(res.backup_path)
                    h_status = "restricted_stripped" if not pwd else "unlocked"
                    self._history.add(
                        source_path=p,
                        output_path=res.output_path,
                        backup_path=res.backup_path or "",
                        status=h_status,
                        password=pwd,
                        encryption=enc,
                        mode="hot_folder",
                    )
                    self._view_hot.add_event(
                        p,
                        "Unlocked" if pwd else "Stripped",
                        f"Saved -> {Path(res.output_path).name}",
                        res.output_path,
                    )
                    self._view_history.refresh()
                    self._notify_tray("PDF Unlocked", f"{Path(p).name} -> {Path(res.output_path).name}")
                except Exception as exc:
                    self._view_hot.add_event(p, "Save Error", str(exc))
            elif st == BruteforceWorker.STATUS_NOT_ENCRYPTED:
                self._view_hot.add_event(p, "Open", "Not encrypted — skipped")
            elif st == BruteforceWorker.STATUS_ERROR:
                self._view_hot.add_event(p, "Error", err)
            else:
                self._history.add(source_path=p, status="failed", encryption=enc, mode="hot_folder")
                self._view_hot.add_event(p, "Failed", "No matching password in vault")
                self._view_history.refresh()

        def on_done() -> None:
            if worker in self._hot_workers:
                self._hot_workers.remove(worker)
            worker.deleteLater()

        worker.pdf_result_detail.connect(on_detail)
        worker.finished.connect(on_done)
        worker.start()

    # ── Geometry & Lifecycle ────────────────────────────────────────────────

    def _restore_geometry(self) -> None:
        raw = cfg.load_window_geometry()
        if raw:
            self.restoreGeometry(QByteArray(raw))

    def closeEvent(self, event: QCloseEvent) -> None:
        cfg.save_window_geometry(bytes(self.saveGeometry()))

        if (
            not self._force_quit
            and cfg.load_minimize_to_tray()
            and self._tray is not None
            and self._tray.isVisible()
        ):
            self.hide()
            self._notify_tray("PDF Pass", "Still running in the system tray.")
            event.ignore()
            return

        self._hot_watcher.stop()
        self._view_unlock.shutdown()
        for w in list(self._hot_workers):
            if w.isRunning():
                w.stop()
                w.wait(2000)
        if self._tray:
            self._tray.hide()
        super().closeEvent(event)
