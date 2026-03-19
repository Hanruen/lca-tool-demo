#!/bin/bash
cd "$(dirname "$0")"
if [ ! -f ".installed" ]; then
    pip3 install -r requirements.txt --quiet
    touch .installed
fi
python3 -m streamlit run app_demo.py --server.headless true --browser.gatherUsageStats false --server.port 8502
