@echo off
setlocal
pushd "%~dp0" || exit /b 1

set "VENV_PYTHON=.venv\Scripts\python.exe"
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYTHON_CHECK=import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
set "VENV_CHECK=import sys; sys.exit(0 if sys.version_info >= (3, 11) and sys.prefix != sys.base_prefix else 1)"
set "BASE_PYTHON="
set "BASE_PYTHON_ARGS="

if exist "%VENV_PYTHON%" (
    "%VENV_PYTHON%" -c "%VENV_CHECK%" >nul 2>&1
    if not errorlevel 1 goto dependencies
)

call :find_python
if defined BASE_PYTHON goto create_venv

echo Installing Python 3.13 for the current Windows user...
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%CD%\install-python.ps1"
if errorlevel 1 goto failed
call :find_python
if not defined BASE_PYTHON (
    echo A compatible Python installation could not be located.
    goto failed
)

:create_venv
echo Creating the project environment...
"%BASE_PYTHON%" %BASE_PYTHON_ARGS% -m venv .venv
if errorlevel 1 goto failed

:dependencies
"%VENV_PYTHON%" -m pip --version >nul 2>&1
if errorlevel 1 (
    "%VENV_PYTHON%" -m ensurepip --upgrade
    if errorlevel 1 goto failed
)
echo Checking project dependencies...
"%VENV_PYTHON%" -m pip --disable-pip-version-check install -r requirements.txt
if errorlevel 1 goto failed
"%VENV_PYTHON%" -m pip --disable-pip-version-check check
if errorlevel 1 goto failed
echo Keep this window open while using the calculator. Press Ctrl+C to stop.
"%VENV_PYTHON%" run.py --open-browser
if errorlevel 1 goto failed
popd
exit /b 0

:failed
echo Setup or startup failed. See the message above.
popd
pause
exit /b 1

:find_python
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    call :probe "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
)
if defined BASE_PYTHON exit /b 0
for /f "delims=" %%I in ('where py.exe 2^>nul') do (
    if not defined BASE_PYTHON call :probe "%%I" -3
)
if defined BASE_PYTHON exit /b 0
for /f "delims=" %%I in ('where python.exe 2^>nul') do (
    if not defined BASE_PYTHON call :probe_path "%%I"
)
exit /b 0

:probe_path
set "CANDIDATE=%~1"
if /i not "%CANDIDATE%"=="%CANDIDATE:\WindowsApps\=%" exit /b 0
call :probe "%~1"
exit /b 0

:probe
"%~1" %~2 -c "%PYTHON_CHECK%" >nul 2>&1
if errorlevel 1 exit /b 0
set "BASE_PYTHON=%~1"
set "BASE_PYTHON_ARGS=%~2"
exit /b 0
