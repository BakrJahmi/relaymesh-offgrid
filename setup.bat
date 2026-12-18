@echo off
py -3.11 -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -e .[dev]
if errorlevel 1 exit /b 1
where pnpm >nul 2>nul && (cd frontend && pnpm install && pnpm run build)
echo Relay is ready. Run start.bat
