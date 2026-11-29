@echo off
cd /d "%~dp0"
python launch.py integration
set "MHAC_EXIT=%ERRORLEVEL%"
pause
exit /b %MHAC_EXIT%
