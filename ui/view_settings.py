"""
Settings view — Output Location (C1), Rename & Original Handling (C2),
Processing/Safety options, Windows Integration, Theme, and JSON Import/Export.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import core.config as cfg
from core.win_integration import (
    IS_WINDOWS,
    is_context_menu_installed,
    is_startup_enabled,
    set_context_menu_installed,
    set_startup_enabled,
)
from ui.widgets import OutputConfigWidget, ToastBanner, make_card


class SettingsView(QWidget):
    settings_saved = Signal()
    theme_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self.load_from_config()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel("Settings")
        t.setObjectName("pageTitle")
        sub = QLabel("Configure output folders, file renaming templates, safety checks, and Windows integration.")
        sub.setObjectName("pageSubtitle")
        col.addWidget(t)
        col.addWidget(sub)
        hdr.addLayout(col, 1)

        self._btn_save = QPushButton("Save Settings")
        self._btn_save.setMinimumHeight(34)
        self._btn_save.clicked.connect(self._save_all)
        hdr.addWidget(self._btn_save)
        root.addLayout(hdr)

        self._toast = ToastBanner()
        root.addWidget(self._toast)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 8, 12)
        lay.setSpacing(14)

        # C1 & C2 Output + Rename widget
        self._output_cfg = OutputConfigWidget()
        lay.addWidget(self._output_cfg)

        # Processing & Safety
        proc_card = make_card()
        pform = QFormLayout(proc_card)
        pform.setContentsMargins(16, 14, 16, 14)
        pform.setSpacing(10)

        pt = QLabel("3. Processing, Safety & Privacy")
        pt.setObjectName("sectionTitle")
        pform.addRow(pt)

        self._conflict_combo = QComboBox()
        self._conflict_combo.addItem("Auto-number duplicates  (report (1).pdf)", "auto_number")
        self._conflict_combo.addItem("Skip if output already exists", "skip")
        self._conflict_combo.addItem("Overwrite existing file", "overwrite")
        pform.addRow("If output file exists:", self._conflict_combo)

        self._threads_spin = QSpinBox()
        self._threads_spin.setRange(1, 16)
        pform.addRow("Parallel worker threads:", self._threads_spin)

        self._clip_spin = QSpinBox()
        self._clip_spin.setRange(0, 300)
        self._clip_spin.setSuffix(" sec  (0 = disabled)")
        pform.addRow("Auto-clear copied password:", self._clip_spin)

        self._chk_verify = QCheckBox("Verify decrypted PDF opens cleanly & matches page count before finalizing")
        self._chk_timestamps = QCheckBox("Preserve original file modification timestamps")
        self._chk_owner = QCheckBox("Automatically strip owner-only print/copy restrictions")
        self._chk_smart_cache = QCheckBox("Smart password hit-cache (try recently cracked passwords first)")
        self._chk_mask = QCheckBox("Mask cracked passwords by default in the table")
        for cb in (
            self._chk_verify,
            self._chk_timestamps,
            self._chk_owner,
            self._chk_smart_cache,
            self._chk_mask,
        ):
            pform.addRow("", cb)
        lay.addWidget(proc_card)

        # Appearance & Windows Integration
        win_card = make_card()
        wlay = QVBoxLayout(win_card)
        wlay.setContentsMargins(16, 14, 16, 14)
        wlay.setSpacing(10)

        wt = QLabel("4. Appearance & Windows Integration")
        wt.setObjectName("sectionTitle")
        wlay.addWidget(wt)

        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("Theme:"))
        self._theme_combo = QComboBox()
        self._theme_combo.addItem("Follow Windows System Theme (Default)", "system")
        self._theme_combo.addItem("Dark (Windows 11 Mica-inspired)", "dark")
        self._theme_combo.addItem("Light (Clean Daylight)", "light")
        self._theme_combo.currentIndexChanged.connect(self._on_theme_preview)
        theme_row.addWidget(self._theme_combo)
        theme_row.addStretch()
        wlay.addLayout(theme_row)

        self._chk_tray = QCheckBox("Minimize to system tray instead of exiting when closing window")
        wlay.addWidget(self._chk_tray)

        # Windows-native integration buttons
        ctx_row = QHBoxLayout()
        self._chk_context_menu = QCheckBox("Add 'Unlock with PDF Pass' to Windows Explorer right-click menu (.pdf)")
        self._chk_context_menu.setEnabled(IS_WINDOWS)
        self._chk_context_menu.clicked.connect(self._toggle_context_menu)
        ctx_row.addWidget(self._chk_context_menu)
        wlay.addLayout(ctx_row)

        start_row = QHBoxLayout()
        self._chk_startup = QCheckBox("Start PDF Pass minimized in tray when signing into Windows")
        self._chk_startup.setEnabled(IS_WINDOWS)
        self._chk_startup.clicked.connect(self._toggle_startup)
        start_row.addWidget(self._chk_startup)
        wlay.addLayout(start_row)

        if not IS_WINDOWS:
            note = QLabel("Windows Explorer context menu & Start-with-Windows toggles activate automatically on Windows.")
            note.setObjectName("mutedLabel")
            wlay.addWidget(note)

        lay.addWidget(win_card)

        # Portability card
        port_card = make_card()
        port_lay = QHBoxLayout(port_card)
        port_lay.setContentsMargins(16, 12, 16, 12)
        port_lay.setSpacing(8)
        btn_exp = QPushButton("Export Settings JSON…")
        btn_exp.setObjectName("secondaryBtn")
        btn_exp.clicked.connect(self._export_json)
        btn_imp = QPushButton("Import Settings JSON…")
        btn_imp.setObjectName("secondaryBtn")
        btn_imp.clicked.connect(self._import_json)
        btn_rst = QPushButton("Reset to Defaults")
        btn_rst.setObjectName("dangerBtn")
        btn_rst.clicked.connect(self._reset_defaults)
        port_lay.addWidget(btn_exp)
        port_lay.addWidget(btn_imp)
        port_lay.addStretch()
        port_lay.addWidget(btn_rst)
        lay.addWidget(port_card)

        lay.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

    def load_from_config(self) -> None:
        self._output_cfg.load_from_config()

        idx = self._conflict_combo.findData(cfg.load_conflict_policy())
        self._conflict_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._threads_spin.setValue(cfg.load_worker_threads())
        self._clip_spin.setValue(cfg.load_clipboard_clear_secs())
        self._chk_verify.setChecked(cfg.load_verify_output())
        self._chk_timestamps.setChecked(cfg.load_preserve_timestamps())
        self._chk_owner.setChecked(cfg.load_strip_owner_restrictions())
        self._chk_smart_cache.setChecked(cfg.load_smart_password_cache())
        self._chk_mask.setChecked(cfg.load_mask_passwords())

        self._theme_combo.blockSignals(True)
        t_idx = self._theme_combo.findData(cfg.load_theme())
        self._theme_combo.setCurrentIndex(t_idx if t_idx >= 0 else 0)
        self._theme_combo.blockSignals(False)

        self._chk_tray.setChecked(cfg.load_minimize_to_tray())
        self._chk_context_menu.setChecked(is_context_menu_installed())
        self._chk_startup.setChecked(is_startup_enabled())

    def _save_all(self) -> None:
        self._output_cfg.save_to_config()
        cfg.save_conflict_policy(self._conflict_combo.currentData())
        cfg.save_worker_threads(self._threads_spin.value())
        cfg.save_clipboard_clear_secs(self._clip_spin.value())
        cfg.save_verify_output(self._chk_verify.isChecked())
        cfg.save_preserve_timestamps(self._chk_timestamps.isChecked())
        cfg.save_strip_owner_restrictions(self._chk_owner.isChecked())
        cfg.save_smart_password_cache(self._chk_smart_cache.isChecked())
        cfg.save_mask_passwords(self._chk_mask.isChecked())
        cfg.save_minimize_to_tray(self._chk_tray.isChecked())
        theme = self._theme_combo.currentData()
        cfg.save_theme(theme)

        self.theme_changed.emit(theme)
        self.settings_saved.emit()
        self._toast.show_message("All settings saved.", "success")

    def _on_theme_preview(self) -> None:
        theme = self._theme_combo.currentData()
        cfg.save_theme(theme)
        self.theme_changed.emit(theme)

    def _toggle_context_menu(self, checked: bool) -> None:
        ok, msg = set_context_menu_installed(checked)
        self._chk_context_menu.setChecked(is_context_menu_installed())
        self._toast.show_message(msg, "success" if ok else "error")

    def _toggle_startup(self, checked: bool) -> None:
        ok, msg = set_startup_enabled(checked)
        self._chk_startup.setChecked(is_startup_enabled())
        self._toast.show_message(msg, "success" if ok else "error")

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Settings", str(Path.home() / "pdfpass_settings.json"), "JSON Files (*.json)"
        )
        if not path:
            return
        try:
            cfg.export_settings_json(path)
            self._toast.show_message(f"Settings exported to {Path(path).name}.", "success")
        except Exception as exc:
            QMessageBox.warning(self, "Export Error", str(exc))

    def _import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Settings", str(Path.home()), "JSON Files (*.json)"
        )
        if not path:
            return
        try:
            n = cfg.import_settings_json(path)
            self.load_from_config()
            self.theme_changed.emit(cfg.load_theme())
            self.settings_saved.emit()
            self._toast.show_message(f"Imported {n} settings.", "success")
        except Exception as exc:
            QMessageBox.warning(self, "Import Error", str(exc))

    def _reset_defaults(self) -> None:
        ans = QMessageBox.question(
            self,
            "Reset Settings",
            "Reset output, naming, and app preferences to defaults?\n(Your password vault will be kept.)",
        )
        if ans == QMessageBox.StandardButton.Yes:
            cfg.reset_to_defaults(keep_passwords=True)
            self.load_from_config()
            self.theme_changed.emit(cfg.load_theme())
            self.settings_saved.emit()
            self._toast.show_message("Settings restored to defaults.", "info")
