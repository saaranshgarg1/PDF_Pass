"""
Password list cleanup and smart candidate generation utilities.

Designed for legitimate real-world PDF recovery: bank statements, tax docs,
credit-card bills (DOB formats like DDMMYYYY, NAME+DDMM, PIN ranges, case variants).
"""

from __future__ import annotations

import itertools
import re
from datetime import date, timedelta

DATE_FORMATS: list[tuple[str, str, str]] = [
    ("DDMMYYYY", "%d%m%Y", "e.g. 15081995 (most bank statements)"),
    ("DDMMYY", "%d%m%y", "e.g. 150895"),
    ("DDMM", "%d%m", "e.g. 1508 (common with 4-letter name prefix)"),
    ("MMDDYYYY", "%m%d%Y", "e.g. 08151995 (US format)"),
    ("YYYYMMDD", "%Y%m%d", "e.g. 19950815 (ISO compact)"),
    ("DD-MM-YYYY", "%d-%m-%Y", "e.g. 15-08-1995"),
    ("DD/MM/YYYY", "%d/%m/%Y", "e.g. 15/08/1995"),
    ("DDMonYYYY", "%d%b%Y", "e.g. 15Aug1995"),
    ("DDMONYYYY", "__DDMONYYYY__", "e.g. 15AUG1995"),
]

_RANGE_RE = re.compile(r"\{(\d+)-(\d+)\}")


def deduplicate_passwords(passwords: list[str], *, preserve_order: bool = True) -> list[str]:
    """Remove blank lines and duplicates from a password list."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in passwords:
        p = raw.strip()
        if not p or p in seen:
            continue
        seen.add(p)
        out.append(p)
    if not preserve_order:
        out.sort()
    return out


def clean_password_text(
    text: str,
    *,
    dedupe: bool = True,
    sort_mode: str = "none",  # 'none' | 'alpha' | 'length'
) -> tuple[str, int, int]:
    """
    Clean raw multiline password text.
    Returns (cleaned_text, original_nonempty_count, final_count).
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    original = len(lines)
    if dedupe:
        lines = deduplicate_passwords(lines, preserve_order=True)
    if sort_mode == "alpha":
        lines.sort(key=lambda s: s.lower())
    elif sort_mode == "length":
        lines.sort(key=lambda s: (len(s), s.lower()))
    return ("\n".join(lines), original, len(lines))


def generate_pins(
    start: int,
    end: int,
    *,
    width: int = 4,
    prefix: str = "",
    suffix: str = "",
    limit: int = 100_000,
) -> list[str]:
    """Generate zero-padded numeric PINs / sequences between start and end inclusive."""
    lo, hi = (start, end) if start <= end else (end, start)
    w = max(1, min(12, width))
    out: list[str] = []
    for n in range(lo, hi + 1):
        if len(out) >= limit:
            break
        out.append(f"{prefix}{n:0{w}d}{suffix}")
    return out


def _format_date(d: date, fmt_code: str) -> str:
    if fmt_code == "__DDMONYYYY__":
        return d.strftime("%d%b%Y").upper()
    return d.strftime(fmt_code)


def generate_dates(
    start_date: date,
    end_date: date,
    *,
    fmt_key: str = "DDMMYYYY",
    prefix: str = "",
    suffix: str = "",
    limit: int = 100_000,
) -> list[str]:
    """Generate formatted dates between start_date and end_date inclusive."""
    fmt_map = {k: code for k, code, _ in DATE_FORMATS}
    code = fmt_map.get(fmt_key, fmt_key)
    lo, hi = (start_date, end_date) if start_date <= end_date else (end_date, start_date)

    seen: set[str] = set()
    out: list[str] = []
    cur = lo
    one_day = timedelta(days=1)
    while cur <= hi and len(out) < limit:
        val = f"{prefix}{_format_date(cur, code)}{suffix}"
        if val not in seen:
            seen.add(val)
            out.append(val)
        cur += one_day
    return out


def generate_case_variants(words: list[str], *, limit: int = 50_000) -> list[str]:
    """Produce lower, UPPER, Title, and original forms for each word."""
    seen: set[str] = set()
    out: list[str] = []
    for w in words:
        s = w.strip()
        if not s:
            continue
        for variant in (s, s.lower(), s.upper(), s.title()):
            if variant not in seen:
                seen.add(variant)
                out.append(variant)
                if len(out) >= limit:
                    return out
    return out


def expand_numeric_pattern(pattern: str, *, limit: int = 100_000) -> list[str]:
    """
    Expand ranges inside a pattern like 'RAHU{01-31}{01-12}' or 'INV_{000-999}'.
    Preserves zero-padding width from the start token.
    """
    matches = list(_RANGE_RE.finditer(pattern))
    if not matches:
        return [pattern] if pattern else []

    parts: list[str] = []
    ranges: list[list[str]] = []
    last = 0
    for m in matches:
        parts.append(pattern[last:m.start()])
        s_str, e_str = m.group(1), m.group(2)
        width = len(s_str) if s_str.startswith("0") and len(s_str) > 1 else 0
        lo, hi = int(s_str), int(e_str)
        if lo > hi:
            lo, hi = hi, lo
        vals = [f"{n:0{width}d}" if width else str(n) for n in range(lo, hi + 1)]
        ranges.append(vals)
        last = m.end()
    parts.append(pattern[last:])

    out: list[str] = []
    for combo in itertools.product(*ranges):
        if len(out) >= limit:
            break
        pieces = []
        for idx, val in enumerate(combo):
            pieces.append(parts[idx])
            pieces.append(val)
        pieces.append(parts[-1])
        out.append("".join(pieces))
    return out
