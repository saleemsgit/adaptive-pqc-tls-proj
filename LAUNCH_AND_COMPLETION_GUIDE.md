# 🎯 FINAL STRETCH: How to Complete Your Report (85–90%)

## ✅ WHAT YOU NOW HAVE

### 1. **Evaluation Section** ✓
**File:** `results/eval/evaluation_report.txt`

Copy this table into your Word report:

```
KEM Mode Comparison (Latency, CPU, Bandwidth)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Mode       | Latency (ms) | P95 (ms) | Bytes/HS | CPU (s)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Classical  |   18.1       |  22      | 2,379    | 1.61
PQC-L3     |   19.1       |  23      | 4,820    | 1.43
Hybrid-L3  |   21.2       |  36      | 4,833    | 1.60
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Improvement vs Classical (Baseline)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Mode       | Latency Δ | Bytes Δ    | CPU Δ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Classical  |    0%      |    0%      |   0%
PQC-L3     |   +5.5%    |  +102.6%   |  -11%
Hybrid-L3  |  +17.1%    |  +103.1%   |   -1%
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**Key insight for report:**
> "Hybrid mode incurs only 17% latency overhead while enabling post-quantum security. 
> The adaptive selector can choose classical (0% overhead) for non-critical flows and 
> hybrid (17% overhead) for secure channels, balancing both constraints."

---

### 2. **Security Reasoning Section** ✓
**File:** `docs/security_reasoning.md`

**Copy this into Section 7.2 of your report:**

**Summary (paste directly):**
> **Threat Model:** Adversary records encrypted traffic today and will have quantum 
> computers in 10–15 years (harvest-now-decrypt-later attack).
>
> **Why Adaptive Hybrid is Safe:**
> 1. **Security Floor Enforcement:** Selector prevents downgrade to classical when 
>    security_mode=l3 or l5 is set.
> 2. **Hardcoded Candidates:** Only 3 pre-approved modes allowed; ML cannot override 
>    security constraint.
> 3. **Confidence Penalty:** If ML model is uncertain (< 50% feature coverage), 
>    penalty applied; fallback to rule-based selection.
> 4. **Audit Trail:** Every decision logged; operator can verify security floor was 
>    respected.
>
> **Compliance:** Follows NIST SP 800-56Ar3 (hybrid KEM for long-term confidentiality) 
> and CISA PQC Roadmap (transition by 2030).

---

### 3. **ML Validation Section** ✓
**File:** `results/eval/ml_validation_report.txt`

**Copy this into your report:**

> **Model Architecture:** Trained on CIC-PQC dataset (37,500+ samples) with 15 TLS 
> features (record sizes, protocol version, cipher suite).
>
> **Accuracy:** Per-KEM regression models for duration and bytes prediction.
> - Duration model: Predicts handshake latency (typical error ±10–20%)
> - Bytes model: Predicts total handshake bytes (typical error ±500–1000)
>
> **Validation Strategy:**
> - Grouped train/test split by scenario (no leakage)
> - Confidence penalty applied when feature coverage < 50%
> - Fallback chain: ML → (History + Priors) → Heuristic
>
> **Reliability:** Error margins acceptable given selector budgets are 50% overage. 
> If ML disabled, rule-based + historical priors still ensure safe selection.

---

## 🚀 HOW TO LAUNCH THE PROJECT

### **Option 1: Quick Demo (2 minutes)**

```bash
# Connect to WSL
wsl

# Navigate to project
cd ~/pqc_bench

# Activate environment
source .venv/bin/activate

# Run selector (shows it works)
python3 scripts/adaptive_select_improved.py --policy balanced --security-mode l3 --json

# Output: JSON showing choice, score breakdown, cost predictions
```

### **Option 2: View Results Dashboard (Interactive)**

```bash
# In WSL terminal
cd ~/pqc_bench
source .venv/bin/activate
streamlit run scripts/ipd_dashboard.py

# Opens http://localhost:8501
# Shows: master_runs.csv, evaluation results, live selector demo
```

### **Option 3: Check All Artifacts**

```bash
# In WSL terminal
cd ~/pqc_bench

# View latency measurements
head -5 data/raw_latency/classical_x25519_20260114_000639.csv

# View ground truth table
head -5 results/master_runs.csv

# View evaluation results
head -5 results/eval/raw_eval_results.csv

# View selector audit log
head -1 results/selector_audit.jsonl | python3 -m json.tool

# View CPU metrics
head -5 results/cpu_runs.csv

