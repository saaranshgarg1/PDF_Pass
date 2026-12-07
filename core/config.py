"""
Persistent application settings backed by QSettings (Windows Registry / INI),
with JSON export/import, legacy key migration, and reset-to-defaults.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSettings

from core.naming import (
    DEFAULT_BACKUP_TEMPLATE,
    DEFAULT_DIR_TEMPLATE,
    DEFAULT_OUTPUT_TEMPLATE,
)

ORG_NAME = "PDFPass"
APP_NAME = "PDFPass"
APP_VERSION = "2.0.0"

_DEFAULT_THREADS = max(1, min(4, (os.cpu_count() or 2)))

DEFAULTS: dict[str, Any] = {
    # Passwords
    "last_passwords": "",
    "passwords_file_path": "",
    "passwords_mode": "manual",
    "mask_passwords": True,
    "clipboard_clear_secs": 30,
    "recent_hit_passwords": "[]",
    # Output location
    "output_mode": "same_dir",          # same_dir | relative | absolute | template | ask
    "output_abs_dir": "",
    "output_rel_dir": "unlocked",
    "output_dir_template": DEFAULT_DIR_TEMPLATE,
    "last_ask_dir": "",
    # Naming & original handling
    "output_template": DEFAULT_OUTPUT_TEMPLATE,   # {name}.pdf
    "rename_original": True,
    "original_action": "rename",                  # rename | keep | move_backup | recycle
    "backup_template": DEFAULT_BACKUP_TEMPLATE,   # {name}_back.pdf
    "backup_dir_mode": "relative",                # relative | absolute
    "backup_rel_dir": "backups",
    "backup_abs_dir": "",
    # Legacy prefix/suffix kept only for migration
    "output_prefix": "",
    "output_suffix": "",
    "original_prefix": "",
    "original_suffix": "_back",
    # File safety & processing
    "conflict_policy": "auto_number",   # auto_number | skip | overwrite
    "verify_output": True,
    "preserve_timestamps": False,
    "strip_owner_restrictions": True,
    "worker_threads": _DEFAULT_THREADS,
    "smart_password_cache": True,
    # Hot folder & tray
    "hot_dir_enabled": False,
    "hot_dir_path": "",
    "hot_dir_recursive": False,
    "hot_dir_notify": True,
    "minimize_to_tray": False,
    # Appearance
    "theme": "system",                  # system | dark | light
    "window_geometry": "",
}

_EXPORT_KEYS = [
    k for k in DEFAULTS
    if k not in ("last_passwords", "recent_hit_passwords", "window_geometry")
]


def _s() -> QSettings:
    return QSettings(ORG_NAME, APP_NAME)


def _get_str(key: str) -> str:
    return _s().value(key, DEFAULTS[key], type=str)


def _get_bool(key: str) -> bool:
    val = _s().value(key, DEFAULTS[key])
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "on")
    return bool(val)


def _get_int(key: str) -> int:
    try:
        return int(_s().value(key, DEFAULTS[key]))
    except (TypeError, ValueError):
        return int(DEFAULTS[key])


def _set(key: str, value: Any) -> None:
    s = _s()
    s.setValue(key, value)
    s.sync()


# ── Passwords ─────────────────────────────────────────────────────────────────

def load_last_passwords() -> str:
    return _get_str("last_passwords")


def save_last_passwords(text: str) -> None:
    _set("last_passwords", text)


def load_passwords_file_path() -> str:
    return _get_str("passwords_file_path")


def save_passwords_file_path(path: str) -> None:
    _set("passwords_file_path", path)


def load_password_store_path() -> str:
    return load_passwords_file_path()


def save_password_store_path(path: str) -> None:
    save_passwords_file_path(path)


def load_passwords_mode() -> str:
    return _get_str("passwords_mode")


def save_passwords_mode(mode: str) -> None:
    _set("passwords_mode", mode)


def load_mask_passwords() -> bool:
    return _get_bool("mask_passwords")


def save_mask_passwords(value: bool) -> None:
    _set("mask_passwords", bool(value))


def load_clipboard_clear_secs() -> int:
    return max(0, _get_int("clipboard_clear_secs"))


def save_clipboard_clear_secs(secs: int) -> None:
    _set("clipboard_clear_secs", max(0, int(secs)))


def load_recent_hit_passwords() -> list[str]:
    raw = _get_str("recent_hit_passwords")
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [str(x) for x in data if x]
    except json.JSONDecodeError:
        pass
    return []


def record_hit_password(password: str, max_items: int = 25) -> None:
    if not password:
        return
    hits = [p for p in load_recent_hit_passwords() if p != password]
    hits.insert(0, password)
    _set("recent_hit_passwords", json.dumps(hits[:max_items]))


def clear_recent_hit_passwords() -> None:
    _set("recent_hit_passwords", "[]")


def load_passwords_from_store() -> list[str]:
    """Read the password store file; returns [] if unset or unreadable."""
    path = load_passwords_file_path().strip()
    if not path:
        return []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return [line.strip() for line in fh if line.strip()]
    except OSError:
        return []


def load_effective_passwords() -> list[str]:
    """Return active passwords: store file first, falling back to last session list."""
    pwds = load_passwords_from_store()
    if not pwds:
        pwds = [line.strip() for line in load_last_passwords().splitlines() if line.strip()]
    return pwds


# ── Output Location ───────────────────────────────────────────────────────────

def load_output_mode() -> str:
    """Returns 'same_dir', 'relative', 'absolute', 'template', or 'ask'."""
    val = _get_str("output_mode")
    if val not in ("same_dir", "relative", "absolute", "template", "ask"):
        return "same_dir"
    return val


def save_output_mode(mode: str) -> None:
    _set("output_mode", mode)


def load_output_abs_dir() -> str:
    return _get_str("output_abs_dir")


def save_output_abs_dir(path: str) -> None:
    _set("output_abs_dir", path)


def load_output_rel_dir() -> str:
    return _get_str("output_rel_dir")


def save_output_rel_dir(path: str) -> None:
    _set("output_rel_dir", path)


def load_output_dir_template() -> str:
    return _get_str("output_dir_template") or DEFAULT_DIR_TEMPLATE


def save_output_dir_template(tpl: str) -> None:
    _set("output_dir_template", tpl.strip() or DEFAULT_DIR_TEMPLATE)


def load_last_ask_dir() -> str:
    return _get_str("last_ask_dir")


def save_last_ask_dir(path: str) -> None:
    _set("last_ask_dir", path)


# ── Output Naming & Original Handling ─────────────────────────────────────────

def load_output_template() -> str:
    s = _s()
    if s.contains("output_template"):
        val = s.value("output_template", DEFAULT_OUTPUT_TEMPLATE, type=str).strip()
        return val or DEFAULT_OUTPUT_TEMPLATE
    # Legacy migration from output_prefix / output_suffix
    pfx = s.value("output_prefix", "", type=str)
    sfx = s.value("output_suffix", "", type=str)
    if pfx or sfx:
        return f"{pfx}{{name}}{sfx}.pdf"
    return DEFAULT_OUTPUT_TEMPLATE


def save_output_template(template: str) -> None:
    _set("output_template", template.strip() or DEFAULT_OUTPUT_TEMPLATE)


def load_backup_template() -> str:
    s = _s()
    if s.contains("backup_template"):
        val = s.value("backup_template", DEFAULT_BACKUP_TEMPLATE, type=str).strip()
        return val or DEFAULT_BACKUP_TEMPLATE
    pfx = s.value("original_prefix", "", type=str)
    sfx = s.value("original_suffix", "_back", type=str) or "_back"
    return f"{pfx}{{name}}{sfx}.pdf"


def save_backup_template(template: str) -> None:
    _set("backup_template", template.strip() or DEFAULT_BACKUP_TEMPLATE)


def load_rename_original() -> bool:
    return _get_bool("rename_original")


def save_rename_original(value: bool) -> None:
    _set("rename_original", bool(value))


def load_original_action() -> str:
    """Returns 'rename', 'keep', 'move_backup', or 'recycle'."""
    s = _s()
    if s.contains("original_action"):
        val = s.value("original_action", "rename", type=str)
        if val in ("rename", "keep", "move_backup", "recycle"):
            return val
    return "rename" if load_rename_original() else "keep"


def save_original_action(action: str) -> None:
    if action not in ("rename", "keep", "move_backup", "recycle"):
        action = "rename"
    _set("original_action", action)
    _set("rename_original", action in ("rename", "move_backup"))


def load_backup_dir_mode() -> str:
    val = _get_str("backup_dir_mode")
    return val if val in ("relative", "absolute") else "relative"


def save_backup_dir_mode(mode: str) -> None:
    _set("backup_dir_mode", mode)


def load_backup_rel_dir() -> str:
    return _get_str("backup_rel_dir") or "backups"


def save_backup_rel_dir(path: str) -> None:
    _set("backup_rel_dir", path.strip() or "backups")


def load_backup_abs_dir() -> str:
    return _get_str("backup_abs_dir")


def save_backup_abs_dir(path: str) -> None:
    _set("backup_abs_dir", path.strip())


# Legacy wrappers kept for compatibility
def load_output_prefix() -> str:
    return _get_str("output_prefix")


def save_output_prefix(prefix: str) -> None:
    _set("output_prefix", prefix)


def load_output_suffix() -> str:
    return _get_str("output_suffix")


def save_output_suffix(suffix: str) -> None:
    _set("output_suffix", suffix)


def load_original_prefix() -> str:
    return _get_str("original_prefix")


def save_original_prefix(prefix: str) -> None:
    _set("original_prefix", prefix)


def load_original_suffix() -> str:
    return _get_str("original_suffix")


def save_original_suffix(suffix: str) -> None:
    _set("original_suffix", suffix)


# ── Safety & Performance ──────────────────────────────────────────────────────

def load_conflict_policy() -> str:
    val = _get_str("conflict_policy")
    return val if val in ("auto_number", "skip", "overwrite") else "auto_number"


def save_conflict_policy(policy: str) -> None:
    _set("conflict_policy", policy)


def load_verify_output() -> bool:
    return _get_bool("verify_output")


def save_verify_output(value: bool) -> None:
    _set("verify_output", bool(value))


def load_preserve_timestamps() -> bool:
    return _get_bool("preserve_timestamps")


def save_preserve_timestamps(value: bool) -> None:
    _set("preserve_timestamps", bool(value))


def load_strip_owner_restrictions() -> bool:
    return _get_bool("strip_owner_restrictions")


def save_strip_owner_restrictions(value: bool) -> None:
    _set("strip_owner_restrictions", bool(value))


def load_worker_threads() -> int:
    return max(1, min(16, _get_int("worker_threads")))


def save_worker_threads(count: int) -> None:
    _set("worker_threads", max(1, min(16, int(count))))


def load_smart_password_cache() -> bool:
    return _get_bool("smart_password_cache")


def save_smart_password_cache(value: bool) -> None:
    _set("smart_password_cache", bool(value))


def load_output_settings() -> dict[str, Any]:
    """Single source of truth for Quick Unlock, Batch Wizard, and Hot Folder."""
    action = load_original_action()
    return {
        "mode": load_output_mode(),
        "abs_dir": load_output_abs_dir(),
        "rel_dir": load_output_rel_dir(),
        "dir_template": load_output_dir_template(),
        "output_template": load_output_template(),
        "backup_template": load_backup_template(),
        "original_action": action,
        "rename_original": action in ("rename", "move_backup"),
        "backup_dir_mode": load_backup_dir_mode(),
        "backup_rel_dir": load_backup_rel_dir(),
        "backup_abs_dir": load_backup_abs_dir(),
        "conflict_policy": load_conflict_policy(),
        "verify_output": load_verify_output(),
        "preserve_timestamps": load_preserve_timestamps(),
    }


def describe_output_settings(s: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return concise (location_summary, naming_summary) strings."""
    cfg_s = s or load_output_settings()
    mode = cfg_s["mode"]
    if mode == "absolute":
        loc = cfg_s["abs_dir"] or "Fixed folder (not set)"
    elif mode == "relative":
        loc = f"Source folder / {cfg_s['rel_dir'] or 'unlocked'}"
    elif mode == "template":
        loc = cfg_s["dir_template"]
    elif mode == "ask":
        loc = "Ask folder each time"
    else:
        loc = "Same folder as source"

    out_tpl = cfg_s["output_template"]
    action = cfg_s.get("original_action", "rename")
    if action == "rename":
        naming = f"Source -> {cfg_s['backup_template']}  |  Output -> {out_tpl}"
    elif action == "move_backup":
        dest = cfg_s["backup_abs_dir"] if cfg_s["backup_dir_mode"] == "absolute" else cfg_s["backup_rel_dir"]
        naming = f"Source -> {dest}/{cfg_s['backup_template']}  |  Output -> {out_tpl}"
    elif action == "recycle":
        naming = f"Source -> Recycle Bin  |  Output -> {out_tpl}"
    else:
        naming = f"Keep original  |  Output -> {out_tpl}"

    return loc, naming


