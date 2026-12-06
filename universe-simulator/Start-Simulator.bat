@echo off
rem Double-click to open the simulator launcher in Firefox. Keep this window open while you use it.
rem Rule TOOL-LAUNCH-01 (research/evidence.toml).
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (python tools\launcher.py %*) else (py -3 tools\launcher.py %*)
pause
