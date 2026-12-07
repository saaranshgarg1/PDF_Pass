"""
Windows 10/11 native polish and OS integration helpers.
Safely degrades to clean cross-platform fallbacks on Linux and macOS.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication

IS_WINDOWS = sys.platform == "win32"

_APP_USER_MODEL_ID = "PDFPass.Desktop.2"
_CONTEXT_MENU_REG_PATH = r"Software\Classes\SystemFileAssociations\.pdf\shell\PDFPass"
_STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_STARTUP_VALUE_NAME = "PDFPass"


def set_app_user_model_id(app_id: str = _APP_USER_MODEL_ID) -> None:
    """Ensure Windows taskbar pins & groups PDF Pass under its own icon."""
    if not IS_WINDOWS:
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def apply_window_chrome(widget, is_dark: bool) -> None:
    """
    Enable Windows 10/11 DWM dark title bar and rounded window corners.
    Safe no-op on non-Windows platforms.
    """
    if not IS_WINDOWS or widget is None:
        return
    try:
        import ctypes
        hwnd = int(widget.winId())
        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1 if is_dark else 0)
        # DWMWA_USE_IMMERSIVE_DARK_MODE: 20 on Win10 20H1+/Win11, 19 on older Win10
        res = dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)
        )
        if res != 0:
            dwmapi.DwmSetWindowAttribute(
                hwnd, 19, ctypes.byref(value), ctypes.sizeof(value)
            )
        # DWMWA_WINDOW_CORNER_PREFERENCE = 33 -> DWMWCP_ROUND = 2 (Windows 11)
        corner = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(
            hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner)
        )
    except Exception:
        pass


def detect_system_dark_mode() -> bool:
    """Detect whether the host OS prefers dark mode."""
    if IS_WINDOWS:
        try:
            import winreg
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return int(val) == 0
        except Exception:
            pass

    app = QGuiApplication.instance()
    if app is not None:
        try:
            scheme = app.styleHints().colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return True
            if scheme == Qt.ColorScheme.Light:
                return False
        except Exception:
            pass
    return True


def reveal_in_explorer(file_path: str) -> bool:
    """Open file manager highlighting file_path."""
    p = Path(file_path)
    target = p if p.exists() else p.parent
    if not target.exists():
        return False
    try:
        if IS_WINDOWS:
            if p.exists():
                subprocess.Popen(["explorer", "/select,", str(p)])
            else:
                subprocess.Popen(["explorer", str(target)])
            return True
        if sys.platform == "darwin":
            if p.exists():
                subprocess.Popen(["open", "-R", str(p)])
            else:
                subprocess.Popen(["open", str(target)])
            return True
        subprocess.Popen(["xdg-open", str(target if target.is_dir() else target.parent)])
        return True
    except Exception:
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(target.parent if target.is_file() else target)))


def open_file(file_path: str) -> bool:
    """Open a file with the OS default handler (e.g. PDF viewer)."""
    p = Path(file_path)
    if not p.exists():
        return False
    try:
        if IS_WINDOWS:
            os.startfile(str(p))  # type: ignore[attr-defined]
            return True
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
    except Exception:
        return False


def _launch_command(extra_args: str = "") -> str:
    """Build command string suitable for Windows Registry shell/Run entries."""
    if getattr(sys, "frozen", False):
        exe = f'"{sys.executable}"'
        return f"{exe} {extra_args}".strip()
    main_py = Path(__file__).resolve().parent.parent / "main.py"
    py = sys.executable.replace("python.exe", "pythonw.exe")
    if not Path(py).exists():
        py = sys.executable
    return f'"{py}" "{main_py}" {extra_args}'.strip()


def is_context_menu_installed() -> bool:
    """Check if 'Unlock with PDF Pass' is registered for .pdf files in HKCU."""
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CONTEXT_MENU_REG_PATH):
            return True
    except OSError:
        return False


def set_context_menu_installed(enabled: bool) -> tuple[bool, str]:
    """Install or remove per-user Windows Explorer right-click entry (no admin needed)."""
    if not IS_WINDOWS:
        return False, "Explorer context menu integration is only available on Windows."
    try:
        import winreg
        if enabled:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _CONTEXT_MENU_REG_PATH) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "Unlock with PDF Pass")
                icon_path = sys.executable if getattr(sys, "frozen", False) else str(
                    Path(__file__).resolve().parent.parent / "assets" / "icon.ico"
                )
                if Path(icon_path).exists():
                    winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, f'"{icon_path}"')
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _CONTEXT_MENU_REG_PATH + r"\command") as cmd_key:
                winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, _launch_command('"%1"'))
            return True, "Added 'Unlock with PDF Pass' to Windows Explorer right-click menu."
        else:
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _CONTEXT_MENU_REG_PATH + r"\command")
            except OSError:
                pass
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _CONTEXT_MENU_REG_PATH)
            except OSError:
                pass
            return True, "Removed Explorer right-click menu entry."
    except Exception as exc:
        return False, f"Registry update failed: {exc}"


def is_startup_enabled() -> bool:
    """Check if PDF Pass is registered to launch minimized on Windows login."""
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _STARTUP_REG_PATH) as key:
            winreg.QueryValueEx(key, _STARTUP_VALUE_NAME)
            return True
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> tuple[bool, str]:
    """Toggle per-user Windows startup entry (launches minimized to tray)."""
    if not IS_WINDOWS:
        return False, "Start-with-Windows is only available on Windows."
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _STARTUP_REG_PATH) as key:
            if enabled:
                winreg.SetValueEx(
                    key, _STARTUP_VALUE_NAME, 0, winreg.REG_SZ,
                    _launch_command("--minimized"),
                )
                return True, "PDF Pass will start minimized in the system tray at login."
            try:
                winreg.DeleteValue(key, _STARTUP_VALUE_NAME)
            except OSError:
                pass
            return True, "Removed PDF Pass from Windows startup."
    except Exception as exc:
        return False, f"Could not update startup setting: {exc}"


def send_to_recycle_bin(file_path: str) -> None:
    """
    Move file_path to the OS Recycle Bin / Trash.
    Uses Win32 SHFileOperationW on Windows, falls back to unlink on other OSes if Trash unavailable.
    """
    p = Path(file_path)
    if not p.exists():
        return
    if IS_WINDOWS:
        import ctypes
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND),
                ("wFunc", wintypes.UINT),
                ("pFrom", wintypes.LPCWSTR),
                ("pTo", wintypes.LPCWSTR),
                ("fFlags", ctypes.c_uint16),
                ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", wintypes.LPCWSTR),
            ]

        FO_DELETE = 3
        FOF_SILENT = 0x0004
        FOF_NOCONFIRMATION = 0x0010
        FOF_ALLOWUNDO = 0x0040
        FOF_NOERRORUI = 0x0400

        op = SHFILEOPSTRUCTW()
        op.wFunc = FO_DELETE
        op.pFrom = str(p.resolve()) + "\0\0"
        op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
        rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if rc != 0:
            raise OSError(f"SHFileOperationW failed with code {rc}")
        return

    # Linux/macOS fallback: try gio trash, else unlink
    try:
        res = subprocess.run(["gio", "trash", str(p)], capture_output=True, timeout=10)
        if res.returncode == 0:
            return
    except Exception:
        pass
    p.unlink()


def resource_path(relative: str) -> Path:
    """Resolve bundled asset paths both in dev and PyInstaller one-file EXE."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / relative