# ── Hot Directory & Tray ──────────────────────────────────────────────────────

def load_hot_dir_enabled() -> bool:
    return _get_bool("hot_dir_enabled")


def save_hot_dir_enabled(value: bool) -> None:
    _set("hot_dir_enabled", bool(value))


def load_hot_dir_path() -> str:
    return _get_str("hot_dir_path")


def save_hot_dir_path(path: str) -> None:
    _set("hot_dir_path", path.strip())


def load_hot_dir_recursive() -> bool:
    return _get_bool("hot_dir_recursive")


def save_hot_dir_recursive(value: bool) -> None:
    _set("hot_dir_recursive", bool(value))


def load_hot_dir_notify() -> bool:
    return _get_bool("hot_dir_notify")


def save_hot_dir_notify(value: bool) -> None:
    _set("hot_dir_notify", bool(value))


def load_minimize_to_tray() -> bool:
    return _get_bool("minimize_to_tray")


def save_minimize_to_tray(value: bool) -> None:
    _set("minimize_to_tray", bool(value))


# ── Theme & Window ────────────────────────────────────────────────────────────

def load_theme() -> str:
    """Returns 'system', 'dark', or 'light'."""
    val = _get_str("theme")
    return val if val in ("system", "dark", "light") else "system"


def save_theme(theme: str) -> None:
    if theme not in ("system", "dark", "light"):
        theme = "system"
    _set("theme", theme)


