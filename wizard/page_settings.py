"""
Settings dialog — full control over every configurable aspect of PDF Pass:
output naming, output location, hot directory, password store, and theme.

Implemented as a QDialog (not a wizard page) so it can be opened from
anywhere without touching the wizard's page history.
"""

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QCheckBox, QRadioButton, QButtonGroup, QGroupBox,
    QFileDialog, QFrame, QScrollArea, QWidget, QApplication,
    QDialogButtonBox
)
from PySide6.QtCore import Qt

import core.config as cfg
from ui.styles import DARK_STYLESHEET, LIGHT_STYLESHEET


def _sep() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    return f


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings — PDF Pass")
        self.setModal(True)
        self.setMinimumSize(700, 640)
        self._setup_ui()
        self._load()

    # ── Build UI ──────────────────────────────────────────────────────────

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)
        layout = QVBoxLayout(container)
        layout.setSpacing(14)
        layout.setContentsMargins(10, 10, 10, 10)

        layout.addWidget(self._build_naming_group())
        layout.addWidget(self._build_output_group())
        layout.addWidget(self._build_hotdir_group())
        layout.addWidget(self._build_passwords_group())
        layout.addWidget(self._build_theme_group())
        layout.addStretch()

        # ── Save / Cancel ──────────────────────────────────────────────
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    # ── Output Naming Group ───────────────────────────────────────────────

    def _build_naming_group(self) -> QGroupBox:
        grp = QGroupBox("OUTPUT NAMING")
        layout = QVBoxLayout(grp)
        layout.setSpacing(10)

        # Unlocked copy prefix + suffix
        row0 = QHBoxLayout()
        lbl0 = QLabel("Unlocked copy prefix:")
        lbl0.setFixedWidth(180)
        lbl0.setToolTip("Prepended to the stem of the decrypted output file (e.g. 'clean_').")
        self._output_prefix = QLineEdit()
        self._output_prefix.setPlaceholderText("(none)")
        self._output_prefix.setToolTip(lbl0.toolTip())
        row0.addWidget(lbl0)
        row0.addWidget(self._output_prefix)
        layout.addLayout(row0)

        row1 = QHBoxLayout()
        lbl1 = QLabel("Unlocked copy suffix:")
        lbl1.setFixedWidth(180)
        lbl1.setToolTip(
            "Appended to the stem of the decrypted output file.\n"
            "Leave empty to keep the exact original name."
        )
        self._output_suffix = QLineEdit()
        self._output_suffix.setPlaceholderText("(empty = same name as original)")
        self._output_suffix.setToolTip(lbl1.toolTip())
        row1.addWidget(lbl1)
        row1.addWidget(self._output_suffix)
        layout.addLayout(row1)

        # Rename original
        self._rename_original = QCheckBox(
            "Rename original file after unlocking"
        )
        self._rename_original.setToolTip(
            "When enabled, the source PDF is renamed (e.g. report_back.pdf) "
            "before the unlocked copy is saved."
        )
        self._rename_original.stateChanged.connect(self._on_rename_toggled)
        layout.addWidget(self._rename_original)

        row2 = QHBoxLayout()
        lbl2 = QLabel("Original file prefix:")
        lbl2.setFixedWidth(180)
        lbl2.setObjectName("indentedLabel")
        self._original_prefix = QLineEdit()
        self._original_prefix.setPlaceholderText("(none)")
        row2.addSpacing(24)
        row2.addWidget(lbl2)
        row2.addWidget(self._original_prefix)
        layout.addLayout(row2)

        row3 = QHBoxLayout()
        lbl3 = QLabel("Original file suffix:")
        lbl3.setFixedWidth(180)
        lbl3.setObjectName("indentedLabel")
        self._original_suffix = QLineEdit()
        self._original_suffix.setPlaceholderText("e.g. _back")
        row3.addSpacing(24)
        row3.addWidget(lbl3)
        row3.addWidget(self._original_suffix)
        layout.addLayout(row3)

        preview_row = QHBoxLayout()
        self._naming_preview = QLabel()
        self._naming_preview.setStyleSheet(
            "font-size: 8.5pt; font-style: italic; color: #4f8ef7;"
        )
        preview_row.addSpacing(24)
        preview_row.addWidget(self._naming_preview, 1)
        layout.addLayout(preview_row)

        for w in (self._output_prefix, self._output_suffix,
                  self._original_prefix, self._original_suffix):
            w.textChanged.connect(self._update_naming_preview)
        self._rename_original.stateChanged.connect(self._update_naming_preview)

        return grp

    def _on_rename_toggled(self, state):
        enabled = state == Qt.CheckState.Checked.value
        self._original_prefix.setEnabled(enabled)
        self._original_suffix.setEnabled(enabled)

    def _update_naming_preview(self):
        out_pfx = self._output_prefix.text().strip() or ""
        out_sfx = self._output_suffix.text().strip() or ""
        rename = self._rename_original.isChecked()
        orig_pfx = self._original_prefix.text().strip() or ""
        orig_sfx = self._original_suffix.text().strip() or "_back"
        example = "report"
        unlocked = f"{out_pfx}{example}{out_sfx}.pdf"
        if rename:
            original = f"{orig_pfx}{example}{orig_sfx}.pdf  →  (original renamed)"
            self._naming_preview.setText(
                f"Preview:  {original}  |  unlocked: {unlocked}"
            )
        else:
            self._naming_preview.setText(
                f"Preview:  original unchanged  |  unlocked: {unlocked}"
            )

    # ── Output Location Group ─────────────────────────────────────────────

    def _build_output_group(self) -> QGroupBox:
        grp = QGroupBox("OUTPUT LOCATION")
        layout = QVBoxLayout(grp)
        layout.setSpacing(8)

        self._radio_same_dir = QRadioButton(
            "Same directory as original file  (default)"
        )
        self._radio_rel_dir = QRadioButton("Subdirectory relative to original file:")
        self._radio_abs_dir = QRadioButton("Custom absolute directory:")
        self._out_mode_group = QButtonGroup(self)
        self._out_mode_group.addButton(self._radio_same_dir, 0)
        self._out_mode_group.addButton(self._radio_rel_dir, 1)
        self._out_mode_group.addButton(self._radio_abs_dir, 2)
        self._out_mode_group.buttonClicked.connect(self._on_out_mode_changed)

        layout.addWidget(self._radio_same_dir)
        layout.addWidget(self._radio_rel_dir)

        rel_row = QHBoxLayout()
        rel_row.addSpacing(24)
        self._rel_dir_edit = QLineEdit()
        self._rel_dir_edit.setPlaceholderText("e.g. unlocked  →  saved in <orig dir>/unlocked/")
        self._rel_dir_edit.setToolTip(
            "Created relative to each original file's directory. "
            "May be nested (e.g. out/unlocked)."
        )
        rel_row.addWidget(self._rel_dir_edit, 1)
        layout.addLayout(rel_row)

        layout.addWidget(self._radio_abs_dir)

        abs_row = QHBoxLayout()
        abs_row.addSpacing(24)
        self._abs_dir_edit = QLineEdit()
        self._abs_dir_edit.setPlaceholderText("Click Browse to pick a folder…")
        btn_browse = QPushButton("Browse…")
        btn_browse.setObjectName("accentOutlineBtn")
        btn_browse.setFixedHeight(30)
        btn_browse.setFixedWidth(90)
        btn_browse.clicked.connect(self._browse_abs_dir)
        abs_row.addWidget(self._abs_dir_edit, 1)
        abs_row.addWidget(btn_browse)
        layout.addLayout(abs_row)

        return grp

    def _on_out_mode_changed(self):
        mode = self._selected_output_mode()
        self._rel_dir_edit.setEnabled(mode == "relative")
        self._abs_dir_edit.setEnabled(mode == "absolute")

    def _selected_output_mode(self) -> str:
        if self._radio_rel_dir.isChecked():
            return "relative"
        if self._radio_abs_dir.isChecked():
            return "absolute"
        return "same_dir"

    def _browse_abs_dir(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder",
            self._abs_dir_edit.text() or str(Path.home())
        )
        if folder:
            self._abs_dir_edit.setText(folder)
            self._radio_abs_dir.setChecked(True)
            self._on_out_mode_changed()

    # ── Hot Directory Group ───────────────────────────────────────────────

    def _build_hotdir_group(self) -> QGroupBox:
        grp = QGroupBox("HOT DIRECTORY")
        layout = QVBoxLayout(grp)
        layout.setSpacing(8)

        desc = QLabel(
            "Any PDF file placed in this folder will be automatically processed "
            "using your password store — no manual steps needed."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        layout.addWidget(desc)

        self._hot_enabled = QCheckBox("Enable Hot Directory monitoring")
        self._hot_enabled.stateChanged.connect(self._on_hot_toggled)
        layout.addWidget(self._hot_enabled)

        hot_row = QHBoxLayout()
        hot_row.addSpacing(24)
        self._hot_dir_edit = QLineEdit()
        self._hot_dir_edit.setPlaceholderText("Pick a folder to watch…")
        btn_hot = QPushButton("Browse…")
        btn_hot.setObjectName("accentOutlineBtn")
        btn_hot.setFixedHeight(30)
        btn_hot.setFixedWidth(90)
        btn_hot.clicked.connect(self._browse_hot_dir)
        self._btn_hot_browse = btn_hot
        hot_row.addWidget(self._hot_dir_edit, 1)
        hot_row.addWidget(btn_hot)
        layout.addLayout(hot_row)

        return grp

    def _on_hot_toggled(self, state):
        enabled = state == Qt.CheckState.Checked.value
        self._hot_dir_edit.setEnabled(enabled)
        self._btn_hot_browse.setEnabled(enabled)

    def _browse_hot_dir(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Hot Directory",
            self._hot_dir_edit.text() or str(Path.home())
        )
        if folder:
            self._hot_dir_edit.setText(folder)

    # ── Passwords Group ───────────────────────────────────────────────────

    def _build_passwords_group(self) -> QGroupBox:
        grp = QGroupBox("PASSWORDS")
        layout = QVBoxLayout(grp)
        layout.setSpacing(8)

        desc = QLabel(
            "The password store is a plaintext file holding all your passwords. "
            "It feeds the Wizard, Quick Convert and the Hot Directory. "
            "Use Manage Passwords to add or remove entries."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        layout.addWidget(desc)

        pwd_row = QHBoxLayout()
        lbl = QLabel("Password store file:")
        lbl.setFixedWidth(160)
        self._pwd_file_edit = QLineEdit()
        self._pwd_file_edit.setPlaceholderText("(none — passwords kept per session)")
        btn = QPushButton("Browse…")
        btn.setObjectName("accentOutlineBtn")
        btn.setFixedHeight(30)
        btn.setFixedWidth(90)
        btn.clicked.connect(self._browse_pwd_file)
        pwd_row.addWidget(lbl)
        pwd_row.addWidget(self._pwd_file_edit, 1)
        pwd_row.addWidget(btn)
        layout.addLayout(pwd_row)

        btn_row = QHBoxLayout()
        manage_btn = QPushButton("🔑 Manage Passwords…")
        manage_btn.setFixedHeight(28)
        manage_btn.clicked.connect(self._open_password_manager)
        clear_btn = QPushButton("Clear store file")
        clear_btn.setObjectName("secondaryBtn")
        clear_btn.setFixedHeight(28)
        clear_btn.setFixedWidth(150)
        clear_btn.clicked.connect(lambda: self._pwd_file_edit.clear())
        btn_row.addWidget(manage_btn)
        btn_row.addStretch()
        btn_row.addWidget(clear_btn)
        layout.addLayout(btn_row)

        return grp

    def _browse_pwd_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Password Store File",
            self._pwd_file_edit.text() or str(Path.home()),
            "Text Files (*.txt);;All Files (*)"
        )
        if path:
            self._pwd_file_edit.setText(path)

    def _open_password_manager(self):
        # Persist what's typed, close the dialog, then jump to the
        # password store page in the wizard.
        self._persist_settings()
        self.accept()
        parent = self.parent()
        if parent is not None and hasattr(parent, "jump_to"):
            parent.jump_to(2)  # PAGE_PASSWORDS

    # ── Theme Group ───────────────────────────────────────────────────────

    def _build_theme_group(self) -> QGroupBox:
        grp = QGroupBox("APPEARANCE")
        layout = QVBoxLayout(grp)
        layout.setSpacing(8)

        row = QHBoxLayout()
        self._radio_dark = QRadioButton("Dark  (default)")
        self._radio_light = QRadioButton("Light")
        self._theme_group = QButtonGroup(self)
        self._theme_group.addButton(self._radio_dark, 0)
        self._theme_group.addButton(self._radio_light, 1)

        apply_btn = QPushButton("Apply Theme")
        apply_btn.setObjectName("accentOutlineBtn")
        apply_btn.setFixedHeight(30)
        apply_btn.setFixedWidth(110)
        apply_btn.clicked.connect(self._apply_theme)

        row.addWidget(self._radio_dark)
        row.addWidget(self._radio_light)
        row.addStretch()
        row.addWidget(apply_btn)
        layout.addLayout(row)

        return grp

    def _apply_theme(self):
        theme = "dark" if self._radio_dark.isChecked() else "light"
        cfg.save_theme(theme)
        app = QApplication.instance()
        if app:
            ss = DARK_STYLESHEET if theme == "dark" else LIGHT_STYLESHEET
            app.setStyleSheet(ss)

    # ── Load / persist ────────────────────────────────────────────────────

    def _load(self):
        """Load all current settings into the UI."""
        # Naming
        self._output_prefix.setText(cfg.load_output_prefix())
        self._output_suffix.setText(cfg.load_output_suffix())
        self._rename_original.setChecked(cfg.load_rename_original())
        self._original_prefix.setText(cfg.load_original_prefix())
        self._original_suffix.setText(cfg.load_original_suffix())
        self._on_rename_toggled(
            Qt.CheckState.Checked.value if cfg.load_rename_original()
            else Qt.CheckState.Unchecked.value
        )
        self._update_naming_preview()

        # Output location
        mode = cfg.load_output_mode()
        if mode == "absolute":
            self._radio_abs_dir.setChecked(True)
        elif mode == "relative":
            self._radio_rel_dir.setChecked(True)
        else:
            self._radio_same_dir.setChecked(True)
        self._rel_dir_edit.setText(cfg.load_output_rel_dir())
        self._abs_dir_edit.setText(cfg.load_output_abs_dir())
        self._on_out_mode_changed()

        # Hot directory
        self._hot_enabled.setChecked(cfg.load_hot_dir_enabled())
        self._hot_dir_edit.setText(cfg.load_hot_dir_path())
        self._on_hot_toggled(
            Qt.CheckState.Checked.value if cfg.load_hot_dir_enabled()
            else Qt.CheckState.Unchecked.value
        )

        # Passwords
        self._pwd_file_edit.setText(cfg.load_password_store_path())

        # Theme
        theme = cfg.load_theme()
        if theme == "light":
            self._radio_light.setChecked(True)
        else:
            self._radio_dark.setChecked(True)

    def _on_save(self):
        self._persist_settings()
        self.accept()

    def _persist_settings(self):
        # Naming
        cfg.save_output_prefix(self._output_prefix.text().strip())
        cfg.save_output_suffix(self._output_suffix.text().strip())
        cfg.save_rename_original(self._rename_original.isChecked())
        cfg.save_original_prefix(self._original_prefix.text().strip())
        cfg.save_original_suffix(self._original_suffix.text().strip())

        # Output
        mode = self._selected_output_mode()
        if mode == "relative" and not self._rel_dir_edit.text().strip():
            mode = "same_dir"  # empty relative dir → same dir
        cfg.save_output_mode(mode)
        cfg.save_output_rel_dir(self._rel_dir_edit.text().strip())
        cfg.save_output_abs_dir(self._abs_dir_edit.text().strip())

        # Hot dir
        hot_enabled = self._hot_enabled.isChecked()
        hot_path = self._hot_dir_edit.text().strip()
        cfg.save_hot_dir_enabled(hot_enabled)
        cfg.save_hot_dir_path(hot_path)

        # Passwords
        cfg.save_password_store_path(self._pwd_file_edit.text().strip())

        # Push to wizard shared state
        parent = self.parent()
        if parent is not None:
            parent.hot_dir_enabled = hot_enabled
            parent.hot_dir_path = hot_path
            if hasattr(parent, "apply_hot_watcher"):
                parent.apply_hot_watcher()
