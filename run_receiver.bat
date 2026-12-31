@echo off
title MJ Phone Mic Receiver
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" mic_receiver.py
) else (
    echo .venv topilmadi, umumiy Python ishlatilmoqda. Avval build_exe.bat ni ishga tushiring.
    python mic_receiver.py
)
pause
