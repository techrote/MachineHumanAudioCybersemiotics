@echo off
cd /d "%~dp0"
node launch.cjs integration --new
set "rc=%errorlevel%"
pause
exit /b %rc%
