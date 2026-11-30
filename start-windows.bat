@echo off
rem ================================================================
rem  Hakku: double-click this file to start the app on Windows.
rem  It finds Python (Anaconda or python.org), downloads the app's
rem  parts into the .deps folder here (first run only), asks once
rem  for your Sarvam key, then opens http://localhost:3000 in Chrome.
rem  Keep the black window open while you use the app.
rem ================================================================
setlocal
title Hakku
cd /d "%~dp0"

call :find_python
if defined PY goto run

echo.
echo   Python was not found on this computer.
echo   Windows can install it now with its own installer, winget. About 30 MB.
choice /c YN /m "  Install Python 3.12 now"
if errorlevel 2 goto no_python
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
call :find_python
if not defined PY goto no_python

:run
rem Each start first fetches the newest app/ and static/ from GitHub (skipped when offline).
set "HAKKU_AUTO_UPDATE=1"
"%PY%" -m app.launch
if errorlevel 1 goto failed
goto :eof

:failed
echo.
echo   Hakku stopped because of the problem shown above.
echo   Take a screenshot of this window and send it to Claude.
echo.
pause
exit /b 1

:no_python
echo.
echo   Please install Python from https://www.python.org/downloads/
echo   (tick "Add python.exe to PATH" in the installer), then double-click
echo   start-windows again.
echo.
pause
exit /b 1

:find_python
set "PY="
for %%D in ("%USERPROFILE%\anaconda3" "%USERPROFILE%\miniconda3" "%LOCALAPPDATA%\anaconda3" "%LOCALAPPDATA%\miniconda3" "%ProgramData%\anaconda3" "%ProgramData%\miniconda3" "C:\anaconda3" "C:\miniconda3") do (
  if not defined PY if exist "%%~D\python.exe" call :use_conda "%%~D"
)
if defined PY exit /b 0
for /f "delims=" %%I in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%I"
if defined PY if exist "%PY%" exit /b 0
set "PY="
for /f "delims=" %%I in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%I"
if defined PY if exist "%PY%" exit /b 0
set "PY="
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%~D\python.exe" set "PY=%%~D\python.exe"
exit /b 0

:use_conda
rem The same folders the Anaconda Prompt adds, so pip can use HTTPS.
set "PY=%~1\python.exe"
set "PATH=%~1;%~1\Library\mingw-w64\bin;%~1\Library\usr\bin;%~1\Library\bin;%~1\Scripts;%~1\bin;%~1\condabin;%PATH%"
exit /b 0
