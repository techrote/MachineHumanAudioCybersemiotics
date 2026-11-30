@echo off
cd /d "%~dp0"
python launch.py interaction
set "MHAC_EXIT=%ERRORLEVEL%"
pause
exit /b %MHAC_EXIT%
