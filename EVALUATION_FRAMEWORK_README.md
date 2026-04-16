# Full Evaluation Framework

Professional research orchestration for PQC-TLS adaptive KEM selection evaluation.

## Architecture

```
experiments/
  scenarios.json          ← Configuration: strategies, scenarios, policies, floors
scripts/
  run_full_evaluation.py  ← Master runner (orchestrates all experiments)
  aggregate_eval_results.py ← Summary statistics generation
execution/
  netem.py               ← Network condition emulation (tc wrapper)
  cpu_load.py            ← CPU load generation (stress-ng wrapper)
  negotiation_parser.py  ← TLS group negotiation extraction
results/
  eval_results.csv       ← Raw output (one row per condition)
  eval_summary.csv       ← Aggregated by strategy/scenario/policy/floor
  selection_distribution.csv ← What KEMs were selected
  adaptive_vs_static.csv ← Deltas vs baselines
  failure_analysis.csv   ← Error counts and mismatches
```

## Quick Start

### 1. Run Full Evaluation

```bash
cd ~/pqc_bench
source .venv/bin/activate

# Run all 180 conditions (4 strategies × 5 scenarios × 3 policies × 3 floors)
python3 scripts/run_full_evaluation.py --config experiments/scenarios.json

# Or with custom results directory
python3 scripts/run_full_evaluation.py \
  --config experiments/scenarios.json \
  --results-dir ~/results/experiment_001
```

**Output:** `results/eval_results.csv` (one row per experimental condition)

**Time:** ~1-2 minutes (depends on system, trial count, network conditions)

### 2. Aggregate Results

```bash
python3 scripts/aggregate_eval_results.py \
  --results results/eval_results.csv \
  --output-dir results/
```

**Outputs:**
- `results/eval_summary.csv` → Metrics by strategy/scenario/policy/floor
- `results/selection_distribution.csv` → KEM selection counts
- `results/adaptive_vs_static.csv` → Adaptive advantage over baselines
- `results/failure_analysis.csv` → Error and mismatch counts

## Configuration

Edit `experiments/scenarios.json` to customize:

### Strategies
```json
{
  "name": "static_classical_x25519",
  "force_candidate_id": "classical_x25519"
}
```
- `static_classical_x25519` - Always x25519 (baseline)
- `static_hybrid_l3` - Always X25519MLKEM768 (baseline)
- `static_pqc_l3` - Always mlkem768 (baseline)
- `adaptive` - Adaptive selector (no forced candidate)

### Scenarios
```json
{
  "name": "high_rtt",
  "netem": {"delay_ms": 80, "jitter_ms": 0, "loss_pct": 0},
  "cpu_load": null
}
```
- `normal` - Clean network, no load
- `high_rtt` - 80ms added delay
- `high_jitter` - 40ms ± 30ms variable delay
- `high_cpu` - System under CPU load (2 workers)
- `packet_loss` - 40ms delay + 2% loss

### Policies
- `latency` - Minimize handshake duration
- `balanced` - Mix speed, bytes, and security
- `security` - Maximize PQC assurance

### Floors
- `l1` - Classical allowed
- `l3` - PQC L3 minimum (mlkem768+)
- `l5` - PQC L5 only (mlkem1024)

## Network Conditions (netem)

The framework uses Linux `tc` (traffic control) to apply network conditions.

**Requirements:**
```bash
# Check if tc is available
which tc
sudo tc qdisc show dev lo

# Install if missing
sudo apt install iproute2
```

**Supported conditions:**
- Delay (milliseconds)
- Jitter (milliseconds, Gaussian distribution)
- Packet loss (percentage)

**Note:** `netem.py` handles setup/teardown with context managers. No manual cleanup needed.

## CPU Load (stress-ng)

Generates background CPU load via stress-ng workers.

**Requirements:**
```bash
which stress-ng
sudo apt install stress-ng
```

**Supported:**
- Worker count (number of CPU-bound processes)
- Automatic timeout management

**Note:** `cpu_load.py` warns if stress-ng is unavailable but continues without load.

## TLS Negotiation Verification

For each run, the framework:
1. Runs `openssl s_client` against the TLS server
2. Parses the negotiated group from the output
3. Compares against intended group
4. Records match/mismatch in `group_match` column

