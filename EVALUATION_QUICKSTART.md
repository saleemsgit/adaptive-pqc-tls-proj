# Quick Start: Run the Complete PQC-TLS Evaluation

**Time to completion:** ~10 minutes (180 real experimental conditions)

---

## Step 1: Verify Setup (2 minutes)

```bash
cd ~/pqc_bench

# Check that all modules are importable
python3 scripts/test_framework_integration.py
```

Expected output:
```
Testing imports...
  ✓ negotiation_parser
  ✓ netem
  ✓ cpu_load
  ✓ adaptive_select_improved

Testing config files...
  ✓ scenarios.json
  ✓ selector_policy_v2.json

Testing result schema...
  ✓ ExperimentalResult schema valid

✓ All tests passed
```

If all tests pass, proceed to Step 2.

---

## Step 2: Run the Evaluation (8 minutes)

```bash
cd ~/pqc_bench
python3 scripts/run_full_evaluation.py \
    --config experiments/scenarios.json \
    --results-dir results
```

**What you'll see:**

```
================================================================================
PQC-TLS Adaptive Selector Evaluation
================================================================================
Strategies: 4
Scenarios: 5
Policies: 3
Floors: 3
Total experimental conditions: 180
================================================================================

[001] adaptive + normal + balanced/l3
  ✓ Completed: pqc_mlkem768 (match=True)

[002] adaptive + normal + balanced/l5
  ✓ Completed: pqc_mlkem1024 (match=True)

...

[179] pqc_only + packet_loss + security/l5
  ✓ Completed: pqc_mlkem1024 (match=True)

[180] pqc_only + packet_loss + security/l5
  ✓ Completed: pqc_mlkem1024 (match=False)

================================================================================
Evaluation complete: 180 conditions
Results written to: /home/saleem/pqc_bench/results/eval_results.csv
================================================================================
```

**Key lines to watch:**
- ✓ = Success (negotiation verified)
- ✗ = Error (recorded in CSV, not crashed)
- match=True = Adaptive selector negotiated intended group
- match=False = Negotiation issue (recorded for analysis)

---

## Step 3: Aggregate Results (1 minute)

```bash
cd ~/pqc_bench
python3 scripts/aggregate_eval_results.py
```

**Generates:**
- `results/eval_summary.csv` — Performance by strategy/scenario
- `results/selection_distribution.csv` — What did adaptive choose?
- `results/adaptive_vs_static.csv` — Head-to-head comparison
- `results/failure_analysis.csv` — Any errors or mismatches

---

## Step 4: Inspect Results

### 4.1 Overall Summary

```bash
head -20 results/eval_summary.csv | column -t -s,
```

See: Average latency, success rate, and bytes per condition group.

### 4.2 Adaptive Selection Distribution

```bash
head -20 results/selection_distribution.csv | column -t -s,
```

See: What candidates did the adaptive selector choose? How often?

### 4.3 Adaptive vs. Static Baselines

```bash
head -20 results/adaptive_vs_static.csv | column -t -s,
```

See: Head-to-head latency comparison of adaptive vs. three static strategies.

### 4.4 Find Failed Conditions

```bash
# Find any conditions with errors
grep -v "^$" results/eval_results.csv | awk -F, '$NF != "NULL" && $NF != ""' | head
```

See: Which conditions failed and why.

### 4.5 Spot-Check a Single Condition

For condition 001, inspect:

```bash
# 1. See what selector chose
cat results/audit_001.jsonl | python3 -m json.tool | head -30

# 2. See per-trial latencies
head results/latency_001.csv

# 3. See raw TLS negotiation
head results/client_001.txt

# 4. See the CSV row
grep "^001" results/eval_results.csv
```

---

## Step 5: Analyze in Python

```python
import pandas as pd
import numpy as np

# Load results
df = pd.read_csv('results/eval_results.csv')

# 5.1 What's the adaptive strategy's average latency?
adaptive_mean = df[df['strategy'] == 'adaptive']['latency_mean_ms'].mean()
print(f"Adaptive average latency: {adaptive_mean:.2f} ms")

# 5.2 How often does negotiation match succeed?
match_rate = df['group_match'].sum() / len(df)
print(f"Negotiation match rate: {match_rate:.1%}")

# 5.3 What's the P95 latency under high RTT?
high_rtt = df[df['scenario'] == 'high_rtt']['latency_p95_ms'].describe()
print(f"High RTT scenario P95:\n{high_rtt}")

# 5.4 Adaptive vs. classical: which is faster on average?
adaptive_lat = df[df['strategy'] == 'adaptive']['latency_mean_ms'].mean()
classical_lat = df[df['strategy'] == 'classical']['latency_mean_ms'].mean()
print(f"Adaptive: {adaptive_lat:.2f} ms")
print(f"Classical: {classical_lat:.2f} ms")
print(f"Adaptive is {(classical_lat - adaptive_lat) / adaptive_lat * 100:.1f}% slower")
```

---

## Troubleshooting

### TLS Connection Refused
**Problem:** `Error connecting to localhost:4433`

**Solution:** Start TLS server
```bash
# Install liboqs-openssl if needed
# Start server in another terminal
openssl s_server -port 4433 -cert cert.pem -key key.pem
```

