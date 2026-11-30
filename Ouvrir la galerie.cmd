@echo off
cd /d "%~dp0"
python "%~dp0Galerie.py"
if errorlevel 1 pause
