# PDF Pass

**Bulk PDF password unlocker for Windows.**  
Given a list of passwords, PDF Pass bruteforces them against one or many PDFs, shows which password cracked each file, and saves unlocked copies — all through a clean wizard interface.

---

## Features

- **Batch processing** — drag-and-drop a folder of hundreds of PDFs
- **Wordlist support** — paste passwords directly or load any `.txt` wordlist file
- **Live progress** — per-file attempt counter + color-coded activity log
- **One-click unlock** — remove password and save clean copy without re-entering anything
- **Persistent state** — password list and output folder remembered between sessions
- **Wide PDF compatibility** — all encryption types supported via QPDF:

| Encryption | PDF Version |
|---|---|
| RC4 40-bit | PDF 1.1 – 1.3 |
| RC4 128-bit | PDF 1.4 |
| AES 128-bit | PDF 1.5 – 1.6 |
| AES 256-bit | PDF 1.7 / PDF 2.0 |

---

## Download

Grab the latest `PDFPass.exe` from the [Releases](../../releases/latest) page.  
Double-click to run — no installation, no runtime required.

---

## Usage

PDF Pass is a 4-step wizard:

### Step 1 — Add PDF Files

- Drag and drop `.pdf` files directly onto the list, **or**
- Click **Add Files…** to browse for individual files, **or**
- Click **Add Folder…** to recursively add every PDF inside a folder

Duplicate files are ignored automatically.

### Step 2 — Password List

- Type passwords directly into the text area (one per line), **or**
- Click **Load from .txt File…** to import a wordlist

Your password list is saved automatically and pre-filled on the next run.

### Step 3 — Processing

Click **Next** to start. The wizard shows:

- Overall progress bar (N / M PDFs done)
- Per-file attempt counter (which password number is being tried)
- Live activity log with color-coded results:
  - `[CRACKED]` — password found
  - `[FAILED]` — no matching password in list
  - `[OPEN]` — PDF had no password
  - `[ERROR]` — file could not be read

You can cancel at any time by clicking **Back**.

### Step 4 — Results

A table lists every PDF with its status and the cracked password (if found).

- **Output folder** is shown at the top and remembered between runs
- Click **Change…** to pick a different output folder
- Click **Remove Password** on any cracked row to save an unlocked copy instantly (no dialog)
- Click **Save All Cracked PDFs** to unlock everything in one shot

Unlocked files are saved as `<original_name>_unlocked.pdf` in the output folder.

---

## Running from Source

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```bash
git clone https://github.com/<you>/<repo>.git
cd PDF_Pass

# Install dependencies
uv sync

# Run
uv run python main.py
```

### Linux — missing Qt libraries

If the app fails to start on Linux, install the required system packages:

```bash
# Ubuntu / Debian
sudo apt install libgl1 libegl1 libxcb-cursor0 libxcb-xinerama0

# Fedora
sudo dnf install mesa-libGL libxcb

# Arch
sudo pacman -S mesa libxcb
```

---

## Building the Windows EXE

### Option A — GitHub Actions (recommended)

Push to `main`. The workflow builds on a `windows-latest` runner and publishes a new release automatically. Download `PDFPass.exe` from the [Releases](../../releases/latest) page.

### Option B — Build locally on Windows

Requires [uv](https://docs.astral.sh/uv/) installed.

```bat
build.bat
```

Output: `dist\PDFPass.exe` — single standalone executable, ~60–80 MB.

---

## Project Structure

```
PDF_Pass/
├── main.py                    Entry point — app init, light palette
├── pyproject.toml             uv dependency manifest
├── PDF_Pass.spec              PyInstaller one-file build spec
├── build.bat                  Windows build helper script
│
├── core/
│   ├── pdf_engine.py          PDF operations (pikepdf): is_encrypted, try_password, remove_password
│   ├── worker.py              BruteforceWorker (QThread) — non-blocking password testing
│   └── config.py              QSettings helpers — persist passwords + output folder
│
├── wizard/
│   ├── main_wizard.py         PDFPassWizard (QWizard) — shared state: pdf_paths, passwords, results
│   ├── page_welcome.py        Page 0: branding and feature overview
│   ├── page_add_pdfs.py       Page 1: drag-drop PDF list with PDFListWidget
│   ├── page_passwords.py      Page 2: password text editor + wordlist loader
│   ├── page_process.py        Page 3: live bruteforce with progress bars and log
│   └── page_results.py        Page 4: results table with inline unlock buttons
│
├── ui/
│   └── styles.py              QSS stylesheet — explicit light theme, immune to system dark mode
│
└── .github/
    └── workflows/
        └── build.yml          CI: build on Windows → publish GitHub Release
```

---

## Tech Stack

| Component | Library | Why |
|---|---|---|
| UI framework | [PySide6](https://doc.qt.io/qtforpython/) | `QWizard` built-in, native Windows look, `QThread` for non-blocking work |
| PDF engine | [pikepdf](https://pikepdf.readthedocs.io/) | QPDF backend — broadest encryption support of any Python PDF library |
| Packaging | [PyInstaller](https://pyinstaller.org/) | Produces a true single-file `.exe`, no runtime needed |
| Dep management | [uv](https://docs.astral.sh/uv/) | Fast, lockfile-based, works in CI |

---

## Limitations

- Speed is bounded by `pikepdf.open()` overhead per attempt (~1,000–5,000 attempts/sec depending on PDF size and encryption type). AES-256 PDFs are slower than RC4.
- No GPU acceleration or distributed cracking — this is a single-machine tool.
- Only tests the **user password** (required to open the file). Owner-password-only PDFs (open without password, but printing/copying restricted) are reported as "Not Encrypted".

---

## License

MIT
