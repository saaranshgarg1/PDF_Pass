# PDF Pass v2.0

**Commercial Bulk PDF Password Studio for Windows.**  
Unlock password-protected PDFs in bulk with flexible output paths, configurable post-conversion renaming, a smart password candidate generator, hot folder automation, PDF encryption/inspection tools, and full audit history.

## Key Features

- **Native Windows 11 Look & Feel** — Fluent-inspired sidebar shell, automatic Windows Dark/Light theme sync, Win11 DWM dark title bar & rounded corners, crisp DPI scaling, embedded `.ico` & Windows version metadata, Explorer right-click `"Unlock with PDF Pass"` integration, system tray mode, and Start-with-Windows option.
- **Flexible Output Locations** — Save unlocked PDFs to:
  - Same folder as the source PDF
  - Subfolder relative to the source PDF (e.g. `unlocked`)
  - Fixed custom directory
  - Configurable path templates (`{dir}`, `{parent}`, `{date}`, `{year}`, `{month}`, `{name}`)
  - Ask-every-time folder picker
- **Configurable Post-Conversion Renaming** — By default renames the locked source file to `{name}_back.pdf` and saves the unlocked result as `{name}.pdf`. Fully customizable with template tokens (`{name}`, `{date}`, `{time}`, `{parent}`, `{index}`, `{year}`, `{month}`), presets, move-to-backup-folder, keep-original, or move-to-Recycle-Bin options, with live path preview.
- **Safe Atomic Processing & Undo** — Decrypts to a temp file, verifies page count & unencrypted state before touching the original, rolls back automatically on error, and supports one-click **Undo** from both the Unlock Studio and History log.
- **Multi-Threaded Engine & Smart Cache** — Parallel worker threads with Pause/Resume/Stop, live attempts/sec telemetry, automatic stripping of owner-only print/copy restrictions, and smart recently-cracked password hit prioritization.
- **Password Vault & Smart Generator** — Manage a reusable `.txt` password vault, deduplicate/sort, add case variants, and generate DOB/date ranges (`DDMMYYYY`, `DDMM`, etc.), numeric PIN ranges, or custom `{01-31}` patterns.
- **Hot Folder Monitor** — Watch a directory (optionally recursively) with write-stability checks and desktop notifications to auto-unlock PDFs the moment they land.
- **PDF Tools** — Built-in **Security Inspector** (encryption algorithm, PDF version, permissions matrix, metadata) and **Protect / Encrypt PDF** (AES-256 / AES-128 with granular permission flags).
- **History & Settings Portability** — Searchable conversion log with CSV/JSON export (passwords redacted by default) and JSON settings import/export.

## Run from Source

```bash
uv sync
uv run python main.py
```

## Build Windows Standalone EXE

```bat
build.bat
```

Output: `dist\PDFPass.exe` (with icon and Windows version info embedded).

## License

MIT
