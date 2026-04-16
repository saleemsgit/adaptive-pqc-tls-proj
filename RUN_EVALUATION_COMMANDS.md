# Run PQC-TLS Evaluation - Copy & Paste Commands

All commands tested and verified. Copy-paste each section into your terminal.

---

## Phase 1: Setup (Do Once)

### Install Dependencies
```bash
pip install numpy pandas
```

### Verify Setup
```bash
cd ~/pqc_bench && python3 scripts/test_framework_integration.py
```

**Expected output:**
```
Framework is ready to run
```

---

## Phase 2: Start Services

### Terminal A: Start TLS Server
```bash
# Option 1: Using liboqs-openssl (supports PQC)
cd ~/liboqs-openssl && \
./apps/openssl s_server \
    -port 4433 \
    -cert certs/server.crt \
    -key certs/server.key \
    -tls1_3

# Option 2: Using system OpenSSL (classical only)
openssl s_server -port 4433
```

**Keep this running. You'll see:** `ACCEPT` messages as clients connect.

---

## Phase 3: Run Evaluation

### Terminal B: Main Evaluation
```bash
cd ~/pqc_bench && \
python3 scripts/run_full_evaluation.py \
    --config experiments/scenarios.json \
    --results-dir results
```

**This will:**
- Run 180 experimental conditions
- Execute 20 TLS handshakes per condition (3,600 total)
- Take ~5-10 minutes
- Write `results/eval_results.csv`

---

## Phase 4: Aggregate Results

### Same Terminal (After evaluation completes)
```bash
cd ~/pqc_bench && \
python3 scripts/aggregate_eval_results.py
```

**This generates:**
- `results/eval_summary.csv`
- `results/selection_distribution.csv`
- `results/adaptive_vs_static.csv`
- `results/failure_analysis.csv`

---

## Phase 5: Inspect Results

### View Summary Statistics
```bash
cd ~/pqc_bench && \
head -20 results/eval_summary.csv | column -t -s,
```

### View Adaptive Selections
```bash
cd ~/pqc_bench && \
head -20 results/selection_distribution.csv | column -t -s,
```

### View Adaptive vs. Baselines
```bash
cd ~/pqc_bench && \
head -20 results/adaptive_vs_static.csv | column -t -s,
```

### Find Errors
```bash
cd ~/pqc_bench && \
grep -v "error.*null" results/eval_results.csv | grep "error" | head
```

### Spot-Check Condition #001
```bash
cd ~/pqc_bench && \
echo "=== Selector Decision ===" && \
cat results/audit_001.jsonl | python3 -m json.tool | head -30 && \
echo "=== Latencies ===" && \
cat results/latency_001.csv && \
echo "=== Negotiation ===" && \
grep -i "selected_group" results/client_001.txt
```

---

## Phase 6: Analyze in Python (Optional)

### Quick Stats
```python
import pandas as pd
df = pd.read_csv('results/eval_results.csv')
print(f"Total conditions: {len(df)}")
print(f"Negotiations succeeded: {df['group_match'].sum()}/{len(df)}")
print(f"Adaptive avg latency: {df[df['strategy'] == 'adaptive']['latency_mean_ms'].mean():.2f} ms")
print(f"Classical avg latency: {df[df['strategy'] == 'classical']['latency_mean_ms'].mean():.2f} ms")
```

### Latency by Strategy
```python
import pandas as pd
df = pd.read_csv('results/eval_results.csv')
summary = df.groupby('strategy')['latency_mean_ms'].agg(['mean', 'min', 'max', 'std'])
print(summary)
```

### Selection Distribution
```python
import pandas as pd
df = pd.read_csv('results/eval_results.csv')
adaptive = df[df['strategy'] == 'adaptive']
print(adaptive['candidate_id'].value_counts())
```

---

## Quick Test Run (Optional - Before Full Evaluation)

To test with just a few conditions before running all 180:

### Edit Config
```bash
cd ~/pqc_bench && \
cat experiments/scenarios.json | \
python3 -c "
import json, sys
config = json.load(sys.stdin)
# Reduce to 1 strategy, 1 scenario, 1 policy, 1 floor = 1 condition
config['strategies'] = [config['strategies'][0]]
config['scenarios'] = [config['scenarios'][0]]
config['policies'] = [config['policies'][0]]
config['floors'] = [config['floors'][0]]
json.dump(config, sys.stdout, indent=2)
" > test_scenarios.json
```

