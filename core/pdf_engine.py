"""
Core PDF inspection, decryption, atomic rename/save, rollback/undo,
and encryption engine powered by pikepdf (QPDF).
"""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pikepdf

from core.naming import (
    compute_backup_name,
    compute_output_name,
    deduplicate_path,
    paths_equal,
    resolve_backup_dir,
    resolve_backup_path,
    resolve_output_dir,
    resolve_output_path,
)
from core.win_integration import send_to_recycle_bin

# Re-export path helpers for compatibility
__all__ = [
    "PDFInfo",
    "UnlockSaveResult",
    "inspect_pdf",
    "is_encrypted",
    "check_pdf_status",
    "try_password",
    "remove_password",
    "save_unlocked",
    "save_unlocked_detail",
    "rename_and_save",
    "undo_unlock",
    "encrypt_pdf",
    "resolve_output_dir",
    "compute_output_name",
    "compute_backup_name",
    "resolve_output_path",
    "resolve_backup_path",
    "format_size",
]


def format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    val = float(num_bytes)
    for unit in ("KB", "MB", "GB"):
        val /= 1024.0
        if val < 1024.0 or unit == "GB":
            return f"{val:.1f} {unit}"
    return f"{num_bytes} B"


def _encryption_label_from_pdf(pdf: pikepdf.Pdf) -> str:
    if not pdf.is_encrypted:
        return "None"
    try:
        enc = pdf.encryption
        R = int(getattr(enc, "R", 0) or 0)
        if R >= 5:
            return "AES-256"
        if R == 4:
            if getattr(enc, "aes", False):
                return "AES-128"
            return "RC4-128"
        if R == 3:
            return "RC4-128"
        if R == 2:
            return "RC4-40"
        return f"Encrypted (R{R})" if R else "Encrypted"
    except Exception:
        return "Encrypted"


def _probe_locked_encryption_label(pdf_path: str) -> str:
    """Best-effort sniff of /V and /R inside the /Encrypt dict of a locked PDF."""
    try:
        raw = Path(pdf_path).read_bytes()
        # Check last 64KB + first 64KB where trailer/encrypt dict commonly reside
        sample = raw[-65536:] + b"\n" + raw[:65536]
        if b"/AESV3" in sample or b"/V 5" in sample:
            return "AES-256"
        if b"/AESV2" in sample:
            return "AES-128"
        if b"/V 4" in sample:
            return "AES/RC4-128"
        if b"/V 2" in sample:
            return "RC4-128"
        if b"/V 1" in sample:
            return "RC4-40"
    except OSError:
        pass
    return "Encrypted"


@dataclass
class PDFInfo:
    path: str
    size_bytes: int = 0
    page_count: int | None = None
    pdf_version: str = ""
    is_encrypted: bool = False
    needs_user_password: bool = False
    has_owner_restrictions: bool = False
    encryption_label: str = "Unknown"
    permissions: dict[str, bool] = field(default_factory=dict)
    title: str = ""
    author: str = ""
    creator: str = ""
    producer: str = ""
    error: str = ""


def _read_permissions(pdf: pikepdf.Pdf) -> dict[str, bool]:
    try:
        allow = pdf.allow
        return {
            "Print (High-Res)": bool(allow.print_highres),
            "Print (Low-Res)": bool(allow.print_lowres),
            "Copy / Extract": bool(allow.extract),
            "Accessibility": bool(allow.accessibility),
            "Modify Content": bool(allow.modify_other),
            "Annotate / Comment": bool(allow.modify_annotation),
            "Fill Forms": bool(allow.modify_form),
            "Assemble Pages": bool(allow.modify_assembly),
        }
    except Exception:
        return {}


def _meta_str(pdf: pikepdf.Pdf, key: str) -> str:
    try:
        docinfo = pdf.docinfo
        if docinfo and key in docinfo:
            return str(docinfo[key]).strip()
    except Exception:
        pass
    return ""


