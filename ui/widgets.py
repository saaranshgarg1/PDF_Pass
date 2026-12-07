"""
Reusable UI components for PDF Pass:
  - StatCard: KPI summary tile
  - TokenChipBar: clickable template placeholder inserters
  - ToastBanner: non-blocking feedback banner
  - OutputConfigWidget & OutputConfigDialog: full Output Location (C1) +
    Rename / Original Handling (C2) configurator with live preview
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import core.config as cfg
from core.naming import (
    DEFAULT_BACKUP_TEMPLATE,
    DEFAULT_DIR_TEMPLATE,
    DEFAULT_OUTPUT_TEMPLATE,
    DIR_TOKENS,
    FILENAME_TOKENS,
    NAMING_PRESETS,
    preview_plan,
)


def make_card(parent: QWidget | None = None) -> QFrame:
    frame = QFrame(parent)
    frame.setObjectName("card")
    return frame


class StatCard(QFrame):
    """Compact commercial KPI tile."""

    def __init__(self, label: str, value: str = "0", accent: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)

        self._label = QLabel(label)
        self._label.setObjectName("mutedLabel")
        self._value = QLabel(value)
        style = "font-size: 16pt; font-weight: 700;"
        if accent:
            style += f" color: {accent};"
        self._value.setStyleSheet(style)

        lay.addWidget(self._label)
        lay.addWidget(self._value)

    def set_value(self, value: str) -> None:
        self._value.setText(value)


class TokenChipBar(QWidget):
    """Row of clickable template tokens that insert at cursor into a QLineEdit."""

    def __init__(
        self,
        tokens: tuple[tuple[str, str], ...],
        target: QLineEdit,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._target = target
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)

        hint = QLabel("Tokens:")
        hint.setObjectName("mutedLabel")
        lay.addWidget(hint)

        for tok, desc in tokens:
            btn = QPushButton(tok)
            btn.setObjectName("chipBtn")
            btn.setToolTip(f"Insert {tok} — {desc}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, s=tok: self._insert(s))
            lay.addWidget(btn)
        lay.addStretch()

    def _insert(self, token: str) -> None:
        if not self._target.isEnabled():
            return
        self._target.insert(token)
        self._target.setFocus()


class ToastBanner(QFrame):
    """Dismissible status banner for non-blocking notifications."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("toastBanner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 10, 8)
        lay.setSpacing(10)

        self._msg = QLabel("")
        self._msg.setWordWrap(True)
        lay.addWidget(self._msg, 1)

        close_btn = QPushButton("✕")
        close_btn.setObjectName("tableBtn")
        close_btn.setFixedSize(24, 24)
        close_btn.clicked.connect(self.hide)
        lay.addWidget(close_btn)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str, level: str = "info", duration_ms: int = 5000) -> None:
        self._msg.setText(text)
        self.setProperty("level", level)
        self.style().unpolish(self)
        self.style().polish(self)
        self.show()
        self._timer.stop()
        if duration_ms > 0:
            self._timer.start(duration_ms)