**Key columns in eval_results.csv:**
```
intended_group: X25519MLKEM768    (what selector chose)
negotiated_group: X25519MLKEM768  (what server accepted)
group_match: True                 (did they match?)
```

If `group_match=False`, it could indicate:
- Downgrade attack
- Implementation bug
- Missing protocol support
- Negotiation failure

## Results Schema

**eval_results.csv** - One row per condition:

| Column | Meaning |
|--------|---------|
| `run_id` | Unique sequential ID |
| `timestamp` | ISO 8601 UTC timestamp |
| `strategy` | Which strategy (static_classical_x25519, etc.) |
| `scenario` | Network condition (normal, high_rtt, etc.) |
| `policy` | Weighting (latency, balanced, security) |
| `security_floor` | Constraint (l1, l3, l5) |
| `ml_enabled` | Was ML cost prediction used? |
| `priors_enabled` | Were SUPERCOP priors used? |
| `candidate_id` | Which KEM was selected |
| `mode` | Formatted candidate name |
| `intended_group` | What we wanted to negotiate |
| `negotiated_group` | What was actually negotiated |
| `group_match` | Did intended == negotiated? |
| `latency_mean_ms` | Mean handshake latency |
| `latency_p50_ms` | Median latency |
| `latency_p95_ms` | 95th percentile latency |
| `handshake_bytes` | Total bytes per handshake |
| `cpu_user_s` | User-space CPU seconds |
| `cpu_sys_s` | Kernel-space CPU seconds |
| `max_rss_kb` | Peak memory (KB) |
| `success_rate` | Handshake success % |
| `trials` | Number of trials in this condition |
| `selector_audit_path` | Path to decision audit log |
| `raw_latency_file` | Path to per-trial latencies |
| `pcap_path` | Network traffic capture (if enabled) |
| `client_output_path` | openssl s_client output |
| `error` | Error message (if any) |
| `notes` | Additional notes |

## Example Workflow

```bash
# 1. Run all experiments
python3 scripts/run_full_evaluation.py

# 2. Aggregate results
python3 scripts/aggregate_eval_results.py

# 3. Inspect summary
cat results/eval_summary.csv

# 4. Compare adaptive vs static
cat results/adaptive_vs_static.csv

# 5. Check for failures
cat results/failure_analysis.csv
```

## Troubleshooting

### "sudo tc command failed"
- Make sure you have sudo access
- Install `iproute2`: `sudo apt install iproute2`
- Check: `sudo tc qdisc show dev lo`

### "stress-ng not found"
- Script will warn but continue
- Install: `sudo apt install stress-ng`
- Or edit `scenarios.json` to skip CPU load conditions

### "No data in results file"
- Check if runner completed: `tail -20 eval_results.csv`
- Look for error messages in stderr
- Verify config file: `cat experiments/scenarios.json`

### Network conditions not applied
- Confirm netem initialized: look for "✓ Netem applied" in stderr
- Check interface name (default: `lo` for localhost)
- Verify cleanup: `sudo tc qdisc show dev lo` should show no qdisc after run

## Performance Notes

- **180 conditions × 100 trials** = ~18,000 handshakes
- **Wall-clock time**: 1-2 min on modern system (depends on network conditions and trial count)
- **CSV size**: ~500KB-1MB (grows with trials)
- **Memory**: <100MB during aggregation

## For Report Generation

These CSVs feed directly into your thesis tables:

- **Table 9.2 (Evidence Coverage)**: Rows from `eval_results.csv`
- **Table 9.3 (Selection Distribution)**: Rows from `selection_distribution.csv`
- **Table 9.4 (Adaptive vs Static)**: Rows from `adaptive_vs_static.csv`

Example Python to export tables:

```python
import pandas as pd

# Load summary
summary = pd.read_csv('results/eval_summary.csv')
print(summary.groupby('strategy')[['latency_mean_ms', 'handshake_bytes']].mean())

# Load comparison
comparison = pd.read_csv('results/adaptive_vs_static.csv')
print(comparison.to_string(index=False))
```

## Extensibility

To add more strategies/scenarios:

1. Edit `experiments/scenarios.json`
2. Re-run `run_full_evaluation.py`
3. Re-run `aggregate_eval_results.py`

The runner dynamically expands the experimental matrix based on config.

---

**Framework Status:** ✅ Production-ready
**Last Updated:** 2026-04-16
