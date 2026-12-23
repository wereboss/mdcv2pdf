@echo off
setlocal

REM Zero-config launcher for Windows Command Prompt.
REM Auto-provisions .venv on first run and forwards all arguments to cv2pdf.

set "SCRIPT_DIR=%~dp0"
set "VENV_DIR=%SCRIPT_DIR%.venv"

if not exist "%VENV_DIR%\Scripts\cv2pdf.exe" (
    echo First run: provisioning virtual environment in "%VENV_DIR%" ...
    python -m venv "%VENV_DIR%" || exit /b 1
    if exist "%SCRIPT_DIR%requirements.txt" (
        "%VENV_DIR%\Scripts\pip.exe" install -r "%SCRIPT_DIR%requirements.txt" || exit /b 1
    )
    "%VENV_DIR%\Scripts\pip.exe" install --no-build-isolation --no-deps "%SCRIPT_DIR%" || exit /b 1
)

"%VENV_DIR%\Scripts\cv2pdf.exe" %*
exit /b %ERRORLEVEL%