class OutputConfigWidget(QWidget):
    """
    Complete Output Location (C1) + Post-Conversion Naming & Original Handling (C2)
    editor with presets, token chips, and live before->after preview.
    """

    changed = Signal()

    def __init__(self, sample_source: str | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self._sample_source = sample_source or str(Path.home() / "Documents" / "statement.pdf")
        self._loading = False
        self._setup_ui()
        self.load_from_config()

    def set_sample_source(self, path: str) -> None:
        if path:
            self._sample_source = path
            self._update_preview()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # ── Section 1: Save Location (C1) ───────────────────────────────────
        loc_card = make_card()
        loc_lay = QVBoxLayout(loc_card)
        loc_lay.setContentsMargins(16, 14, 16, 14)
        loc_lay.setSpacing(9)

        t1 = QLabel("1. Where to Save Unlocked PDFs")
        t1.setObjectName("sectionTitle")
        loc_lay.addWidget(t1)

        self._loc_group = QButtonGroup(self)
        self._r_same = QRadioButton("Same folder as the source PDF")
        self._r_rel = QRadioButton("Subfolder inside the source PDF's folder:")
        self._r_abs = QRadioButton("Fixed folder (always save to one path):")
        self._r_tpl = QRadioButton("Configurable path template:")
        self._r_ask = QRadioButton("Ask me to pick a folder before each unlock")

        for idx, rb in enumerate(
            (self._r_same, self._r_rel, self._r_abs, self._r_tpl, self._r_ask)
        ):
            self._loc_group.addButton(rb, idx)

        loc_lay.addWidget(self._r_same)

        # Relative row
        loc_lay.addWidget(self._r_rel)
        rel_row = QHBoxLayout()
        rel_row.addSpacing(24)
        self._rel_edit = QLineEdit()
        self._rel_edit.setProperty("mono", True)
        self._rel_edit.setPlaceholderText("unlocked")
        rel_row.addWidget(self._rel_edit, 1)
        loc_lay.addLayout(rel_row)

        # Absolute row
        loc_lay.addWidget(self._r_abs)
        abs_row = QHBoxLayout()
        abs_row.addSpacing(24)
        self._abs_edit = QLineEdit()
        self._abs_edit.setProperty("mono", True)
        self._abs_edit.setPlaceholderText("Pick a fixed output folder…")
        self._btn_abs_browse = QPushButton("Browse…")
        self._btn_abs_browse.setObjectName("accentOutlineBtn")
        self._btn_abs_browse.clicked.connect(self._browse_abs_dir)
        abs_row.addWidget(self._abs_edit, 1)
        abs_row.addWidget(self._btn_abs_browse)
        loc_lay.addLayout(abs_row)

        # Template row
        loc_lay.addWidget(self._r_tpl)
        tpl_col = QVBoxLayout()
        tpl_col.setSpacing(5)
        tpl_row = QHBoxLayout()
        tpl_row.addSpacing(24)
        self._dir_tpl_edit = QLineEdit()
        self._dir_tpl_edit.setProperty("mono", True)
        self._dir_tpl_edit.setPlaceholderText(DEFAULT_DIR_TEMPLATE)
        tpl_row.addWidget(self._dir_tpl_edit, 1)
        tpl_col.addLayout(tpl_row)

        tpl_chips_row = QHBoxLayout()
        tpl_chips_row.addSpacing(24)
        self._dir_chips = TokenChipBar(DIR_TOKENS, self._dir_tpl_edit)
        tpl_chips_row.addWidget(self._dir_chips, 1)
        tpl_col.addLayout(tpl_chips_row)
        loc_lay.addLayout(tpl_col)

        loc_lay.addWidget(self._r_ask)
        root.addWidget(loc_card)

        # ── Section 2: Post-Conversion Naming & Original Handling (C2) ──────
        nam_card = make_card()
        nam_lay = QVBoxLayout(nam_card)
        nam_lay.setContentsMargins(16, 14, 16, 14)
        nam_lay.setSpacing(10)

        head_row = QHBoxLayout()
        t2 = QLabel("2. File Naming & Original PDF Handling")
        t2.setObjectName("sectionTitle")
        head_row.addWidget(t2)
        head_row.addStretch()

        preset_lbl = QLabel("Preset:")
        preset_lbl.setObjectName("mutedLabel")
        self._preset_combo = QComboBox()
        self._preset_combo.addItem("Choose a preset…")
        for label, *_ in NAMING_PRESETS:
            self._preset_combo.addItem(label)
        self._preset_combo.currentIndexChanged.connect(self._apply_preset)
        head_row.addWidget(preset_lbl)
        head_row.addWidget(self._preset_combo)
        nam_lay.addLayout(head_row)

        # Unlocked output filename template
        out_lbl = QLabel("Resultant unlocked filename (use {name} for filename without .pdf):")
        out_lbl.setObjectName("mutedLabel")
        nam_lay.addWidget(out_lbl)

        self._out_tpl_edit = QLineEdit()
        self._out_tpl_edit.setProperty("mono", True)
        self._out_tpl_edit.setPlaceholderText(DEFAULT_OUTPUT_TEMPLATE)
        nam_lay.addWidget(self._out_tpl_edit)
        self._out_chips = TokenChipBar(FILENAME_TOKENS, self._out_tpl_edit)
        nam_lay.addWidget(self._out_chips)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        nam_lay.addWidget(sep)

        # What to do with source locked PDF
        orig_lbl = QLabel("After unlocking, what should happen to the original locked PDF?")
        orig_lbl.setObjectName("mutedLabel")
        nam_lay.addWidget(orig_lbl)

        self._orig_action_combo = QComboBox()
        self._orig_action_combo.addItem("Rename original in place  (e.g. {name}_back.pdf)", "rename")
        self._orig_action_combo.addItem("Move & rename original to a backup folder", "move_backup")
        self._orig_action_combo.addItem("Keep original untouched", "keep")
        self._orig_action_combo.addItem("Move original to Recycle Bin (after verified unlock)", "recycle")
        nam_lay.addWidget(self._orig_action_combo)

        # Backup filename template
        self._bkp_tpl_container = QWidget()
        bkp_lay = QVBoxLayout(self._bkp_tpl_container)
        bkp_lay.setContentsMargins(16, 4, 0, 0)
        bkp_lay.setSpacing(6)

        bkp_lbl = QLabel("Original / backup filename template:")
        bkp_lbl.setObjectName("mutedLabel")
        bkp_lay.addWidget(bkp_lbl)

        self._bkp_tpl_edit = QLineEdit()
        self._bkp_tpl_edit.setProperty("mono", True)
        self._bkp_tpl_edit.setPlaceholderText(DEFAULT_BACKUP_TEMPLATE)
        bkp_lay.addWidget(self._bkp_tpl_edit)
        self._bkp_chips = TokenChipBar(FILENAME_TOKENS, self._bkp_tpl_edit)
        bkp_lay.addWidget(self._bkp_chips)

        # Backup folder options (shown only for move_backup)
        self._bkp_dir_container = QWidget()
        bd_lay = QVBoxLayout(self._bkp_dir_container)
        bd_lay.setContentsMargins(0, 6, 0, 0)
        bd_lay.setSpacing(6)

        bd_mode_row = QHBoxLayout()
        self._rb_bkp_rel = QRadioButton("Relative subfolder:")
        self._rb_bkp_abs = QRadioButton("Fixed backup folder:")
        self._bkp_dir_group = QButtonGroup(self)
        self._bkp_dir_group.addButton(self._rb_bkp_rel, 0)
        self._bkp_dir_group.addButton(self._rb_bkp_abs, 1)

        self._bkp_rel_edit = QLineEdit()
        self._bkp_rel_edit.setProperty("mono", True)
        self._bkp_rel_edit.setPlaceholderText("backups")
        bd_mode_row.addWidget(self._rb_bkp_rel)
        bd_mode_row.addWidget(self._bkp_rel_edit, 1)
        bd_lay.addLayout(bd_mode_row)

        bd_abs_row = QHBoxLayout()
        self._bkp_abs_edit = QLineEdit()
        self._bkp_abs_edit.setProperty("mono", True)
        self._bkp_abs_edit.setPlaceholderText("Pick backup folder…")
        self._btn_bkp_browse = QPushButton("Browse…")
        self._btn_bkp_browse.setObjectName("accentOutlineBtn")
        self._btn_bkp_browse.clicked.connect(self._browse_bkp_dir)
        bd_abs_row.addWidget(self._rb_bkp_abs)
        bd_abs_row.addWidget(self._bkp_abs_edit, 1)
        bd_abs_row.addWidget(self._btn_bkp_browse)
        bd_lay.addLayout(bd_abs_row)

        bkp_lay.addWidget(self._bkp_dir_container)
        nam_lay.addWidget(self._bkp_tpl_container)

        # ── Live Preview Card ───────────────────────────────────────────────
        prev_card = QFrame()
        prev_card.setObjectName("previewCard")
        prev_lay = QVBoxLayout(prev_card)
        prev_lay.setContentsMargins(12, 10, 12, 10)
        prev_lay.setSpacing(4)

        prev_hdr = QLabel("LIVE PATH PREVIEW")
        prev_hdr.setStyleSheet("font-size: 8pt; font-weight: 700; letter-spacing: 0.06em;")
        prev_hdr.setObjectName("mutedLabel")
        prev_lay.addWidget(prev_hdr)

        self._lbl_prev_src = QLabel()
        self._lbl_prev_src.setObjectName("monoLabel")
        self._lbl_prev_src.setWordWrap(True)

        self._lbl_prev_bkp = QLabel()
        self._lbl_prev_bkp.setObjectName("monoLabel")
        self._lbl_prev_bkp.setWordWrap(True)

        self._lbl_prev_out = QLabel()
        self._lbl_prev_out.setObjectName("monoLabel")
        self._lbl_prev_out.setWordWrap(True)

        self._lbl_prev_warn = QLabel()
        self._lbl_prev_warn.setObjectName("pillWarning")
        self._lbl_prev_warn.setWordWrap(True)
        self._lbl_prev_warn.hide()

        prev_lay.addWidget(self._lbl_prev_src)
        prev_lay.addWidget(self._lbl_prev_bkp)
        prev_lay.addWidget(self._lbl_prev_out)
        prev_lay.addWidget(self._lbl_prev_warn)
        nam_lay.addWidget(prev_card)

        root.addWidget(nam_card)

        # Connect signals
        self._loc_group.buttonClicked.connect(self._sync_enabled)
        self._bkp_dir_group.buttonClicked.connect(self._sync_enabled)
        self._orig_action_combo.currentIndexChanged.connect(self._sync_enabled)

        for edit in (
            self._rel_edit,
            self._abs_edit,
            self._dir_tpl_edit,
            self._out_tpl_edit,
            self._bkp_tpl_edit,
            self._bkp_rel_edit,
            self._bkp_abs_edit,
        ):
            edit.textChanged.connect(self._on_any_change)

    def _browse_abs_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Fixed Output Folder", self._abs_edit.text() or str(Path.home())
        )
        if folder:
            self._abs_edit.setText(folder)
            self._r_abs.setChecked(True)
            self._sync_enabled()

    def _browse_bkp_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Backup Folder", self._bkp_abs_edit.text() or str(Path.home())
        )
        if folder:
            self._bkp_abs_edit.setText(folder)
            self._rb_bkp_abs.setChecked(True)
            self._sync_enabled()

    def _apply_preset(self, idx: int) -> None:
        if idx <= 0 or self._loading:
            return
        _label, out_tpl, rename_orig, bkp_tpl, _desc = NAMING_PRESETS[idx - 1]
        self._loading = True
        self._out_tpl_edit.setText(out_tpl)
        self._bkp_tpl_edit.setText(bkp_tpl)
        target_action = "rename" if rename_orig else "keep"
        action_idx = self._orig_action_combo.findData(target_action)
        if action_idx >= 0:
            self._orig_action_combo.setCurrentIndex(action_idx)
        self._preset_combo.setCurrentIndex(0)
        self._loading = False
        self._sync_enabled()

    def _selected_mode(self) -> str:
        if self._r_rel.isChecked():
            return "relative"
        if self._r_abs.isChecked():
            return "absolute"
        if self._r_tpl.isChecked():
            return "template"
        if self._r_ask.isChecked():
            return "ask"
        return "same_dir"

    def _sync_enabled(self) -> None:
        mode = self._selected_mode()
        self._rel_edit.setEnabled(mode == "relative")
        self._abs_edit.setEnabled(mode == "absolute")
        self._btn_abs_browse.setEnabled(mode == "absolute")
        self._dir_tpl_edit.setEnabled(mode == "template")
        self._dir_chips.setEnabled(mode == "template")

        action = self._orig_action_combo.currentData()
        show_bkp = action in ("rename", "move_backup")
        self._bkp_tpl_container.setVisible(show_bkp)
        self._bkp_dir_container.setVisible(action == "move_backup")

        bkp_rel = self._rb_bkp_rel.isChecked()
        self._bkp_rel_edit.setEnabled(bkp_rel)
        self._bkp_abs_edit.setEnabled(not bkp_rel)
        self._btn_bkp_browse.setEnabled(not bkp_rel)

        self._on_any_change()

    def _on_any_change(self) -> None:
        if self._loading:
            return
        self._update_preview()
        self.changed.emit()

    def current_settings(self) -> dict[str, Any]:
        action = self._orig_action_combo.currentData() or "rename"
        return {
            "mode": self._selected_mode(),
            "rel_dir": self._rel_edit.text().strip() or "unlocked",
            "abs_dir": self._abs_edit.text().strip(),
            "dir_template": self._dir_tpl_edit.text().strip() or DEFAULT_DIR_TEMPLATE,
            "output_template": self._out_tpl_edit.text().strip() or DEFAULT_OUTPUT_TEMPLATE,
            "backup_template": self._bkp_tpl_edit.text().strip() or DEFAULT_BACKUP_TEMPLATE,
            "original_action": action,
            "rename_original": action in ("rename", "move_backup"),
            "backup_dir_mode": "absolute" if self._rb_bkp_abs.isChecked() else "relative",
            "backup_rel_dir": self._bkp_rel_edit.text().strip() or "backups",
            "backup_abs_dir": self._bkp_abs_edit.text().strip(),
            "conflict_policy": cfg.load_conflict_policy(),
            "verify_output": cfg.load_verify_output(),
            "preserve_timestamps": cfg.load_preserve_timestamps(),
        }

    def _update_preview(self) -> None:
        s = self.current_settings()
        override = str(Path.home() / "SelectedFolder") if s["mode"] == "ask" else None
        plan = preview_plan(self._sample_source, s, override_dir=override)

        self._lbl_prev_src.setText(f"Source:   {self._sample_source}")
        if plan.original_action in ("rename", "move_backup") and plan.backup_path:
            self._lbl_prev_bkp.setText(f"Backup:   {plan.backup_path}")
        elif plan.original_action == "recycle":
            self._lbl_prev_bkp.setText("Backup:   (original moved to Recycle Bin after verification)")
        else:
            self._lbl_prev_bkp.setText("Backup:   (original kept unchanged)")

        suffix = "  [folder chosen at run time]" if s["mode"] == "ask" else ""
        self._lbl_prev_out.setText(f"Unlocked: {plan.output_path}{suffix}")

        if plan.warning:
            self._lbl_prev_warn.setText(f"Note: {plan.warning}")
            self._lbl_prev_warn.show()
        else:
            self._lbl_prev_warn.hide()

    def load_from_config(self) -> None:
        self._loading = True
        s = cfg.load_output_settings()

        mode = s["mode"]
        {
            "same_dir": self._r_same,
            "relative": self._r_rel,
            "absolute": self._r_abs,
            "template": self._r_tpl,
            "ask": self._r_ask,
        }.get(mode, self._r_same).setChecked(True)

        self._rel_edit.setText(s["rel_dir"])
        self._abs_edit.setText(s["abs_dir"])
        self._dir_tpl_edit.setText(s["dir_template"])
        self._out_tpl_edit.setText(s["output_template"])
        self._bkp_tpl_edit.setText(s["backup_template"])

        idx = self._orig_action_combo.findData(s["original_action"])
        self._orig_action_combo.setCurrentIndex(idx if idx >= 0 else 0)

        if s["backup_dir_mode"] == "absolute":
            self._rb_bkp_abs.setChecked(True)
        else:
            self._rb_bkp_rel.setChecked(True)
        self._bkp_rel_edit.setText(s["backup_rel_dir"])
        self._bkp_abs_edit.setText(s["backup_abs_dir"])

        self._loading = False
        self._sync_enabled()

    def save_to_config(self) -> dict[str, Any]:
        s = self.current_settings()
        cfg.save_output_mode(s["mode"])
        cfg.save_output_rel_dir(s["rel_dir"])
        cfg.save_output_abs_dir(s["abs_dir"])
        cfg.save_output_dir_template(s["dir_template"])
        cfg.save_output_template(s["output_template"])
        cfg.save_backup_template(s["backup_template"])
        cfg.save_original_action(s["original_action"])
        cfg.save_backup_dir_mode(s["backup_dir_mode"])
        cfg.save_backup_rel_dir(s["backup_rel_dir"])
        cfg.save_backup_abs_dir(s["backup_abs_dir"])
        return s


class OutputConfigDialog(QDialog):
    """Modal quick-config dialog opened directly from the Unlock Studio."""

    def __init__(self, sample_source: str | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Output Location & Naming — PDF Pass")
        self.setMinimumSize(680, 620)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.widget = OutputConfigWidget(sample_source=sample_source)
        scroll.setWidget(self.widget)
        lay.addWidget(scroll, 1)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._on_save)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _on_save(self) -> None:
        self.widget.save_to_config()
        self.accept()
