import pikepdf
from pathlib import Path


def is_encrypted(pdf_path: str) -> bool:
    try:
        with pikepdf.open(pdf_path):
            return False
    except pikepdf.PasswordError:
        return True
    except Exception:
        return False


def try_password(pdf_path: str, password: str) -> bool:
    try:
        with pikepdf.open(pdf_path, password=password):
            return True
    except pikepdf.PasswordError:
        return False
    except Exception:
        return False


def remove_password(pdf_path: str, password: str, output_path: str) -> None:
    with pikepdf.open(pdf_path, password=password) as pdf:
        pdf.save(output_path)
