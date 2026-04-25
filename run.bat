@echo off
cd /d "%~dp0"

:: Start Streamlit in headless mode (no auto-open browser tab)
start /b "" uv run streamlit run app.py --server.port 8501

:: Wait briefly for the server to be ready, then open as standalone app window
timeout /t 3 /nobreak >nul
start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --app=http://localhost:8501
