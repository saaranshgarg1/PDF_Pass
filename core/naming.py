"""
Filename and directory template engine for PDF Pass.

Supports intuitive placeholders:
  Filename templates:
    {name}    Original filename without .pdf extension
    {ext}     File extension including dot (e.g. .pdf)
    {date}    Current date YYYY-MM-DD
    {year}    4-digit year YYYY
    {month}   2-digit month MM
    {day}     2-digit day DD
    {time}    Current time HH-MM-SS
    {parent}  Parent folder name
    {index}   1-based batch index (001, 002, ...)

  Directory templates (in addition to above):
    {dir}     Full path of the original file's parent directory

Default rename behavior:
  Source backup:  {name}_back.pdf
  Unlocked output: {name}.pdf
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

DEFAULT_OUTPUT_TEMPLATE = "{name}.pdf"
DEFAULT_BACKUP_TEMPLATE = "{name}_back.pdf"
DEFAULT_DIR_TEMPLATE = "{dir}/unlocked"

FILENAME_TOKENS = (
    ("{name}", "Original name (without .pdf)"),
    ("{date}", "Date (YYYY-MM-DD)"),
    ("{time}", "Time (HH-MM-SS)"),
    ("{parent}", "Parent folder name"),
    ("{index}", "Batch number (001, 002...)"),
    ("{year}", "Year (YYYY)"),
    ("{month}", "Month (MM)"),
)

DIR_TOKENS = (
    ("{dir}", "Original file directory"),
    ("{parent}", "Parent folder name"),
    ("{date}", "Date (YYYY-MM-DD)"),
    ("{year}", "Year (YYYY)"),
    ("{month}", "Month (MM)"),
    ("{name}", "File name (without .pdf)"),
)

NAMING_PRESETS = [
    (
        "Swap in-place (Default)",
        "{name}.pdf",
        True,
        "{name}_back.pdf",
        "Renames original to report_back.pdf and saves unlocked copy as report.pdf",
    ),
    (
        "Keep original + _unlocked",
        "{name}_unlocked.pdf",
        False,
        "{name}_back.pdf",
        "Leaves report.pdf untouched and saves report_unlocked.pdf",
    ),
    (
        "Dated unlocked copy",
        "{name}_{date}.pdf",
        False,
        "{name}_back.pdf",
        "Leaves original untouched and appends today's date",
    ),
    (
        "Archive original with date",
        "{name}.pdf",
        True,
        "{name}_locked_{date}.pdf",
        "Renames original to report_locked_YYYY-MM-DD.pdf, unlocked gets report.pdf",
    ),
    (
        "Folder-prefixed output",
        "{parent}_{name}.pdf",
        False,
        "{name}_back.pdf",
        "Great when saving into a single fixed output folder",
    ),
]

_ILLEGAL_WIN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_WIN_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})


def sanitize_filename(name: str, fallback: str = "document") -> str:
    """Make a filename safe for Windows, macOS, and Linux filesystems."""
    cleaned = _ILLEGAL_WIN_CHARS.sub("_", name)
    # Collapse accidental whitespace around edges; strip trailing dots/spaces (invalid on Windows)
    cleaned = cleaned.strip().rstrip(". ")
    if not cleaned:
        return fallback
    stem_upper = Path(cleaned).stem.upper()
    if stem_upper in _RESERVED_WIN_NAMES:
        cleaned = f"_{cleaned}"
    return cleaned


class _SafeFormatDict(dict):
    """Leave unknown {placeholders} literal instead of raising KeyError."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _build_tokens(
    source_path: str,
    index: int = 1,
    now: datetime | None = None,
) -> _SafeFormatDict:
    src = Path(source_path)
    dt = now or datetime.now()
    ext = src.suffix if src.suffix else ".pdf"
    return _SafeFormatDict(
        name=src.stem,
        ext=ext,
        dir=str(src.parent),
        parent=sanitize_filename(src.parent.name or "root", fallback="root"),
        date=dt.strftime("%Y-%m-%d"),
        year=dt.strftime("%Y"),
        month=dt.strftime("%m"),
        day=dt.strftime("%d"),
        time=dt.strftime("%H-%M-%S"),
        index=f"{max(1, index):03d}",
    )


