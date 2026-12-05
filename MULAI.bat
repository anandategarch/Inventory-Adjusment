@echo off
setlocal EnableExtensions
chcp 65001 >nul

REM ============================================================
REM  INVENTORY ADJUSEMENT TOOLS - UNIFIED UI (4 tab)
REM  Membuka UI langsung TANPA jendela CMD (pythonw).
REM  Fallback ke python (dengan console) bila pythonw tidak ada.
REM ============================================================

set "APP_DIR=%~dp02. Import IA"
set "PYW="

REM 1) Cari pythonw.exe (UI windowless - tanpa jendela CMD)
where pythonw.exe >nul 2>nul && set "PYW=pythonw.exe"

REM 2) Kalau belum ketemu, cari di folder python.exe yang sama
if not defined PYW (
    for /f "delims=" %%I in ('where python.exe 2^>nul') do (
        if not defined PYW if exist "%%~dpIpythonw.exe" set "PYW=%%~dpIpythonw.exe"
    )
)

if defined PYW (
    start "" "%PYW%" "%APP_DIR%\ui_app.py"
    goto :done
)

REM 3) Fallback: python.exe (jendela console tetap terbuka)
where python.exe >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python tidak ditemukan.
    echo Install Python 3.10+ dari https://www.python.org/downloads/
    echo lalu jalankan SETUP.bat sekali, dan buka MULAI.bat lagi.
    pause
    exit /b 1
)
start "" python.exe "%APP_DIR%\ui_app.py"

:done
endlocal
exit /b 0
