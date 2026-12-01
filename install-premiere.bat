@echo off
setlocal
rem One command: installs Smart Clean (if needed) and adds its panel to Premiere Pro.
if not exist "%~dp0.venv\.smart-clean-ready-1.1" (
    call "%~dp0install.bat" %*
    if errorlevel 1 exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0premiere-panel\install_panel.py" %*
set "CODE=%errorlevel%"
pause
exit /b %CODE%
