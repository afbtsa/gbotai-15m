@echo off
setlocal
cd /d "%~dp0"
set "runner=py -3"
where py >nul 2>&1
if errorlevel 1 set "runner=python"
%runner% -c "import sys; sys.exit(sys.version_info < (3,10))"
if errorlevel 1 goto missing
if /I "%~1"=="--record" (
    %runner% launcher.py --record
) else (
    %runner% launcher.py
)
if errorlevel 1 pause
exit /b
:missing
echo Install Python 3.10 or newer and enable PATH.
pause
