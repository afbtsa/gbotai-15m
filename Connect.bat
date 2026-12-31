@echo off
setlocal
cd /d "%~dp0"
set "runner=py -3"
where py >nul 2>&1
if errorlevel 1 set "runner=python"
%runner% connect.py
if errorlevel 1 pause
