#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   ./measure_cpu_timev_100.sh <group> <mode>
# Example:
#   ./measure_cpu_timev_100.sh x25519 classical

GROUP="${1:?group required}"
MODE="${2:?mode required}"

PORT=4433
HOST=127.0.0.1
TRIALS=100

CERT_DIR="$HOME/pqc_tls_demo"
CRT="$CERT_DIR/server.crt"
KEY="$CERT_DIR/server.key"

PROVIDERS=(-provider default -provider oqsprovider)

TS="$(date +%Y%m%d_%H%M%S)"
OUT_DIR="$HOME/pqc_bench/results"
RAW_TIMEV="$OUT_DIR/timev_${MODE}_${GROUP}_${TS}.txt"
SUMMARY="$OUT_DIR/cpu_runs.csv"

mkdir -p "$OUT_DIR"

# Start server
openssl s_server \
  -cert "$CRT" -key "$KEY" \
  -tls1_3 -accept "$PORT" \
  "${PROVIDERS[@]}" \
  -groups "$GROUP" \
  -no_ticket -quiet \
  > /tmp/pqc_s_server_${GROUP}.log 2>&1 &
SERVER_PID=$!

cleanup() { kill "$SERVER_PID" 2>/dev/null || true; }
trap cleanup EXIT
sleep 0.4

# Measure the whole 100-handshake loop with /usr/bin/time -v
/usr/bin/time -v -o "$RAW_TIMEV" bash -c '
  set -e
  for i in $(seq 1 '"$TRIALS"'); do
    openssl s_client \
      -connect '"$HOST"':'"$PORT"' \
      -tls1_3 \
      '"${PROVIDERS[*]}"' \
      -groups '"$GROUP"' \
      -CAfile '"$CRT"' \
      -no_ticket \
      -brief \
      < /dev/null > /dev/null 2>&1
  done
'

# Extract key fields from time -v output
elapsed=$(grep -F "Elapsed (wall clock) time" "$RAW_TIMEV" | awk -F': ' '{print $2}' | tr -d ' ')
user=$(grep -F "User time (seconds)" "$RAW_TIMEV" | awk -F': ' '{print $2}' | tr -d ' ')
sys=$(grep -F "System time (seconds)" "$RAW_TIMEV" | awk -F': ' '{print $2}' | tr -d ' ')
rss=$(grep -F "Maximum resident set size" "$RAW_TIMEV" | awk -F': ' '{print $2}' | tr -d ' ')

if [ ! -f "$SUMMARY" ]; then
  echo "timestamp,mode,group,trials,elapsed,user_s,sys_s,max_rss_kb,raw_timev_file" > "$SUMMARY"
fi

echo "${TS},${MODE},${GROUP},${TRIALS},${elapsed},${user},${sys},${rss},${RAW_TIMEV}" >> "$SUMMARY"

echo "DONE"
echo "time -v output: $RAW_TIMEV"
echo "summary CSV:    $SUMMARY"
