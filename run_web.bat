@echo off
REM ============================================================
REM  Cangjie Omni Distiller - one-click Web launcher
REM  Double-click this file (or: cmd /k run_web.bat)
REM ============================================================
setlocal

set "PYTHON=C:\Users\bzg06\.workbuddy\binaries\python\versions\3.13.12\python.exe"
set "PROJECT=C:\Users\bzg06\Desktop\skill\cangjie-omni-distiller"
set "PORT=8000"

cd /d "%PROJECT%" || (
    echo [error] cannot cd to %PROJECT%
    pause
    exit /b 1
)

REM --- check LM Studio backend (OpenAI-compatible API) ---
echo [check] probing LM Studio at http://localhost:1234 ...
curl -s --max-time 3 http://localhost:1234/health >nul 2>&1
if errorlevel 1 (
    echo [warn] LM Studio NOT detected on port 1234.
    echo         Open LM Studio, load your model, then click "Start Server".
    echo         The Web UI will still start, but distillation needs a backend.
    echo.
) else (
    echo [ok] LM Studio backend is up.
)

echo [start] launching Web UI: http://localhost:%PORT%
echo         Close this window or press Ctrl+C to stop.
echo.
"%PYTHON%" main.py

endlocal
