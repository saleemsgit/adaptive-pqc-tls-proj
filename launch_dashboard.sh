#!/bin/bash
cd /home/saleem/pqc_bench
source .venv/bin/activate
python3 scripts/ipd_dashboard.py --logger.level=warning
