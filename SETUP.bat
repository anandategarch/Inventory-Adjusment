@echo off
setlocal
chcp 65001 >nul
title Inventory Adjusment Tools - SETUP
color 0B
cls
echo ============================================================
echo   SETUP - Install Dependencies (sekali saja)
echo ============================================================
echo.
echo  Menginstall dependencies untuk semua tool:
echo    - selenium        (Tool 1, 2, 3 - Accurate Online automation)
echo    - openpyxl, xlrd  (Tool 2 - Excel handling)
echo.
echo  Tekan ENTER untuk mulai install...
pause >nul

echo.
echo [1/2] Install Python packages...
python -m pip install --upgrade pip
python -m pip install selenium openpyxl xlrd
if errorlevel 1 (
    echo [ERROR] Gagal install Python packages. Cek instalasi Python Anda.
    pause
    exit /b 1
)

echo.
echo [2/2] Selesai!
echo  Sekarang jalankan MULAI.bat untuk membuka UI.
echo.
pause
endlocal
