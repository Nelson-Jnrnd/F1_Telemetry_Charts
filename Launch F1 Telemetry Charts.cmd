@echo off
setlocal

title F1 Telemetry Charts
cd /d "%~dp0"

set "PYTHONPATH=%CD%\src;%PYTHONPATH%"

if not exist ".venv\Scripts\python.exe" call :create_environment
if errorlevel 1 exit /b 1

".venv\Scripts\python.exe" -c "import fastapi, fastf1, imageio_ffmpeg, uvicorn" >nul 2>nul
if errorlevel 1 call :install_dependencies
if errorlevel 1 exit /b 1

echo Starting F1 Telemetry Charts...
echo Close this window or press Ctrl+C to stop the application.
echo.

".venv\Scripts\python.exe" -m f1_telemetry_charts app %*
goto :finished

:finished
set "APP_EXIT_CODE=%ERRORLEVEL%"
if not "%APP_EXIT_CODE%"=="0" (
    echo.
    echo The application stopped with an error.
    pause
)

exit /b %APP_EXIT_CODE%

:create_environment
echo First-time setup: creating the local Python environment...

if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (
    "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m venv ".venv"
    goto :environment_created
)

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -m venv ".venv"
    goto :environment_created
)

where python >nul 2>nul
if not errorlevel 1 (
    python -m venv ".venv"
    goto :environment_created
)

echo ERROR: Python 3.11 or newer was not found.
pause
exit /b 1

:environment_created
if errorlevel 1 (
    echo.
    echo ERROR: The local Python environment could not be created.
    pause
    exit /b 1
)
exit /b 0

:install_dependencies
echo First-time setup: installing application dependencies...
echo This can take several minutes.
echo.
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 (
    echo.
    echo ERROR: Dependencies could not be installed. Check your internet connection.
    pause
    exit /b 1
)
echo.
exit /b 0
