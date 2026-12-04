@echo off
setlocal
pushd "%~dp0"
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" call setup_workflow.cmd --no-pause
if not exist ".venv\Scripts\python.exe" goto failed
".venv\Scripts\python.exe" -B -m pagosa_demo
goto finish
:failed
echo Environment setup is incomplete. See status\setup.
:finish
pause
popd
endlocal