def inspect_pdf(pdf_path: str, password: str = "") -> PDFInfo:
    """Inspect a PDF's encryption, permissions, pages, and metadata."""
    p = Path(pdf_path)
    info = PDFInfo(path=pdf_path)
    try:
        info.size_bytes = p.stat().st_size
    except OSError as exc:
        info.error = str(exc)
        return info

    try:
        with pikepdf.open(pdf_path, password=password) as pdf:
            info.pdf_version = str(pdf.pdf_version)
            info.page_count = len(pdf.pages)
            info.is_encrypted = bool(pdf.is_encrypted)
            info.encryption_label = _encryption_label_from_pdf(pdf)
            info.permissions = _read_permissions(pdf)
            if pdf.is_encrypted and not password:
                info.has_owner_restrictions = any(
                    not allowed for allowed in info.permissions.values()
                ) or True
            info.title = _meta_str(pdf, "/Title")
            info.author = _meta_str(pdf, "/Author")
            info.creator = _meta_str(pdf, "/Creator")
            info.producer = _meta_str(pdf, "/Producer")
            return info
    except pikepdf.PasswordError:
        info.is_encrypted = True
        info.needs_user_password = True
        info.encryption_label = _probe_locked_encryption_label(pdf_path)
        return info
    except Exception as exc:
        info.error = str(exc) or exc.__class__.__name__
        return info


def check_pdf_status(pdf_path: str) -> tuple[str, str, str]:
    """
    Classify a PDF without passwords.
    Returns (kind, encryption_label, error_message) where kind is one of:
      'locked'           - requires a user password to open
      'owner_restricted' - opens without user password, but encrypted with owner restrictions
      'open'             - unencrypted
      'error'            - unreadable / corrupt / missing
    """
    try:
        with pikepdf.open(pdf_path) as pdf:
            if pdf.is_encrypted:
                return ("owner_restricted", _encryption_label_from_pdf(pdf), "")
            return ("open", "None", "")
    except pikepdf.PasswordError:
        return ("locked", _probe_locked_encryption_label(pdf_path), "")
    except Exception as exc:
        return ("error", "Unknown", str(exc) or exc.__class__.__name__)


def is_encrypted(pdf_path: str) -> bool:
    """Return True if pdf_path requires a user password to open. Raises on unreadable file."""
    try:
        with pikepdf.open(pdf_path):
            return False
    except pikepdf.PasswordError:
        return True


def try_password(pdf_path: str, password: str) -> bool:
    """Return True if `password` opens `pdf_path`."""
    try:
        with pikepdf.open(pdf_path, password=password):
            return True
    except pikepdf.PasswordError:
        return False
    except Exception:
        return False


def _write_verified_temp(
    source_path: str,
    password: str,
    dest_dir: Path,
    *,
    verify: bool = True,
) -> Path:
    """Decrypt source_path to a temporary file inside dest_dir and optionally verify it."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pdfpass_", suffix=".tmp.pdf", dir=str(dest_dir))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with pikepdf.open(source_path, password=password) as pdf:
            expected_pages = len(pdf.pages)
            pdf.save(str(tmp_path))

        if verify:
            with pikepdf.open(str(tmp_path)) as check:
                if check.is_encrypted:
                    raise RuntimeError("Verification failed: output PDF is still encrypted.")
                if len(check.pages) != expected_pages:
                    raise RuntimeError(
                        f"Verification failed: page count mismatch ({len(check.pages)} != {expected_pages})."
                    )
        return tmp_path
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _move_file(src: Path, dst: Path) -> None:
    """Move src -> dst safely even across different drives/filesystems."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        src.replace(dst)
    except OSError:
        shutil.copy2(str(src), str(dst))
        src.unlink()


def remove_password(
    pdf_path: str,
    password: str,
    output_path: str,
    *,
    verify: bool = True,
    preserve_timestamps: bool = False,
) -> None:
    """
    Save an unencrypted copy of pdf_path to output_path safely using an atomic temp file.
    Works even when output_path == pdf_path (safe in-place overwrite).
    """
    src = Path(pdf_path)
    dst = Path(output_path)
    stat_before = src.stat() if preserve_timestamps and src.exists() else None

    tmp = _write_verified_temp(str(src), password, dst.parent, verify=verify)
    try:
        _move_file(tmp, dst)
        if stat_before is not None:
            os.utime(dst, (stat_before.st_atime, stat_before.st_mtime))
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


