#!/usr/bin/env bash
# Runs every measurement and builds the report.  Needs: Ubuntu, Python 3.10+, matplotlib, psutil, python-docx
#   pip install matplotlib psutil python-docx
set -e
cd "$(dirname "$0")"
python3 bench.py all                 # env, size rule (generates input.csv), timing, diff, profile, memory, locks, charts
python3 make_report.py               # builds the Word report from results.json