def load_window_geometry() -> bytes:
    val = _s().value("window_geometry", b"")
    if isinstance(val, (bytes, bytearray)):
        return bytes(val)
    return b""


def save_window_geometry(data: bytes) -> None:
    _set("window_geometry", data)


# ── Import / Export / Reset ───────────────────────────────────────────────────

def export_settings_json(file_path: str) -> None:
    """Export non-secret configuration to a JSON file."""
    s = _s()
    payload = {"app": APP_NAME, "version": APP_VERSION, "settings": {}}
    for k in _EXPORT_KEYS:
        default = DEFAULTS[k]
        if isinstance(default, bool):
            payload["settings"][k] = _get_bool(k)
        elif isinstance(default, int):
            payload["settings"][k] = _get_int(k)
        else:
            payload["settings"][k] = s.value(k, default, type=str)
    Path(file_path).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def import_settings_json(file_path: str) -> int:
    """Import settings from JSON; returns count of keys imported."""
    raw = json.loads(Path(file_path).read_text(encoding="utf-8"))
    entries = raw.get("settings", raw) if isinstance(raw, dict) else {}
    if not isinstance(entries, dict):
        raise ValueError("Invalid settings file format.")
    s = _s()
    applied = 0
    for k, v in entries.items():
        if k in _EXPORT_KEYS:
            s.setValue(k, v)
            applied += 1
    s.sync()
    return applied


def reset_to_defaults(keep_passwords: bool = True) -> None:
    """Restore default settings, optionally preserving password list & store."""
    saved_pwds = load_last_passwords() if keep_passwords else ""
    saved_store = load_password_store_path() if keep_passwords else ""
    s = _s()
    s.clear()
    for k, v in DEFAULTS.items():
        s.setValue(k, v)
    if keep_passwords:
        s.setValue("last_passwords", saved_pwds)
        s.setValue("passwords_file_path", saved_store)
    s.sync()