@dataclass(frozen=True)
class UnlockSaveResult:
    source_path: str
    output_path: str
    backup_path: str | None
    action: str          # 'saved' | 'overwritten' | 'skipped'
    verified: bool


def rename_and_save(
    source_path: str,
    password: str,
    output_path: str,
    rename_original: bool = True,
    original_prefix: str = "",
    original_suffix: str = "_back",
    *,
    backup_template: str | None = None,
    backup_dir: Path | None = None,
    conflict_policy: str = "auto_number",
    verify: bool = True,
    preserve_timestamps: bool = False,
) -> str:
    """
    Backward-compatible helper that atomically decrypts and optionally renames the original.
    Returns final path of the renamed original (or source_path if untouched).
    """
    settings = {
        "original_action": "move_backup" if (rename_original and backup_dir is not None) else (
            "rename" if rename_original else "keep"
        ),
        "rename_original": rename_original,
        "backup_template": backup_template or f"{original_prefix}{{name}}{original_suffix or '_back'}.pdf",
        "backup_dir_mode": "absolute" if backup_dir is not None else "relative",
        "backup_abs_dir": str(backup_dir) if backup_dir is not None else "",
        "conflict_policy": conflict_policy,
        "verify_output": verify,
        "preserve_timestamps": preserve_timestamps,
    }
    res = _save_with_explicit_output(source_path, password, Path(output_path), settings)
    return res.backup_path or source_path


def _save_with_explicit_output(
    source_path: str,
    password: str,
    target_out: Path,
    settings: dict,
    *,
    index: int = 1,
    now: datetime | None = None,
) -> UnlockSaveResult:
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"Source file not found: {source_path}")

    action = settings.get(
        "original_action",
        "rename" if settings.get("rename_original", True) else "keep",
    )
    policy = settings.get("conflict_policy", "auto_number")
    verify = bool(settings.get("verify_output", True))
    preserve_ts = bool(settings.get("preserve_timestamps", False))
    stat_before = src.stat() if preserve_ts else None

    out_dir = target_out.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    # Will source still occupy its path when we place target_out?
    source_vacates = action in ("rename", "move_backup", "recycle")
    same_as_source = paths_equal(target_out, src)

    # Determine final output path according to conflict policy
    final_out = target_out
    existed_before = final_out.exists() and not (same_as_source and source_vacates)
    if existed_before:
        if policy == "skip":
            return UnlockSaveResult(
                source_path=source_path,
                output_path=str(final_out),
                backup_path=None,
                action="skipped",
                verified=False,
            )
        if policy == "auto_number":
            final_out = deduplicate_path(target_out)
        # else 'overwrite' -> keep final_out

    # Step 1: Decrypt & verify into a temp file BEFORE touching the original PDF
    tmp_file = _write_verified_temp(str(src), password, out_dir, verify=verify)

    backup_final: Path | None = None
    moved_source = False
    try:
        # Step 2: Handle the original file
        if action in ("rename", "move_backup"):
            bdir = resolve_backup_dir(source_path, settings) if action == "move_backup" else src.parent
            bdir.mkdir(parents=True, exist_ok=True)
            desired_backup = bdir / compute_backup_name(source_path, settings, index=index, now=now)
            # Never overwrite an existing backup or collide with final_out
            candidate = deduplicate_path(desired_backup, ignore=src)
            if paths_equal(candidate, final_out) and not paths_equal(candidate, src):
                candidate = deduplicate_path(
                    candidate.parent / f"{candidate.stem}_orig{candidate.suffix}",
                    ignore=src,
                )
            if not paths_equal(candidate, src):
                _move_file(src, candidate)
                moved_source = True
            backup_final = candidate
        elif action == "recycle":
            send_to_recycle_bin(str(src))
            backup_final = None

        # If source was renamed to the exact same path as final_out (edge case), auto-number final_out
        if backup_final is not None and paths_equal(final_out, backup_final):
            final_out = deduplicate_path(final_out)

        # Step 3: Place decrypted temp file into final_out
        _move_file(tmp_file, final_out)

        if stat_before is not None:
            try:
                os.utime(final_out, (stat_before.st_atime, stat_before.st_mtime))
            except OSError:
                pass

        result_action = "overwritten" if (existed_before and policy == "overwrite") else "saved"
        return UnlockSaveResult(
            source_path=source_path,
            output_path=str(final_out),
            backup_path=str(backup_final) if backup_final else None,
            action=result_action,
            verified=verify,
        )
    except Exception:
        # Clean up temp file
        tmp_file.unlink(missing_ok=True)
        # Roll back renamed original if we moved it and src is now missing
        if moved_source and backup_final is not None and backup_final.exists() and not src.exists():
            try:
                _move_file(backup_final, src)
            except Exception:
                pass
        raise


