@echo off
setlocal
cd /d "%~dp0"
where git >nul 2>&1
if errorlevel 1 goto missing
set "app=%LOCALAPPDATA%\GBOTai-15m"
if exist "%app%\.git" goto check
if exist "%app%" goto failed
git clone --branch main --single-branch https://github.com/afbtsa/gbotai-15m.git "%app%"
if errorlevel 1 goto failed
:check
git -C "%app%" remote get-url origin | findstr /i /x /l /c:"https://github.com/afbtsa/gbotai-15m.git" >nul
if errorlevel 1 goto failed
if not exist "%app%\Start.bat" goto failed
echo Installed in "%app%"
call "%app%\Start.bat"
exit /b
:missing
echo Install Git for Windows from https://git-scm.com/download/win and try again.
pause
exit /b 1
:failed
echo Check private repo access, GitHub sign-in and "%app%". No existing folder was replaced.
pause
exit /b 1
