@echo off
rem Starts the finale demo on this computer. Works offline once it has been built.
cd /d "%~dp0"
if not exist "ui\node_modules" (
  echo First run: installing the demo. This needs internet.
  pushd ui
  call npm ci
  popd
)
if not exist "ui\dist\index.html" (
  echo Building the demo...
  python scripts\sync_ui_data.py || goto :failed
  pushd ui
  call npm run build || goto :failed
  popd
)
cd ui
echo Opening http://localhost:4173 - keep this window open during the demo.
call npx vite preview --port 4173 --strictPort --open
goto :eof
:failed
echo The demo could not be built. Read the message above.
pause
