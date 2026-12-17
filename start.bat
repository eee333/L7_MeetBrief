@echo off
cd /d "%~dp0"
.runtime\Scripts\python.exe launcher.py %1
if errorlevel 1 pause
