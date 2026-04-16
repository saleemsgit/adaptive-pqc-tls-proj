# Dashboard Quick Start

## Launch the Enhanced Dashboard

```bash
wsl bash -c "
cd ~/pqc_bench
source .venv/bin/activate
streamlit run scripts/ipd_dashboard.py
"
```

This will open a Streamlit dashboard at **http://localhost:8501** in your browser.

## What You'll See

### 1. **TLS Results Tab**
   - View baseline measurements from `master_runs.csv`
   - See latency, bytes, and CPU time per KEM
   - Baseline for comparison

### 2. **TLS ↔ KEM Join Tab**
   - See how TLS performance correlates with KEM compute cycles
   - Joined data showing relationship between benchmarks

### 3. **Adaptive Demo Tab**
   - **Interactive:** Select policy (latency/balanced/security), security mode (L1/L3/L5)
   - **Run live:** Click "Execute" to run real TLS handshakes
   - See how selector behaves in real-time

### 4. **SUPERCOP Summary Tab**
   - View SUPERCOP KEM benchmark data
   - Best choices by performance/security level

### 5. **🆕 Evaluation Matrix Tab** ⭐
   - **Summary:** Aggregated results from 160 experimental runs
   - **Raw data:** All 4 methods × 4 conditions × 10 reps
   - **Filtering:** Select which methods/conditions to view
   - **Metrics:** Compare P95 latency, bytes, success rate

### 6. **🆕 Security Tests Tab** ⭐
   - **Floor Compliance:** Verify L1/L3/L5 are enforced
   - **Downgrade Resistance:** See test results
   - Shows which tests PASSED/FAILED

### 7. **🆕 ML Validation Tab** ⭐
   - **Model Report:** View cost model accuracy metrics
   - **Prediction Scatter:** See predicted vs actual bytes
   - **Feature Importance:** Which features drive predictions

### 8. **Evaluation Plots** (Bottom)
   - **Figure 1:** P95 Latency across methods & conditions
   - **Figure 2:** Bytes per handshake comparison
   - **Figure 3:** Pie charts of adaptive selector choices

---

## Before First Launch

Make sure you have Streamlit installed:

```bash
cd ~/pqc_bench
source .venv/bin/activate
pip install streamlit
```

---

## Workflow: Generate Data → View in Dashboard

```bash
# Step 1: Run evaluation matrix (generates eval_runs.csv, eval_summary.csv)
cd ~/pqc_bench && source .venv/bin/activate
python3 scripts/run_matrix.py           # ~20-40 min

# Step 2: Generate plots (creates PNG files)
python3 scripts/plot_eval.py            # ~1 min

# Step 3: Run security tests
python3 scripts/security_tests.py       # ~2 min

# Step 4: ML validation
python3 scripts/ml_validate.py          # ~1 min

# Step 5: Launch dashboard
streamlit run scripts/ipd_dashboard.py
# → Opens http://localhost:8501
```

---

## Tips

1. **Refresh browser** (F5) after running new evaluation scripts to see updated data
2. **Use filters** in Evaluation Matrix tab to focus on specific methods/conditions
3. **Export plots** by clicking camera icon in top-right of each plot
4. **Download data** by clicking table menu (three dots) to export CSV

---

## For Thesis Presentation

You can **screencap the dashboard** to show:
- Real evaluation results
- Security validation passing
- Adaptive selector in action (Adaptive Demo tab)
- Comparison plots

Example: "As shown in the dashboard, the adaptive selector achieves comparable performance to static baselines..."

---

**Ready to explore!** 🚀
