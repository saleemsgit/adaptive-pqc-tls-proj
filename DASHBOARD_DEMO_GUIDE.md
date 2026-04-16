# 📊 Dashboard Demo - Complete Guide

## The Problem Being Solved

**Traditional TLS:** Static KEM choice - same algorithm for all network conditions  
**Adaptive TLS:** Dynamic KEM choice - different algorithm for different conditions

This dashboard shows the **adaptive selector** in action.

---

## How to Launch

### Method 1: From WSL Terminal (Recommended)
```bash
cd ~/pqc_bench
source .venv/bin/activate
streamlit run scripts/ipd_dashboard.py
```

### Method 2: From Windows PowerShell
```powershell
wsl bash -c "cd /home/saleem/pqc_bench && source .venv/bin/activate && streamlit run scripts/ipd_dashboard.py"
```

**Expected Output:**
```
  You can now view your Streamlit app in your browser.

  Local URL: http://localhost:8501
  Network URL: http://XXX.XXX.XXX.XXX:8501
```

Then open browser to: **http://localhost:8501**

---

## Understanding the 5 Tabs

### Tab 1: TLS Results
**What:** Raw benchmark data from TLS connections  
**Data:** `results/master_runs.csv`  
**Shows:**
- Latency per KEM (mean ± std)
- Bytes per handshake
- Success rates

**Key Insight:** Different KEMs have different costs
- x25519: 17.5ms, 2379 bytes (fast, smaller)
- mlkem512: 22.3ms, 2868 bytes (moderate)
- mlkem768: 29.5ms, 3681 bytes (slower)
- mlkem1024: 41.3ms, 5061 bytes (slowest, safest)

---

### Tab 2: TLS ↔ KEM Join
**What:** How TLS negotiation maps to KEM selection  
**Data:** `results/uc04_tls_vs_kem_join.csv`  
**Shows:** Cross-tabulation of negotiated TLS groups vs selected KEMs

**Key Insight:** Selector successfully chose diverse KEMs across different TLS contexts

---

### Tab 3: Interactive Adaptive Selector ⭐ **MAIN DEMO**
**What:** Real-time KEM selection based on your inputs  
**How to Use:**

#### Step 1: Set Policy
- **latency** → Optimizes for speed (prefers x25519)
- **balanced** → Compromise (x25519_mlkem512 or mlkem768)
- **security** → Optimizes for safety (prefers mlkem1024)

#### Step 2: Set Security Floor
- **L1** → Classical OK (can use x25519)
- **L3** → PQC minimum (mlkem768/mlkem1024 only)
- **L5** → PQC only (mlkem1024 only)

#### Step 3: Configure Network
- **RTT:** Network latency (1-500 ms)
  - Higher RTT makes latency more important
- **Jitter:** Network variability (0-200 ms)
  - Higher jitter adds penalty (15% at jitter > 30ms)

#### Step 4: Set CPU Load
- **CPU Load:** Background load multiplier (0-4)
  - Each unit adds 10% to duration cost

#### Step 5: Click "🚀 Run Adaptive Selector"

**See the Result:**
```
Policy: LATENCY | Floor: L1 | RTT: 50ms | Jitter: 5ms | Load: 1.0
🏆 SELECTED KEM: x25519
├─ Duration cost: 18.3ms
├─ Bytes cost: 2379
├─ Security level: 1/4
└─ Why: Lowest latency + satisfies L1 floor

Candidates (scored):
1. x25519           [SELECTED] ← Lowest cost score
2. mlkem512          
3. mlkem768          
4. mlkem1024         
```

---

### Tab 4: SUPERCOP Summary
**What:** Reference implementation costs (from academic benchmark suite)  
**Data:** `results/supercop_best_kem_*.csv`  
**Shows:** Cycle counts per KEM from SUPERCOP database

**Key Insight:** Validates our hardcoded cost functions are realistic

---

### Tab 5: ML Validation
**What:** Trained ML models and their accuracy  
**Data:** `models/cost_models_report.json`  
**Shows:**
- **Bytes Model:** R² = 0.992-1.0 (excellent prediction)
- **Duration Model:** R² = 0.0655-0.0819 (weak, documented honestly)

**Key Insight:** We can predict bytes perfectly, but duration is noisy (depends on many factors outside TLS packets)

---

## Live Demo Script (For Examiners)

### Setup (1 min)
```
"Let me demonstrate the adaptive KEM selector. 
I have 5 tabs: TLS Results, Join Analysis, Interactive Selector, SUPERCOP, and ML Validation.

The key tab is #3 - the Interactive Selector. It shows how the choice adapts."
```

### Demo 1: Policy Matters (2 min)
```
[Set policy to LATENCY, floor L1, RTT 50ms]
"In latency mode, the selector chooses x25519 - fastest option."

[Change policy to SECURITY, keep everything else]
"Now in security mode, it jumps to mlkem1024 - most robust quantum protection."

[Change to BALANCED]
"Balanced mode picks a hybrid - balances speed and security."

This is ADAPTIVE - same network, different choice based on policy.
```