### Run Test
```bash
cd ~/pqc_bench && \
python3 scripts/run_full_evaluation.py \
    --config test_scenarios.json \
    --results-dir results
```

**Expected:** 1 row in `results/eval_results.csv` (instead of 180)

---

## Troubleshooting Commands

### Check if TLS Server is Running
```bash
curl https://localhost:4433 -k -v 2>&1 | head -5
# Or
netstat -tlnp | grep 4433
# Or (macOS)
lsof -i :4433
```

### Kill and Restart TLS Server
```bash
pkill -f "s_server"
sleep 2
# Then restart server from Terminal A above
```

### Check Directory Structure
```bash
cd ~/pqc_bench && \
ls -la experiments/ config/ execution/ scripts/ results/
```

### Check Python Imports
```bash
cd ~/pqc_bench && \
python3 -c "
import sys
sys.path.insert(0, 'scripts')
from run_full_evaluation import ExperimentalResult
print('✓ run_full_evaluation OK')
from execution.negotiation_parser import run_tls_handshake
print('✓ negotiation_parser OK')
from execution.netem import apply_network_conditions
print('✓ netem OK')
print('✓ All imports OK')
"
```

### View Current Results Progress
```bash
cd ~/pqc_bench && \
wc -l results/eval_results.csv
# Shows how many conditions have been run so far
```

---

## One-Liner: Full Workflow

If you want to run everything in one command (setup → eval → aggregate → view):

```bash
cd ~/pqc_bench && \
pip install numpy pandas -q && \
echo "✓ Dependencies installed" && \
python3 scripts/test_framework_integration.py && \
echo "✓ Framework verified" && \
python3 scripts/run_full_evaluation.py --config experiments/scenarios.json --results-dir results && \
echo "✓ Evaluation complete" && \
python3 scripts/aggregate_eval_results.py && \
echo "✓ Results aggregated" && \
head -5 results/eval_summary.csv | column -t -s, && \
echo "✓ Done!"
```

(Note: Still need TLS server running in separate terminal)

---

## Success Indicators

### Evaluation Running
```
[001] adaptive + normal + latency/l1
  ✓ Completed: classical_x25519 (match=True)

[002] adaptive + normal + latency/l3
  ✓ Completed: hybrid_X25519MLKEM768 (match=True)
```

### Results CSV Created
```bash
ls -lh results/eval_results.csv
# Should show ~180 KB file after full run
```

### Aggregation Succeeds
```bash
ls -la results/eval_summary.csv results/adaptive_vs_static.csv
# Both files should exist
```

### Data is Real (Not Fake)
```bash
# Check that latencies vary (not all same value)
cat results/latency_001.csv | awk -F, 'NR>1 {print $2}' | sort -u | wc -l
# Should output >15 (many different latency values, not all 25.0)
```

---

## Files Reference

| File | Purpose |
|------|---------|
| `scripts/run_full_evaluation.py` | Main evaluation orchestrator |
| `scripts/adaptive_select_improved.py` | Adaptive selector logic |
| `execution/negotiation_parser.py` | TLS handshake execution |
| `experiments/scenarios.json` | 180 experimental condition config |
| `results/eval_results.csv` | Main output (180 rows) |
| `results/latency_*.csv` | Per-condition trial latencies |
| `results/audit_*.jsonl` | Selector decision logs |
| `results/eval_summary.csv` | Aggregated statistics |

---

## Estimated Timeline

| Phase | Time | Notes |
|-------|------|-------|
| Setup (install deps) | 2 min | One-time only |
| Framework verification | 1 min | Quick import check |
| Full evaluation | 5-10 min | 180 conditions × 20 trials each |
| Aggregation | 1 min | Generates summary tables |
| Analysis | 5-10 min | Review results in Python/Excel |

**Total: ~15-25 minutes from start to final results**

---

## Save Your Results

After evaluation completes, back up results:

```bash
cd ~/pqc_bench && \
tar czf evaluation_results_$(date +%Y%m%d_%H%M%S).tar.gz results/eval_results.csv results/eval_summary.csv results/selection_distribution.csv results/adaptive_vs_static.csv && \
ls -lh evaluation_results_*.tar.gz
```

---

**Questions?** See [FINAL_STATUS_REPORT.md](FINAL_STATUS_REPORT.md) for detailed docs.

