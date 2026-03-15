#!/bin/bash
# tc_scenarios.sh - Set up network scenarios using tc netem
# Usage: ./tc_scenarios.sh <scenario>
# Scenarios: reset, S0_normal, S1_high_rtt, S2_high_jitter, S3_loss

set -e

SCENARIO="${1:-reset}"
IFACE="${2:-lo}"  # Default to loopback for localhost testing

echo "=== tc netem Scenario Setup ==="
echo "Scenario: $SCENARIO"
echo "Interface: $IFACE"
echo ""

# Always reset first
echo "Resetting existing qdisc..."
sudo tc qdisc del dev "$IFACE" root 2>/dev/null || true
sleep 0.5

case "$SCENARIO" in
    reset|S0_normal)
        echo "Scenario: Normal (no artificial delay)"
        echo "Status: Baseline network, no netem applied"
        ;;
    
    S1_high_rtt)
        echo "Scenario: High RTT (+100ms delay)"
        sudo tc qdisc add dev "$IFACE" root netem delay 100ms
        echo "Applied: 100ms delay on $IFACE"
        ;;
    
    S2_high_jitter)
        echo "Scenario: High Jitter (50ms +/- 30ms)"
        sudo tc qdisc add dev "$IFACE" root netem delay 50ms 30ms distribution normal
        echo "Applied: 50ms base delay with 30ms jitter (normal distribution)"
        ;;
    
    S3_loss)
        echo "Scenario: Packet Loss (1%)"
        sudo tc qdisc add dev "$IFACE" root netem loss 1%
        echo "Applied: 1% packet loss on $IFACE"
        ;;
    
    *)
        echo "ERROR: Unknown scenario '$SCENARIO'"
        echo ""
        echo "Available scenarios:"
        echo "  reset       - Remove all netem rules"
        echo "  S0_normal   - Baseline (same as reset)"
        echo "  S1_high_rtt - Add 100ms delay"
        echo "  S2_high_jitter - Add 50ms +/- 30ms jitter"
        echo "  S3_loss     - Add 1% packet loss"
        exit 1
        ;;
esac

echo ""
echo "Current qdisc status:"
tc qdisc show dev "$IFACE" 2>/dev/null || echo "(none)"
echo ""
echo "=== Done ==="