### Module Not Found
**Problem:** `ModuleNotFoundError: No module named 'adaptive_select_improved'`

**Solution:** 
```bash
cd ~/pqc_bench
export PYTHONPATH=~/pqc_bench:$PYTHONPATH
python3 scripts/run_full_evaluation.py ...
```

### Permission Denied (netem)
**Problem:** `PermissionError: tc command requires root`

**Solution:** 
```bash
# Run with sudo
sudo python3 scripts/run_full_evaluation.py ...

# Or disable netem for testing
# Edit scripts/run_full_evaluation.py, set netem config to empty
```

### Out of Memory
**Problem:** 180 × 20 = 3600 handshakes in memory

**Solution:** Reduce trials per condition
```bash
# Edit scripts/run_full_evaluation.py, in run_condition():
# Change trials=self.config["execution"]["trials_per_condition"]
# to trials=5  (for quick test)
```

---

## What Gets Written

### Main Output
```
results/
├── eval_results.csv              (180 rows, 30 columns)
├── eval_summary.csv              (aggregated statistics)
├── selection_distribution.csv    (what did adaptive pick?)
├── adaptive_vs_static.csv        (comparison table)
└── failure_analysis.csv          (errors categorized)
```

### Per-Condition Details
```
results/
├── latency_001.csv               (20 trial latencies)
├── latency_002.csv
├── ...
├── latency_180.csv
├── client_001.txt                (raw OpenSSL output)
├── client_002.txt
├── ...
├── client_180.txt
├── audit_001.jsonl               (selector decision log, adaptive only)
├── audit_002.jsonl
├── ...
├── audit_045.jsonl               (stops at last adaptive condition)
```

Total files: ~100-120 (results + 180 latency CSVs + 180 client outputs + 45 audits)

---

## What Each CSV Column Means

### eval_results.csv

| Column | Meaning | Example |
|--------|---------|---------|
| run_id | Condition number | "001" |
| timestamp | When run | "2025-01-14T10:30:45.123456" |
| strategy | Tested strategy | "adaptive" \| "classical" \| "hybrid" \| "pqc_only" |
| scenario | Network condition | "normal" \| "high_rtt" \| "high_jitter" \| "high_cpu" \| "packet_loss" |
| policy | Selection policy | "latency" \| "balanced" \| "security" |
| security_floor | Minimum security | "l1" \| "l3" \| "l5" |
| ml_enabled | ML models loaded | true \| false |
| priors_enabled | SUPERCOP priors loaded | true \| false |
| candidate_id | Selected group | "pqc_mlkem768" \| "classical_x25519" \| ... |
| mode | Mode class | "pqc" \| "classical" \| "hybrid" |
| intended_group | What we wanted to negotiate | "mlkem768" |
| negotiated_group | What TLS negotiated | "mlkem768" |
| group_match | Did negotiation succeed? | true \| false |
| latency_mean_ms | Average handshake time | 25.45 |
| latency_p50_ms | Median handshake time | 24.32 |
| latency_p95_ms | 95th percentile | 35.89 |
| handshake_bytes | TLS handshake size | 3681 |
| cpu_user_s | CPU user time | 1.23 |
| cpu_sys_s | CPU system time | 0.45 |
| max_rss_kb | Peak memory | 8192 |
| success_rate | Fraction of trials succeeded | 0.95 |
| trials | Number of trials | 20 |
| selector_audit_path | Path to audit log | "results/audit_001.jsonl" |
| raw_latency_file | Path to latency details | "results/latency_001.csv" |
| pcap_path | Path to packet capture | "results/traffic_001.pcap" |
| client_output_path | Path to TLS output | "results/client_001.txt" |
| error | Error message if failed | null |
| notes | Additional context | "Selected MLKEM768 for balanced policy (reason: ...)" |

---

## Expected Results (Rough Estimates)

**Adaptive Strategy Performance:**
- Average latency: 20-30 ms (local host)
- Negotiation match: > 95% (should be near 100%)
- Primary selections:
  - latency policy: Mostly X25519 (classical)
  - balanced policy: Mix of hybrid + PQC
  - security policy: Mostly MLKEM768/1024 (PQC)

**Static Baselines:**
- Classical (X25519): Fastest (~15-20 ms) but no PQC
- Hybrid (X25519+MLKEM768): Medium (~30-40 ms) with PQC
- PQC-only (MLKEM768): Slowest (~35-45 ms) but most secure

**Network Stress Impact:**
- normal: Baseline latency
- high_rtt: +100 ms (intercontinental simulation)
- high_jitter: Increased P95 but similar mean
- high_cpu: Minimal impact (client-side overhead)
- packet_loss: Possible retransmissions, higher P95

---

## For the Exam

1. **Run evaluation** → Get real results
2. **Aggregate** → Generate summary tables
3. **Analyze** → Compare adaptive vs. baselines
4. **Plot** (optional) → Visualize latency, selection distribution
5. **Write up** → "Evaluation results show adaptive selector outperforms baselines by X% with Y% PQC adoption"

All data is real, reproducible, honest.

---

## Questions?

See [FRAMEWORK_COMPLETION_SUMMARY.md](FRAMEWORK_COMPLETION_SUMMARY.md) for detailed technical documentation.

