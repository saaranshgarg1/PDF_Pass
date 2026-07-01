from PySide6.QtCore import QSettings


def _s() -> QSettings:
    return QSettings("PDFPass", "PDFPass")


def load_last_passwords() -> str:
    return _s().value("last_passwords", "", type=str)


def save_last_passwords(text: str) -> None:
    s = _s()
    s.setValue("last_passwords", text)
    s.sync()


def load_last_output_dir() -> str:
    return _s().value("last_output_dir", "", type=str)


def save_last_output_dir(path: str) -> None:
    s = _s()
    s.setValue("last_output_dir", path)
    s.sync()
