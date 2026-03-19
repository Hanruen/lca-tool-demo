@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".installed" (
    pip install -r requirements.txt --quiet
    echo. > .installed
)
python -m streamlit run app_demo.py --server.headless true --browser.gatherUsageStats false --server.port 8502