def render_filename_template(
    template: str,
    source_path: str,
    *,
    default_template: str = DEFAULT_OUTPUT_TEMPLATE,
    index: int = 1,
    now: datetime | None = None,
) -> str:
    """
    Render a filename template like '{name}_back.pdf' or '{name}_back'.

    Always guarantees a single '.pdf' (or original extension) without
    double-appending '.pdf.pdf'.
    """
    src = Path(source_path)
    ext = src.suffix if src.suffix else ".pdf"
    raw = (template or "").strip() or default_template
    tokens = _build_tokens(source_path, index=index, now=now)

    try:
        rendered = raw.format_map(tokens)
    except ValueError:
        # Malformed unclosed brace like "{name"
        rendered = raw.replace("{name}", src.stem).replace("{ext}", ext)

    # Strip any accidental directory separators inside a filename template
    rendered = sanitize_filename(rendered, fallback=src.stem)

    # Ensure extension is present exactly once (case-insensitive)
    if not rendered.lower().endswith(ext.lower()):
        rendered = f"{rendered}{ext}"
    # Guard against accidental double extension like report.pdf.pdf
    double_ext = f"{ext}{ext}".lower()
    while rendered.lower().endswith(double_ext):
        rendered = rendered[: -len(ext)]

    return rendered


def resolve_output_dir(
    source_path: str,
    settings: dict,
    *,
    override_dir: str | None = None,
    index: int = 1,
    now: datetime | None = None,
) -> Path:
    """
    Resolve output directory according to settings['mode']:
      - 'same_dir' : source file's folder
      - 'relative' : subfolder relative to source file's folder
      - 'absolute' : fixed custom folder
      - 'template' : configurable path template ({dir}, {parent}, {date}, ...)
      - 'ask'      : uses override_dir if provided, otherwise source file's folder
    """
    if override_dir:
        return Path(override_dir).expanduser()

    src = Path(source_path)
    mode = settings.get("mode", "same_dir")

    if mode == "absolute":
        abs_dir = (settings.get("abs_dir") or "").strip()
        if abs_dir:
            return Path(abs_dir).expanduser()
        return src.parent

    if mode == "relative":
        rel_dir = (settings.get("rel_dir") or "").strip()
        if rel_dir:
            rel_path = Path(rel_dir)
            return rel_path if rel_path.is_absolute() else (src.parent / rel_path)
        return src.parent

    if mode == "template":
        tpl = (settings.get("dir_template") or "").strip() or DEFAULT_DIR_TEMPLATE
        tokens = _build_tokens(source_path, index=index, now=now)
        try:
            rendered = tpl.format_map(tokens)
        except ValueError:
            rendered = tpl.replace("{dir}", str(src.parent))
        p = Path(rendered).expanduser()
        return p if p.is_absolute() else (src.parent / p)

    # 'same_dir' or 'ask' fallback
    return src.parent


def resolve_backup_dir(source_path: str, settings: dict) -> Path:
    """Resolve where the renamed original (backup) PDF should live."""
    src = Path(source_path)
    action = settings.get("original_action", "rename" if settings.get("rename_original", True) else "keep")
    if action != "move_backup":
        return src.parent

    bmode = settings.get("backup_dir_mode", "relative")
    if bmode == "absolute":
        babs = (settings.get("backup_abs_dir") or "").strip()
        if babs:
            return Path(babs).expanduser()
    elif bmode == "relative":
        brel = (settings.get("backup_rel_dir") or "backups").strip()
        if brel:
            p = Path(brel)
            return p if p.is_absolute() else (src.parent / p)
    return src.parent


def compute_output_name(
    source_path: str,
    settings: dict,
    *,
    index: int = 1,
    now: datetime | None = None,
) -> str:
    """Compute final unlocked filename from output_template (with legacy prefix/suffix support)."""
    tpl = settings.get("output_template")
    if tpl is None:
        pfx = settings.get("out_prefix", "")
        sfx = settings.get("out_suffix", "")
        tpl = f"{pfx}{{name}}{sfx}.pdf"
    return render_filename_template(
        tpl,
        source_path,
        default_template=DEFAULT_OUTPUT_TEMPLATE,
        index=index,
        now=now,
    )


