@echo off
cd /d "%~dp0"
node launch.cjs interaction --new
set "rc=%errorlevel%"
pause
exit /b %rc%
