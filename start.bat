@echo off
rem EventFlow one-click launcher: double-click this file. It never resets the database,
rem installs packages or changes data. Press Ctrl+C in this window to stop the server.
setlocal EnableExtensions
title EventFlow
rem Work from this file's folder, wherever it was started from (Run as administrator starts in System32).
cd /d "%~dp0"
echo.
echo  EventFlow
echo  Folder: %CD%
echo.

rem ---------- 1. MySQL 8.4 service ----------
sc query MySQL84 >nul 2>&1
if errorlevel 1 goto :no_mysql_service
sc query MySQL84 | find "RUNNING" >nul
if not errorlevel 1 goto :mysql_ok
echo  MySQL84 is not running. Trying to start it...
net start MySQL84 >nul 2>&1
if errorlevel 1 goto :mysql_start_failed
echo  MySQL84 started.
goto :venv
:mysql_ok
echo  [ok] MySQL84 service is running.

rem ---------- 2. Python virtual environment ----------
:venv
set "PY=%CD%\venv\Scripts\python.exe"
if not exist "%PY%" goto :no_venv
echo  [ok] Python virtual environment found.

rem ---------- 3. Settings file ----------
if not exist ".env" goto :no_env
echo  [ok] .env found.

rem ---------- 4. Health check: database, PDF library, fonts ----------
echo  Running the EventFlow health check...
"%PY%" -m flask --app app check
if errorlevel 1 goto :check_failed

rem ---------- 5. Port 5000 must be free ----------
set "PORTUSER="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1; if ($c) { $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue; Write-Output ('' + $p.ProcessName + ', process ' + $c.OwningProcess) }"`) do set "PORTUSER=%%i"
if defined PORTUSER goto :port_busy
echo  [ok] Port 5000 is free.

rem ---------- 6. Open the browser once the server answers, then run the server ----------
rem Poll 127.0.0.1, the address the server binds: on Windows "localhost" tries IPv6 first, and a refused
rem IPv6 connection takes about 2 seconds, which would eat the whole timeout.
start "" /b powershell -NoProfile -Command "for ($i = 0; $i -lt 60; $i++) { try { $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 'http://127.0.0.1:5000/login'; Start-Process 'http://localhost:5000/login'; exit } catch { Start-Sleep -Seconds 1 } }"
echo.
echo  Starting EventFlow at http://localhost:5000
echo  The browser opens by itself when the server is ready.
echo  Keep this window open while you use EventFlow. Press Ctrl+C here to stop it.
echo.
rem --no-debug: a FLASK_DEBUG line in .env must not switch the debugger on.
"%PY%" -m flask --app app run --no-debug --host 127.0.0.1 --port 5000
echo.
echo  EventFlow has stopped.
pause
exit /b 0

rem ---------- Errors: each explains what to do, then waits so the window stays readable ----------
:no_mysql_service
echo  [!] The MySQL84 Windows service was not found.
echo      Install MySQL 8.4 as a Windows service named MySQL84, as described in README.md.
goto :fail
:mysql_start_failed
echo  [!] MySQL84 could not be started. Starting a Windows service needs administrator rights.
echo      Either right-click start.bat and choose "Run as administrator",
echo      or press Win+R, type services.msc, find MySQL84 and click Start.
echo      Then run start.bat again.
goto :fail
:no_venv
echo  [!] The Python virtual environment was not found at:
echo      %PY%
echo      Create it and install the requirements once, as described in README.md.
goto :fail
:no_env
echo  [!] The settings file .env was not found in %CD%
echo      Copy .env.example to .env and fill in the database settings, as described in README.md.
goto :fail
:check_failed
echo.
echo  [!] The health check failed; the messages above say which part.
echo      Most often the database settings in .env are wrong or the database has not been created.
echo      See "First run" in README.md.
goto :fail
:port_busy
echo  [!] Port 5000 is already in use by %PORTUSER%.
echo      If EventFlow is already running in another window, use that window,
echo      or open http://localhost:5000/login in your browser.
echo      Otherwise close the program that uses port 5000 and run start.bat again.
goto :fail
:fail
echo.
pause
exit /b 1
