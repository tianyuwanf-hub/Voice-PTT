@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
py -3.13 -S -B -X utf8 "%~dp0pc\voice.py" --check
if errorlevel 1 goto bye
py -3.13 -S -B -X utf8 "%~dp0tools\flash.py"
if errorlevel 1 goto bye
py -3.13 -S -B -X utf8 -m unittest discover -s "%~dp0tests" -p "test_*.py" -v
:bye
pause
endlocal
