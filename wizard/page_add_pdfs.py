from pathlib import Path

from PySide6.QtWidgets import (
    QWizardPage, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFileDialog, QAbstractItemView
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent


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
            "Drag & drop files here, or use the buttons below."
        )
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(16, 8, 16, 8)

        hint = QLabel("Drop PDF files onto the list, or use Add Files / Add Folder:")
        hint.setStyleSheet("color: #555; font-size: 9pt;")
        layout.addWidget(hint)

        self.list_widget = PDFListWidget()
        self.list_widget.model().rowsInserted.connect(self._on_list_changed)
        self.list_widget.model().rowsRemoved.connect(self._on_list_changed)
        layout.addWidget(self.list_widget)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.btn_add_files = QPushButton("Add Files…")
        self.btn_add_folder = QPushButton("Add Folder…")
        self.btn_remove = QPushButton("Remove Selected")
        self.btn_clear = QPushButton("Clear All")

        self.btn_remove.setObjectName("secondaryBtn")
        self.btn_clear.setObjectName("secondaryBtn")

        for b in (self.btn_add_files, self.btn_add_folder,
                  self.btn_remove, self.btn_clear):
            b.setFixedHeight(32)

        btn_row.addWidget(self.btn_add_files)
        btn_row.addWidget(self.btn_add_folder)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_remove)
        btn_row.addWidget(self.btn_clear)
        layout.addLayout(btn_row)

        self.status_label = QLabel("No files added yet.")
        self.status_label.setStyleSheet("color: #555; font-size: 9pt;")
        layout.addWidget(self.status_label)

        self.btn_add_files.clicked.connect(self._add_files)
        self.btn_add_folder.clicked.connect(self._add_folder)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear.clicked.connect(self._clear_all)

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
        return True
