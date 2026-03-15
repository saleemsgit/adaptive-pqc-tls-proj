#!/usr/bin/env bash
#!/usr/bin/env bash
set -euo pipefail

GROUP="${1:?usage: ./capture_pcap_wrap.sh <group> <mode>}"
MODE="${2:?usage: ./capture_pcap_wrap.sh <group> <mode>}"

PORT="${PORT:-4433}"     # change if your TLS server uses a different port
IFACE="${IFACE:-any}"

PCAP_DIR="${HOME}/pqc_bench/data/pcap"
SCRIPT_DIR="${HOME}/pqc_bench/scripts"
mkdir -p "${PCAP_DIR}"

TMP_PCAP="${PCAP_DIR}/tmp_${MODE}_${GROUP}_$(date +%Y%m%d_%H%M%S).pcap"

# Start capture
sudo tcpdump -i "${IFACE}" -s 0 -w "${TMP_PCAP}" "tcp port ${PORT}" >/dev/null 2>&1 &
TCPDUMP_PID=$!

# Run the existing measurement script and keep its output
OUT="$(
  bash "${SCRIPT_DIR}/measure_latency_100.sh" "${GROUP}" "${MODE}" 2>&1
)"
echo "${OUT}"

# Stop capture (always try to stop cleanly)
sudo kill "${TCPDUMP_PID}" >/dev/null 2>&1 || true
wait "${TCPDUMP_PID}" 2>/dev/null || true

# Extract the raw CSV path from the script output
RAW_LINE="$(echo "${OUT}" | grep -E '^Raw:' | tail -n 1 || true)"
if [ -z "${RAW_LINE}" ]; then
  echo "ERROR: Could not find 'Raw:' line. Leaving temp pcap: ${TMP_PCAP}"
  exit 1
fi

RAW_PATH="$(echo "${RAW_LINE}" | sed 's/^Raw:[[:space:]]*//')"
RAW_BASENAME="$(basename "${RAW_PATH}")"

# Extract timestamp like 20260205_181048 from the raw csv filename
TS="$(echo "${RAW_BASENAME}" | grep -oE '[0-9]{8}_[0-9]{6}' | head -n 1)"
if [ -z "${TS}" ]; then
  echo "ERROR: Could not extract timestamp from raw filename: ${RAW_BASENAME}"
  echo "Leaving temp pcap: ${TMP_PCAP}"
  exit 1
fi

# Match your existing naming style in pcap folder:
# classical -> classical_x25519_TS.pcap
# hybrid    -> hybrid_GROUP_TS.pcap
# pqc       -> GROUP_TS.pcap
if [ "${MODE}" = "pqc" ]; then
  FINAL_PCAP="${PCAP_DIR}/${GROUP}_${TS}.pcap"
else
  FINAL_PCAP="${PCAP_DIR}/${MODE}_${GROUP}_${TS}.pcap"
fi

mv "${TMP_PCAP}" "${FINAL_PCAP}"
echo "PCAP: ${FINAL_PCAP}"