### Demo 2: Security Floor Constraint (2 min)
```
[Set policy LATENCY, floor L5, RTT 50ms]
"I've raised the security floor to L5 - post-quantum mandatory.
Now mlkem1024 is the ONLY option, even though policy prefers latency.

The floor acts as a hard constraint - no compromise on security requirements."
```

### Demo 3: Network Conditions Matter (2 min)
```
[Set policy LATENCY, floor L1, RTT 1ms]
"With very low latency network, x25519 is still best."

[Increase RTT to 500ms]
"With high latency network, the selection changes:
- Duration cost dominates
- Still prefers faster algorithms
- But network delay is already so high that algorithm choice matters less"
```

### Demo 4: CPU Load Penalty (1 min)
```
[Set policy LATENCY, floor L1, RTT 50ms, CPU Load 4.0]
"Under high CPU load, all KEMs are slower.
Selection prefers x25519 (fastest) even more strongly.

The selector trades off: can you afford the slowest algorithm?"
```

### Wrap-up (1 min)
```
"This is what 'adaptive' means:
✓ Same algorithm doesn't work for all conditions
✓ Selector considers: policy goals, security floor, network state, system load
✓ Makes BEST trade-off decision for current context

Questions?"
```

---

## Expected Output Examples

### Example 1: Latency Mode, L1 Floor
```
Policy: latency | Floor: L1 | RTT: 50ms | Jitter: 5ms | CPU: 1.0

CANDIDATES SCORED:
1. x25519           [17.6ms, 2379B]  SELECTED ⭐
2. mlkem512         [23.4ms, 2868B]  +32% slower
3. mlkem768         [31.2ms, 3681B]  +77% slower
4. mlkem1024        [45.4ms, 5061B]  +158% slower

SELECTION: x25519
├─ Reason: Lowest cost (17.6ms)
├─ Satisfies: L1 classical OK ✓
└─ Policy: Latency-optimized ✓
```

### Example 2: Security Mode, L3 Floor
```
Policy: security | Floor: L3 | RTT: 50ms | Jitter: 5ms | CPU: 1.0

CANDIDATES SCORED:
1. mlkem768         [31.4ms, 3681B]
2. mlkem1024        [45.6ms, 5061B]  SELECTED ⭐

SELECTION: mlkem1024
├─ Reason: Highest security level (L4)
├─ Satisfies: L3 post-quantum ✓
├─ Policy: Security-optimized ✓
└─ Trade-off: 45.6ms (acceptable for PQC)
```

### Example 3: Balanced Mode, L3 Floor, High Jitter
```
Policy: balanced | Floor: L3 | RTT: 50ms | Jitter: 100ms | CPU: 1.0

CANDIDATES SCORED:
1. mlkem768         [32.1ms, 3681B] -jitter +15%  SELECTED ⭐
2. mlkem1024        [47.1ms, 5061B] -jitter +15%

SELECTION: mlkem768
├─ Reason: Balance of speed (32ms) and security (L3)
├─ Satisfies: L3 post-quantum ✓
├─ Policy: Balanced ✓
├─ Jitter penalty: +15% applied
└─ Trade-off: Accepts 32ms for PQC without highest level
```

---

## Troubleshooting

### "Could not load models: No module named '_loss'"
**Status:** ✅ EXPECTED, NOT A PROBLEM  
**Why:** sklearn version incompatibility  
**Impact:** None - Tab 3 uses built-in costs, not ML models  
**Solution:** Ignore the warning, proceed with demo

### Dashboard loads but page is blank
1. Wait 5 seconds (Streamlit needs time)
2. Refresh browser (Ctrl+R)
3. Check console: Look for Python errors
4. Restart: Kill (Ctrl+C) and rerun

### "localhost:8501 refused to connect"
1. Check streamlit started: Should see "Local URL: http://localhost:8501"
2. Wait 5 seconds
3. Try http://localhost:8502 if 8501 is busy
4. Check firewall (should be OK for localhost)

### Can't find project files
**From PowerShell:**
```powershell
wsl bash -c "ls -la /home/saleem/pqc_bench/results/"
```

**From WSL:**
```bash
ls -la ~/pqc_bench/results/
```

Should show:
```
master_runs.csv
uc04_tls_vs_kem_join.csv
supercop_kem_cycles_wide_with_sizes.csv
selector_audit.jsonl
...
```

---

## Success Checklist

Before your exam, verify:

- [ ] Dashboard starts without errors
- [ ] All 5 tabs load (even if some show "Missing" is OK)
- [ ] Tab 3 interactive selector works
- [ ] Can change policy and see KEM selection change
- [ ] Can adjust RTT/jitter and see effects
- [ ] Results display with scoring breakdown
- [ ] You can explain why each KEM was/wasn't selected

---

**Status:** ✅ Dashboard Ready for Exam  
**Last Updated:** 2026-04-16  
**Examiners Should See:** Interactive selector adapting to policy, floor, and network conditions
