from PySide6.QtWidgets import QWizard
from PySide6.QtCore import Qt

from .page_welcome import WelcomePage
from .page_add_pdfs import AddPDFsPage
from .page_passwords import PasswordListPage
from .page_process import ProcessPage
from .page_results import ResultsPage

PAGE_WELCOME = 0
PAGE_ADD_PDFS = 1
PAGE_PASSWORDS = 2
PAGE_PROCESS = 3
PAGE_RESULTS = 4


class PDFPassWizard(QWizard):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Pass — Bulk PDF Unlocker")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setMinimumSize(840, 600)
        self.resize(920, 640)

        # Shared state
        self.pdf_paths: list[str] = []
        self.passwords: list[str] = []
        self.results: dict[str, dict] = {}

        self.setPage(PAGE_WELCOME, WelcomePage())
        self.setPage(PAGE_ADD_PDFS, AddPDFsPage())
        self.setPage(PAGE_PASSWORDS, PasswordListPage())
        self.setPage(PAGE_PROCESS, ProcessPage())
        self.setPage(PAGE_RESULTS, ResultsPage())

        self.setStartId(PAGE_WELCOME)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
        self.setOption(QWizard.WizardOption.HaveHelpButton, False)
