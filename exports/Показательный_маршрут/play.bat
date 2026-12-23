@echo off
cd /d "%~dp0"
"C:\Python315\python.exe" "C:\Users\qwqae\Work\GD\player.py" "%~dp0route.yaml" --camera 0
if errorlevel 1 pause