def save_unlocked_detail(
    source_path: str,
    password: str,
    settings: dict,
    *,
    override_dir: str | None = None,
    index: int = 1,
    now: datetime | None = None,
) -> UnlockSaveResult:
    """
    Decrypt source_path according to `settings`, handling templates, backup renaming,
    verification, conflict policy, and rollback on failure.
    """
    target_out = Path(
        resolve_output_path(source_path, settings, override_dir=override_dir, index=index, now=now)
    )
    return _save_with_explicit_output(source_path, password, target_out, settings, index=index, now=now)


def save_unlocked(
    source_path: str,
    password: str,
    settings: dict,
    *,
    override_dir: str | None = None,
    index: int = 1,
) -> str:
    """Convenience wrapper returning the saved unlocked file path."""
    return save_unlocked_detail(
        source_path, password, settings, override_dir=override_dir, index=index
    ).output_path


def undo_unlock(output_path: str, backup_path: str | None, original_path: str) -> tuple[bool, str]:
    """
    Revert an unlock operation when a backup file exists:
    removes the unlocked output copy and restores backup_path -> original_path.
    """
    if not backup_path:
        return False, "No backup file recorded for this item."
    bkp = Path(backup_path)
    orig = Path(original_path)
    out = Path(output_path) if output_path else None

    if not bkp.exists():
        return False, f"Backup file no longer exists: {bkp.name}"

    try:
        if out and out.exists() and not paths_equal(out, bkp):
            out.unlink()
        if not paths_equal(bkp, orig):
            if orig.exists():
                return False, f"Cannot restore: {orig.name} already exists."
            _move_file(bkp, orig)
        return True, f"Restored {orig.name} from {bkp.name}."
    except Exception as exc:
        return False, f"Undo failed: {exc}"


def encrypt_pdf(
    source_path: str,
    output_path: str,
    user_password: str,
    *,
    owner_password: str = "",
    existing_password: str = "",
    aes_256: bool = True,
    allow_print: bool = True,
    allow_copy: bool = True,
    allow_modify: bool = True,
    allow_annotate: bool = True,
) -> str:
    """
    Protect a PDF with AES-256 (R=6) or AES-128 (R=4) encryption and permission flags.
    Uses atomic temp write so output_path may safely equal source_path.
    """
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pdfpass_enc_", suffix=".tmp.pdf", dir=str(dst.parent))
    os.close(fd)
    tmp = Path(tmp_name)

    effective_owner = owner_password or user_password
    perms = pikepdf.Permissions(
        accessibility=True,
        extract=allow_copy,
        modify_annotation=allow_annotate,
        modify_assembly=allow_modify,
        modify_form=allow_modify or allow_annotate,
        modify_other=allow_modify,
        print_highres=allow_print,
        print_lowres=allow_print,
    )
    encryption = pikepdf.Encryption(
        user=user_password,
        owner=effective_owner,
        R=6 if aes_256 else 4,
        allow=perms,
    )
    try:
        with pikepdf.open(source_path, password=existing_password) as pdf:
            pdf.save(str(tmp), encryption=encryption)
        _move_file(tmp, dst)
        return str(dst)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
