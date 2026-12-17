@echo off
cd /d "%~dp0"
where node || goto fail
where npm || goto fail
if exist .runtime\Scripts\python.exe goto deps
py -3.13 -m venv .runtime || python -m venv .runtime || goto fail
:deps
.runtime\Scripts\python.exe -m pip install -r requirements.txt || goto fail
call npm ci --prefix frontend || goto fail
call npm run build --prefix frontend || goto fail
if not exist .env copy .env.example .env
.runtime\Scripts\python.exe launcher.py check || goto fail
echo Set OPENAI_API_KEY in .env and run start.bat
pause
exit /b 0
:fail
echo Check Python 3.13, Node.js and network.
pause
exit /b 1
