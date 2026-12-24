@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
py -3.13 -S -B -X utf8 "%~dp0pc\voice.py" --f8 --insert
if errorlevel 1 pause
endlocal
