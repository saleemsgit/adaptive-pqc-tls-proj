#!/usr/bin/env bash
set -euo pipefail

python3 ~/pqc_bench/scripts/adaptive_select.py --policy balanced --security-mode l3 --run --capture
python3 ~/pqc_bench/scripts/build_master_runs.py
python3 ~/pqc_bench/scripts/join_tls_with_liboqs.py

echo
echo "Latest master_runs:"
tail -n 3 ~/pqc_bench/results/master_runs.csv
echo
echo "Latest uc04 join:"
tail -n 3 ~/pqc_bench/results/uc04_tls_vs_kem_join.csv
