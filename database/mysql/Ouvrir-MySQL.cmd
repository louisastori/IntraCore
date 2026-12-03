@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0Ouvrir-MySQL.ps1" %*
set "INTRACORE_EXIT=%ERRORLEVEL%"
if not "%INTRACORE_EXIT%"=="0" pause
exit /b %INTRACORE_EXIT%
