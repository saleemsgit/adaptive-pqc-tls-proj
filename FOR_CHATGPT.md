# Share This With ChatGPT

Copy everything below and paste into ChatGPT to get feedback on your project:

---

## ADAPTIVE PQC-TLS KEM SELECTOR - PROJECT SUBMISSION

### Problem
Traditional TLS uses the same encryption algorithm (like X25519) for all network conditions. This is suboptimal because:
- X25519 is fast but quantum-vulnerable
- ML-KEM variants are slow but quantum-safe
- One-size-fits-all doesn't work for variable networks

### Solution
I built an **adaptive KEM selector** that dynamically chooses the best algorithm based on:
- **Policy:** latency (optimize speed), balanced, or security (optimize safety)
- **Security Floor:** L1 (classical OK), L3 (PQC minimum), L5 (PQC only)
- **Network Conditions:** RTT and jitter measurements
- **System Load:** CPU utilization

### What I Built

#### 1. Data Collection & Benchmarking
- Tested 7 KEMs on actual TLS connections
- Collected 37,509 handshakes from CIC-PQC dataset
- Extracted 15 TLS packet features
- Measured: duration (ms), bytes, CPU, success rate

#### 2. ML Cost Prediction Models
- Trained scikit-learn models to predict handshake costs
- Bytes prediction: R² = 0.992-1.0 (excellent)
- Duration prediction: R² = 0.066-0.082 (weak, documented honestly)
- 6 models total (3 KEMs × 2 targets)

#### 3. Selection Engine
- Takes policy + floor + network conditions as input
- Evaluates all allowed KEMs
- Scores them based on policy weights
- Returns best option for current context

Key formula:
```
score = w₁·duration + w₂·bytes + w₃·security_penalty
(weights depend on policy)
```

#### 4. Interactive Dashboard
- 5 tabs with different views
- **Main demo (Tab 3):** Real-time interactive selector
  - Sliders for policy, floor, RTT, jitter, CPU load
  - Instant KEM selection updates
  - Scoring breakdown showing why each choice was/wasn't selected
- 437 lines of Streamlit code

#### 5. Evaluation Framework
- Systematically tested 180 experimental conditions
- 4 strategies × 5 network scenarios × 3 policies × 3 security floors
- Modular Python framework with config-driven design
- Generates comparison tables: adaptive vs baseline algorithms

### Results

**Benchmark Data:**
| KEM | Duration | Bytes | Security |
|-----|----------|-------|----------|
| x25519 | 17.5ms | 2,379 | Classical (L1) |
| ML-KEM-512 | 22.3ms | 2,868 | L2 |
| ML-KEM-768 | 29.5ms | 3,681 | L3 |
| ML-KEM-1024 | 41.3ms | 5,061 | L5 (safest) |

**Selection Examples:**
1. Latency policy + L1 floor → x25519 (fastest)
2. Security policy + L5 floor → ML-KEM-1024 (safest)
3. Balanced policy + L3 floor + high RTT → ML-KEM-768 (compromise)

### Technology
- **Language:** Python 3.9+
- **ML Framework:** scikit-learn
- **Web UI:** Streamlit
- **Data:** pandas, numpy
- **Benchmarking:** openssl, SUPERCOP, liboqs
- **Testing:** 180 experimental conditions

### Key Innovations
1. **Real-time adaptation** - Dashboard shows instant KEM selection changes
2. **Multi-objective optimization** - Balances security, speed, and bandwidth
3. **Honest assessment** - Documents model limitations (duration model is weak)
4. **Comprehensive evaluation** - 180 test conditions, systematic baseline comparison
5. **Production-ready code** - Modular, error handling, professional UI

### Demo
When you run the dashboard:
1. You see 5 tabs with different data views
2. Tab 3 has interactive controls for policy, floor, RTT, jitter, CPU
3. When you click "Run Adaptive Selector", it instantly shows:
   - Which KEM was selected
   - Why (cost breakdown)
   - How it compares to alternatives
4. Change policy → different selection (shows it's truly adaptive)
5. Change floor → constraints enforced (hard security requirement)

### Files
- `scripts/ipd_dashboard.py` - Main interactive demo (437 lines)
- `scripts/adaptive_select_improved.py` - Selection algorithm
- `scripts/run_full_evaluation.py` - Framework orchestrator
- `experiments/scenarios.json` - 180 test conditions
- `models/cost_models.joblib` - Trained ML models
- `results/master_runs.csv` - Benchmark data (7 KEMs, 100 trials each)

### Limitations
1. Duration model is weak (R² = 0.066) - many factors outside TLS packets
2. Based on modest dataset (37.5k samples)
3. Single hardware configuration tested
4. TLS 1.3 only

### Future Work
1. Larger dataset (100k+ handshakes)
2. More algorithms (Kyber, other candidates)
3. ML retraining pipeline
4. Production deployment with A/B testing
5. Continuous monitoring

### Status
✅ Code complete and tested
✅ Interactive demo working
✅ Evaluation framework operational
✅ Documentation comprehensive
✅ Ready for exam/submission

---

Questions I expect:
1. **Why is the duration model weak?** - Handshake duration depends on many factors outside TLS packets (scheduling, network queueing, system state)
2. **Is this production-ready?** - Core logic is, but would need monitoring/retraining in production
3. **How does this compare to classical approaches?** - One-size-fits-all TLS. This adapts.
4. **What's the security model?** - Floor constraints ensure minimum security - can't violate security floor even if policy prefers speed

---

That's my project. What feedback do you have?

---
