@echo off
chcp 65001 >nul
title MJ Phone Mic - EXE yig'ish
cd /d "%~dp0"

set "VENV_PY=%~dp0.venv\Scripts\python.exe"

echo [1/5] Virtual muhit (.venv) tekshirilmoqda...
if not exist "%VENV_PY%" (
    python -m venv .venv
    if errorlevel 1 goto :error
)

echo [2/5] Kutubxonalar o'rnatilmoqda (requirements-app.txt)...
"%VENV_PY%" -m pip install -r requirements-app.txt
if errorlevel 1 goto :error

echo [3/5] Eski build/dist fayllar tozalanmoqda...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist MJ_Phone_Mic.spec del /q MJ_Phone_Mic.spec

echo [4/5] MJ_Phone_Mic.exe yig'ilmoqda...
if exist logo.ico (
    "%VENV_PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --icon=logo.ico --name "MJ_Phone_Mic" --collect-all _sounddevice_data mic_receiver.py
) else (
    "%VENV_PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name "MJ_Phone_Mic" --collect-all _sounddevice_data mic_receiver.py
)
if errorlevel 1 goto :error

echo [5/5] Tayyor!
echo Fayl joylashuvi: %cd%\dist\MJ_Phone_Mic.exe
pause
exit /b 0

:error
echo.
echo XATOLIK: EXE yig'ishda muammo yuz berdi! Yuqoridagi xabarni tekshiring.
pause
exit /b 1
