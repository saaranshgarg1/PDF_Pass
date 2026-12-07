from pathlib import Path

from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFileDialog, QAbstractItemView,
    QGroupBox, QCheckBox, QLineEdit, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent

import core.config as cfg


class PDFListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setAlternatingRowColors(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            if any(
                url.toLocalFile().lower().endswith(".pdf")
                for url in event.mimeData().urls()
            ):
                event.acceptProposedAction()
                return
        event.ignore()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".pdf"):
                self.add_pdf(path)
        event.acceptProposedAction()

    def _existing_paths(self) -> set:
        return {
            self.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.count())
        }

    def add_pdf(self, path: str) -> bool:
        if path in self._existing_paths():
            return False
        item = QListWidgetItem(f"  {Path(path).name}")
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setToolTip(path)
        self.addItem(item)
        return True

    def all_paths(self) -> list:
        return [
            self.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.count())
        ]


class AddPDFsPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Select PDF Files")
        self.setSubTitle(
            "Add the PDF files you want to unlock. "
            "Drag & drop files here, or use the buttons. "
            "You can also enable the Hot Directory below."
        )
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 8, 16, 8)

        # ── PDF list ──────────────────────────────────────────────────────
        hint = QLabel("Drop PDF files onto the list, or use Add Files / Add Folder:")
        hint.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        layout.addWidget(hint)

        self.list_widget = PDFListWidget()
        self.list_widget.model().rowsInserted.connect(self._on_list_changed)
        self.list_widget.model().rowsRemoved.connect(self._on_list_changed)
        layout.addWidget(self.list_widget)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_add_files = QPushButton("＋ Add Files…")
        self.btn_add_folder = QPushButton("📁 Add Folder…")
        self.btn_remove = QPushButton("Remove Selected")
        self.btn_clear = QPushButton("Clear All")

        self.btn_remove.setObjectName("secondaryBtn")
        self.btn_clear.setObjectName("secondaryBtn")

        for b in (self.btn_add_files, self.btn_add_folder,
                  self.btn_remove, self.btn_clear):
            b.setFixedHeight(34)

        btn_row.addWidget(self.btn_add_files)
        btn_row.addWidget(self.btn_add_folder)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_remove)
        btn_row.addWidget(self.btn_clear)
        layout.addLayout(btn_row)

        self.status_label = QLabel("No files added yet.")
        self.status_label.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        layout.addWidget(self.status_label)

        # ── Hot Directory panel ───────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        hot_grp = QGroupBox("HOT DIRECTORY")
        hot_layout = QVBoxLayout(hot_grp)
        hot_layout.setSpacing(8)

        hot_desc = QLabel(
            "When enabled, any PDF placed in the watched folder is automatically "
            "processed using your current password list."
        )
        hot_desc.setWordWrap(True)
        hot_desc.setStyleSheet("color: #a0aec0; font-size: 9pt;")
        hot_layout.addWidget(hot_desc)

        self._hot_enabled = QCheckBox("Enable Hot Directory monitoring")
        self._hot_enabled.stateChanged.connect(self._on_hot_toggled)
        hot_layout.addWidget(self._hot_enabled)

        hot_dir_row = QHBoxLayout()
        hot_dir_row.addSpacing(20)
        self._hot_dir_edit = QLineEdit()
        self._hot_dir_edit.setPlaceholderText("Pick a folder to watch…")
        self._hot_dir_edit.setReadOnly(True)
        self._btn_hot_browse = QPushButton("Browse…")
        self._btn_hot_browse.setObjectName("hotBtn")
        self._btn_hot_browse.setFixedHeight(30)
        self._btn_hot_browse.setFixedWidth(90)
        self._btn_hot_browse.clicked.connect(self._browse_hot_dir)
        hot_dir_row.addWidget(self._hot_dir_edit, 1)
        hot_dir_row.addWidget(self._btn_hot_browse)
        hot_layout.addLayout(hot_dir_row)

        self._hot_status_lbl = QLabel("")
        self._hot_status_lbl.setStyleSheet("color: #68d391; font-size: 9pt; font-weight: 600;")
        hot_layout.addWidget(self._hot_status_lbl)

        layout.addWidget(hot_grp)

        # ── Connections ───────────────────────────────────────────────────
        self.btn_add_files.clicked.connect(self._add_files)
        self.btn_add_folder.clicked.connect(self._add_folder)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear.clicked.connect(self._clear_all)

    # ── Hot Directory ─────────────────────────────────────────────────────

    def initializePage(self):
        # Load saved hot dir settings
        self._hot_enabled.setChecked(cfg.load_hot_dir_enabled())
        self._hot_dir_edit.setText(cfg.load_hot_dir_path())
        self._on_hot_toggled(
            Qt.CheckState.Checked.value if cfg.load_hot_dir_enabled()
            else Qt.CheckState.Unchecked.value
        )

    def _on_hot_toggled(self, state):
        enabled = state == Qt.CheckState.Checked.value
        self._hot_dir_edit.setEnabled(enabled)
        self._btn_hot_browse.setEnabled(enabled)
        self._update_hot_status()

    def _browse_hot_dir(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Hot Directory",
            self._hot_dir_edit.text() or str(Path.home())
        )
        if folder:
            self._hot_dir_edit.setText(folder)
            self._update_hot_status()

    def _update_hot_status(self):
        enabled = self._hot_enabled.isChecked()
        path = self._hot_dir_edit.text().strip()
        if enabled and path:
            self._hot_status_lbl.setText(f"🟢 Monitoring: {path}")
        elif enabled and not path:
            self._hot_status_lbl.setText("⚠ Pick a directory to start monitoring.")
            self._hot_status_lbl.setStyleSheet("color: #f6ad55; font-size: 9pt; font-weight: 600;")
        else:
            self._hot_status_lbl.setText("⚫ Hot Directory disabled.")
            self._hot_status_lbl.setStyleSheet("color: #718096; font-size: 9pt;")

    # ── PDF list actions ──────────────────────────────────────────────────

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select PDF Files", "", "PDF Files (*.pdf)"
        )
        for p in paths:
            self.list_widget.add_pdf(p)

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            for pdf in sorted(Path(folder).rglob("*.pdf")):
                self.list_widget.add_pdf(str(pdf))

    def _remove_selected(self):
        for item in self.list_widget.selectedItems():
            self.list_widget.takeItem(self.list_widget.row(item))

    def _clear_all(self):
        self.list_widget.clear()

    def _on_list_changed(self):
        count = self.list_widget.count()
        if count == 0:
            self.status_label.setText("No files added yet.")
        elif count == 1:
            self.status_label.setText("1 file selected.")
        else:
            self.status_label.setText(f"{count} files selected.")
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        return self.list_widget.count() > 0

    def validatePage(self) -> bool:
        self.wizard().pdf_paths = self.list_widget.all_paths()

        # Persist and apply hot dir settings
        enabled = self._hot_enabled.isChecked()
        path = self._hot_dir_edit.text().strip()
        cfg.save_hot_dir_enabled(enabled)
        cfg.save_hot_dir_path(path)
        wiz = self.wizard()
        wiz.hot_dir_enabled = enabled
        wiz.hot_dir_path = path
        wiz.apply_hot_watcher()

        return True
