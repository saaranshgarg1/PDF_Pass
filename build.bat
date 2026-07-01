@echo off
setlocal

echo ============================================
echo  PDF Pass -- Build Script (uv + PyInstaller)
echo ============================================
echo.

where uv >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo ERROR: uv not found. Install from https://docs.astral.sh/uv/
    pause
    exit /b 1
)

echo [1/3] Syncing dependencies with uv...
uv sync --group dev
if %ERRORLEVEL% neq 0 ( echo FAILED & pause & exit /b 1 )

echo.
echo [2/3] Running PyInstaller...
uv run pyinstaller PDF_Pass.spec --clean --noconfirm
if %ERRORLEVEL% neq 0 ( echo FAILED & pause & exit /b 1 )

echo.
echo [3/3] Done.
echo Output: dist\PDFPass.exe
echo.
pause
