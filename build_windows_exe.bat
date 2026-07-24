@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    set "PYTHON_CMD=py -3"
) else (
    set "PYTHON_CMD=python"
)
%PYTHON_CMD% -m pip install --upgrade pyinstaller
if errorlevel 1 goto :failed
%PYTHON_CMD% -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --paths src --name LisaDiskImageTool run_gui.py
if errorlevel 1 goto :failed
echo.
echo Build complete: dist\LisaDiskImageTool.exe
pause
exit /b 0

:failed
echo.
echo Build failed. Review the messages above.
pause
exit /b 1

