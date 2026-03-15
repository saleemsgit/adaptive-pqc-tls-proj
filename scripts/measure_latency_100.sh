#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   ./measure_latency_100.sh <group> <mode>
# Example:
#   ./measure_latency_100.sh x25519 classical
#   ./measure_latency_100.sh mlkem768 pqc
#   ./measure_latency_100.sh x25519_mlkem512 hybrid

GROUP="${1:?group required}"
MODE="${2:?mode required}"   # just for logging

PORT=4433
HOST=127.0.0.1
TRIALS=100

CERT_DIR="$HOME/pqc_tls_demo"
CRT="$CERT_DIR/server.crt"
KEY="$CERT_DIR/server.key"

PROVIDERS=(-provider default -provider oqsprovider)

TS="$(date +%Y%m%d_%H%M%S)"
RAW_OUT="$HOME/pqc_bench/data/raw_latency/${MODE}_${GROUP}_${TS}.csv"
SUMMARY_OUT="$HOME/pqc_bench/results/raw_runs.csv"

# Ensure raw file starts clean
echo "trial,latency_ms,exit_code" > "$RAW_OUT"

# Start server in background (quiet, TLS1.3, force group)
# -no_ticket reduces chance of session resumption skewing times
openssl s_server \
  -cert "$CRT" -key "$KEY" \
  -tls1_3 -accept "$PORT" \
  "${PROVIDERS[@]}" \
  -groups "$GROUP" \
  -no_ticket -quiet \
  > /tmp/pqc_s_server_${GROUP}.log 2>&1 &
SERVER_PID=$!

cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT

# Give server a moment
sleep 0.4

ok=0
for i in $(seq 1 "$TRIALS"); do
  start_ns=$(date +%s%N)

  # Client handshake. Use server.crt as CA so verification passes.
  # -brief reduces output overhead
  openssl s_client \
    -connect "${HOST}:${PORT}" \
    -tls1_3 \
    "${PROVIDERS[@]}" \
    -groups "$GROUP" \
    -CAfile "$CRT" \
    -no_ticket \
    -brief \
    < /dev/null > /dev/null 2>&1
  rc=$?

  end_ns=$(date +%s%N)
  dur_ms=$(( (end_ns - start_ns) / 1000000 ))

  echo "${i},${dur_ms},${rc}" >> "$RAW_OUT"

  if [ "$rc" -eq 0 ]; then
    ok=$((ok+1))
  fi
done

# Compute summary stats from real measurements
# p50/p95: nearest-rank method on sorted latencies
mean=$(awk -F, 'NR>1{sum+=$2;n++} END{if(n>0) printf("%.3f", sum/n); else print "NA"}' "$RAW_OUT")

p50=$(awk -F, 'NR>1{print $2}' "$RAW_OUT" | sort -n | awk '{
  a[NR]=$1
} END{
  if(NR==0){print "NA"; exit}
  k=int((NR*50+99)/100); if(k<1)k=1; if(k>NR)k=NR;
  print a[k]
}')

p95=$(awk -F, 'NR>1{print $2}' "$RAW_OUT" | sort -n | awk '{
  a[NR]=$1
} END{
  if(NR==0){print "NA"; exit}
  k=int((NR*95+99)/100); if(k<1)k=1; if(k>NR)k=NR;
  print a[k]
}')

success_rate=$(awk -v ok="$ok" -v t="$TRIALS" 'BEGIN{printf("%.3f", ok/t)}')

# Append one row to results/raw_runs.csv (create header if missing)
if [ ! -f "$SUMMARY_OUT" ]; then
  echo "timestamp,mode,group,trials,latency_mean_ms,latency_p50_ms,latency_p95_ms,success_rate,raw_file" > "$SUMMARY_OUT"
fi

echo "${TS},${MODE},${GROUP},${TRIALS},${mean},${p50},${p95},${success_rate},${RAW_OUT}" >> "$SUMMARY_OUT"

echo "DONE"
echo "Raw:     $RAW_OUT"
echo "Summary: $SUMMARY_OUT"