def compute_backup_name(
    source_path: str,
    settings: dict,
    *,
    index: int = 1,
    now: datetime | None = None,
) -> str:
    """Compute final backup filename for the renamed original PDF."""
    tpl = settings.get("backup_template")
    if tpl is None:
        pfx = settings.get("orig_prefix", "")
        sfx = settings.get("orig_suffix", "_back") or "_back"
        tpl = f"{pfx}{{name}}{sfx}.pdf"
    return render_filename_template(
        tpl,
        source_path,
        default_template=DEFAULT_BACKUP_TEMPLATE,
        index=index,
        now=now,
    )


def resolve_output_path(
    source_path: str,
    settings: dict,
    *,
    override_dir: str | None = None,
    index: int = 1,
    now: datetime | None = None,
) -> str:
    """Full output path for the unlocked PDF."""
    out_dir = resolve_output_dir(source_path, settings, override_dir=override_dir, index=index, now=now)
    return str(out_dir / compute_output_name(source_path, settings, index=index, now=now))


def resolve_backup_path(
    source_path: str,
    settings: dict,
    *,
    index: int = 1,
    now: datetime | None = None,
) -> str:
    """Full backup path for the original PDF when renamed or moved."""
    bdir = resolve_backup_dir(source_path, settings)
    return str(bdir / compute_backup_name(source_path, settings, index=index, now=now))


def deduplicate_path(target: Path, ignore: Path | None = None) -> Path:
    """
    If target exists (and isn't equal to `ignore`), append ' (1)', ' (2)', etc.
    """
    candidate = target
    n = 1
    while candidate.exists() and (ignore is None or _norm_path(candidate) != _norm_path(ignore)):
        candidate = target.parent / f"{target.stem} ({n}){target.suffix}"
        n += 1
    return candidate


def _norm_path(p: Path) -> str:
    try:
        return str(p.resolve(strict=False)).lower()
    except OSError:
        return str(p).lower()


def paths_equal(a: str | Path, b: str | Path) -> bool:
    return _norm_path(Path(a)) == _norm_path(Path(b))


@dataclass(frozen=True)
class NamingPreview:
    source_name: str
    output_path: str
    output_name: str
    backup_path: str | None
    backup_name: str | None
    original_action: str
    warning: str = ""


def preview_plan(
    sample_source: str,
    settings: dict,
    *,
    override_dir: str | None = None,
    index: int = 1,
    now: datetime | None = None,
) -> NamingPreview:
    """Produce a human-friendly preview and detect naming collisions."""
    src = Path(sample_source)
    action = settings.get(
        "original_action",
        "rename" if settings.get("rename_original", True) else "keep",
    )
    out_path = resolve_output_path(sample_source, settings, override_dir=override_dir, index=index, now=now)
    out_name = Path(out_path).name

    backup_path: str | None = None
    backup_name: str | None = None
    warning = ""

    if action in ("rename", "move_backup"):
        backup_path = resolve_backup_path(sample_source, settings, index=index, now=now)
        backup_name = Path(backup_path).name
        if paths_equal(backup_path, src):
            warning = "Source rename matches the original filename — original won't be renamed."
        elif paths_equal(backup_path, out_path):
            warning = "Source backup and unlocked output have the same path — backup will be auto-numbered."
    elif action == "keep":
        if paths_equal(out_path, src):
            policy = settings.get("conflict_policy", "auto_number")
            if policy == "overwrite":
                warning = "Unlocked file will overwrite the original PDF in place."
            elif policy == "skip":
                warning = "Same path as original with Skip policy — files will be skipped unless renamed."
            else:
                warning = "Same path as original — unlocked copy will be saved as (1) unless rename is enabled."
    elif action == "recycle":
        warning = "Original locked PDF will be moved to the Recycle Bin after verified unlock."

    if settings.get("mode") == "absolute" and not (settings.get("abs_dir") or "").strip():
        warning = "Fixed output folder is empty — select a folder or files save beside the original."

    return NamingPreview(
        source_name=src.name,
        output_path=out_path,
        output_name=out_name,
        backup_path=backup_path,
        backup_name=backup_name,
        original_action=action,
        warning=warning,
    )