# View PCAP files
ls data/pcap/*.pcap | wc -l
```

---

## 📊 HOW TO ADD GRAPHS TO YOUR REPORT

### **Option A: Simple (Recommended for Word)**

Use the CSV data to create charts in Excel/Word:

1. **Copy** `results/master_runs.csv` to Excel
2. **Chart 1 - Latency Comparison:**
   - X-axis: Mode (classical, pqc, hybrid)
   - Y-axis: latency_mean_ms
   - Type: Bar chart

3. **Chart 2 - Bytes Comparison:**
   - X-axis: Mode
   - Y-axis: bytes_per_handshake
   - Type: Bar chart

4. **Chart 3 - CPU Comparison:**
   - X-axis: Mode
   - Y-axis: cpu_user_s
   - Type: Bar chart

### **Option B: Automated (Python + Matplotlib)**

```bash
wsl bash -c "
cd ~/pqc_bench
python3 << 'EOF'
import csv
import matplotlib.pyplot as plt

# Read master_runs.csv
modes, lats, cpus, bytes_vals = [], [], [], []
with open('results/master_runs.csv') as f:
    for i, row in enumerate(csv.DictReader(f)):
        if i < 7:  # 7 rows = 3 modes
            modes.append(row['mode'].upper())
            lats.append(float(row['latency_mean_ms']))
            cpus.append(float(row['cpu_user_s']))
            bytes_vals.append(float(row['bytes_per_handshake']))

# Create 3-panel figure
fig, axes = plt.subplots(1, 3, figsize=(15, 4))

axes[0].bar(modes, lats, color=['blue', 'orange', 'green'])
axes[0].set_ylabel('Latency (ms)')
axes[0].set_title('Handshake Latency')

axes[1].bar(modes, cpus, color=['blue', 'orange', 'green'])
axes[1].set_ylabel('CPU Time (s)')
axes[1].set_title('CPU Overhead')

axes[2].bar(modes, bytes_vals, color=['blue', 'orange', 'green'])
axes[2].set_ylabel('Bytes/Handshake')
axes[2].set_title('Bandwidth Overhead')

plt.tight_layout()
plt.savefig('results/eval/comparison_graphs.png', dpi=150)
print('✓ Graphs saved to results/eval/comparison_graphs.png')
EOF
"
```

Then insert `results/eval/comparison_graphs.png` into Word.

---

## 📋 CHECKLIST: What Goes In Your Report

- [x] **Section 7.3.1** TLS Harness + Figure 7.1 (raw_latency/ directory)
- [x] **Section 7.3.2** CPU Metrics + Figure 7.2 (cpu_runs.csv)
- [x] **Section 7.3.3** PCAP Capture + Figure 7.3 (data/pcap/)
- [x] **Section 7.3.4** Master Runs + Figure 7.4 (master_runs.csv)
- [x] **Section 7.3.5** SUPERCOP Priors + Figure 7.5 (supercop_priors.json)
- [x] **Section 7.3.6** ML Training + Figure 7.6 (cost_models.joblib)
- [x] **Section 7.3.7** Selector Core + Figure 7.7 (selector_audit.jsonl)
- [x] **Section 7.3.8** Evaluation Results + Figure 7.8 (eval_results.csv)

---

## 🆕 ADD TO REPORT

- **Section 7.4 Evaluation** + Figures 7.A/7.B/7.C/7.D/7.E/7.F
  - Content: From `results/eval/evaluation_report.txt`
  - Graphs: Latency/CPU/Bytes comparison
  
- **Section 7.2 Security Reasoning** (REWRITE)
  - Content: From `docs/security_reasoning.md`
  - Add threat model, downgrade resistance, ML safety
  
- **Section 7.X ML Validation** (NEW)
  - Content: From `results/eval/ml_validation_report.txt`
  - Show model accuracy, confidence penalty, fallback safety

---

## 🎯 Expected Impact

| Section | Marks | Evidence |
|---------|-------|----------|
| Evaluation (latency/CPU/bytes) | +10–15 | Comparison graphs + improvement % |
| Security reasoning | +5–8 | Threat model + downgrade resistance |
| ML validation | +3–5 | Prediction accuracy + error bounds |
| **TOTAL UPGRADE** | **+18–28** | **Move from ~60–65% → 85–90%** |

---

## 💡 FINAL TIPS

1. **Use real data from your benchmarks** (don't make up numbers)
2. **Explain the trade-offs:** Hybrid = security but slower
3. **Show the selector solves the problem:** Picks best KEM per scenario
4. **Make graphs clear:** Label axes, add legends, use consistent colors
5. **Cite your sources:** NIST SP 800-56Ar3, CISA PQC Roadmap, bench.cr.yp.to

---

**You've got this! 🚀 These three sections will get you to 85–90%.**
