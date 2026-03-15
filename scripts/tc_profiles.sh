#!/usr/bin/env bash
set -euo pipefail

DEV="lo"

clear_tc() {
  sudo tc qdisc del dev "$DEV" root 2>/dev/null || true
}

# latency(ms), loss(%)
lan()        { clear_tc; sudo tc qdisc add dev "$DEV" root netem delay 1ms loss 0%; }
wifi_ok()    { clear_tc; sudo tc qdisc add dev "$DEV" root netem delay 20ms loss 0.2%; }
wifi_bad()   { clear_tc; sudo tc qdisc add dev "$DEV" root netem delay 80ms loss 2%; }
mobile_4g()  { clear_tc; sudo tc qdisc add dev "$DEV" root netem delay 40ms loss 0.5%; }
satellite()  { clear_tc; sudo tc qdisc add dev "$DEV" root netem delay 300ms loss 1%; }

case "${1:-}" in
  clear) clear_tc ;;
  lan|wifi_ok|wifi_bad|mobile_4g|satellite) "$1" ;;
  *) echo "Usage: $0 {lan|wifi_ok|wifi_bad|mobile_4g|satellite|clear}" ; exit 1 ;;
esac
