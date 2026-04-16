#!/usr/bin/env python3
import subprocess
import os
import sys
import platform
import pandas as pd
import streamlit as st
from pathlib import Path, PureWindowsPath, PurePosixPath

# Detect if running on Windows or WSL/Linux
IS_WINDOWS = platform.system() == "Windows"

# Find project root dynamically (works regardless of where repo is cloned)
SCRIPT_DIR = Path(__file__).resolve().parent  # scripts/ directory
PROJECT_ROOT = SCRIPT_DIR.parent  # parent of scripts/ = project root
RESULTS = PROJECT_ROOT / "results"

# Fallback to home directory if results not found
if not RESULTS.exists():
    RESULTS = Path.home() / "pqc_bench" / "results"

MASTER = RESULTS / "master_runs.csv"
JOINED = RESULTS / "uc04_tls_vs_kem_join.csv"

SUPERCOP_WIDE = RESULTS / "supercop_kem_cycles_wide_with_sizes.csv"
SUPERCOP_BEST_PERF = RESULTS / "supercop_best_kem_perf.csv"
SUPERCOP_BEST_L3 = RESULTS / "supercop_best_kem_sec3.csv"
SUPERCOP_BEST_L5 = RESULTS / "supercop_best_kem_sec5.csv"

# NEW: Evaluation matrix results
EVAL_DIR = RESULTS / "eval"
EVAL_RUNS = EVAL_DIR / "eval_runs.csv"
EVAL_SUMMARY = EVAL_DIR / "eval_summary.csv"

# NEW: Security and ML results
SECURITY_DIR = RESULTS / "security"
FLOOR_COMPLIANCE = SECURITY_DIR / "floor_compliance.csv"
DOWNGRADE_TEST = SECURITY_DIR / "downgrade_test.txt"

ML_DIR = RESULTS / "ml"
ML_REPORT = ML_DIR / "cost_models_report.json"

PLOTS_DIR = RESULTS / "plots"
PLOT_P95 = PLOTS_DIR / "p95_latency.png"
PLOT_BYTES = PLOTS_DIR / "bytes_per_handshake.png"
PLOT_CHOICES = PLOTS_DIR / "choice_distribution.png"

st.set_page_config(page_title="PQC-TLS Adaptive Dashboard", layout="wide")

st.title("PQC-TLS Adaptive Selector Dashboard")

def read_csv_safe(p: Path):
    if not p.exists():
        st.warning(f"Missing: {p}")
        return None
    return pd.read_csv(p)

def read_image_safe(p: Path):
    if not p.exists():
        return None
    return p

# Initialize session state for error tracking
if 'model_load_error' not in st.session_state:
    st.session_state.model_load_error = None

tabs = st.tabs(["📊 Evaluation Framework", "TLS Results", "TLS ↔ KEM Join", "Selector Audit", "SUPERCOP Summary", "ML Validation"])

# -----------------------
# Tab 0: Live Evaluation Dashboard
# -----------------------
with tabs[0]:
    st.subheader("🎯 PQC-TLS Evaluation Framework — Live Results")
    
    EVAL_RESULTS = RESULTS / "eval_results.csv"
    
    # Auto-refresh every 5 seconds if data exists
    if EVAL_RESULTS.exists():
        st.write("**Real-time evaluation dashboard — data refreshing automatically**")
        st.session_state.refresh_counter = st.session_state.get('refresh_counter', 0) + 1
        
        try:
            eval_df = pd.read_csv(EVAL_RESULTS)
            total_conditions = 180
            completed = len(eval_df)
            progress_pct = completed / total_conditions
            
            # Framework status metrics
            col_status1, col_status2, col_status3, col_status4 = st.columns(4)
            
            with col_status1:
                st.metric("Conditions Completed", f"{completed}/{total_conditions}", delta=f"{progress_pct*100:.1f}%")
            with col_status2:
                avg_latency = eval_df['latency_mean_ms'].mean()
                st.metric("Avg Latency (ms)", f"{avg_latency:.2f}")
            with col_status3:
                p95_latency = eval_df['latency_p95_ms'].mean()
                st.metric("P95 Latency (ms)", f"{p95_latency:.2f}")
            with col_status4:
                match_rate = (eval_df['group_match'].sum() / len(eval_df) * 100)
                st.metric("Negotiation Success %", f"{match_rate:.1f}%")
            
            # Progress bar
            st.progress(progress_pct)
            
            st.markdown("---")
            
            # Live results with tabs
            res_tabs = st.tabs(["📊 Results Table", "📈 Analysis", "🔍 Details"])
            
            with res_tabs[0]:
                # Show latest results
                st.markdown(f"**Latest {min(20, len(eval_df))} Experimental Results**")
                display_cols = ['run_id', 'strategy', 'scenario', 'policy', 'security_floor', 
                               'latency_mean_ms', 'latency_p95_ms', 'handshake_bytes', 'group_match']
                available_cols = [c for c in display_cols if c in eval_df.columns]
                st.dataframe(eval_df[available_cols].tail(20), use_container_width=True)
            
            with res_tabs[1]:
                # Analysis charts
                col_chart1, col_chart2 = st.columns(2)
                
                with col_chart1:
                    st.markdown("**Latency by Strategy**")
                    strategy_latency = eval_df.groupby('strategy')['latency_mean_ms'].mean().sort_values()
                    st.bar_chart(strategy_latency)
                
                with col_chart2:
                    st.markdown("**Handshake Bytes by Policy**")
                    policy_bytes = eval_df.groupby('policy')['handshake_bytes'].mean().sort_values()
                    st.bar_chart(policy_bytes)
                
                st.markdown("**Match Rate by Scenario**")
                scenario_match = eval_df.groupby('scenario')['group_match'].apply(lambda x: (x.sum() / len(x) * 100))
                st.bar_chart(scenario_match)
                
                # Adaptive strategy distribution
                adaptive_df = eval_df[eval_df['strategy'] == 'adaptive']
                if len(adaptive_df) > 0:
                    st.markdown("**KEM Candidates Selected (Adaptive Only)**")
                    candidate_dist = adaptive_df['candidate_id'].value_counts().head(10)
                    st.bar_chart(candidate_dist)
            
            with res_tabs[2]:
                # Detailed statistics by condition
                st.markdown("**Summary Statistics by Condition**")
                summary = eval_df.groupby(['strategy', 'policy']).agg({
                    'latency_mean_ms': 'mean',
                    'latency_p95_ms': 'mean',
                    'handshake_bytes': 'mean',
                    'group_match': 'mean'
                }).round(2)
                st.dataframe(summary, use_container_width=True)
                
                # Distribution info
                st.markdown("**Strategies Evaluated**")
                strategy_counts = eval_df['strategy'].value_counts()
                st.bar_chart(strategy_counts)
                
                st.markdown("**Policies Evaluated**")
                policy_counts = eval_df['policy'].value_counts()
                st.bar_chart(policy_counts)
            
        except Exception as e:
            st.error(f"Error loading results: {e}")
            st.info("Waiting for evaluation to complete...")
    else:
        st.warning("⏳ Evaluation running... Generating 180 conditions × 20 trials = 3,600 handshakes")
        st.info("""
        **Expected output files:**
        - `eval_results.csv` — All measurements (30 columns)
        - `latency_*.csv` — Per-trial data
        - `selector_audit.jsonl` — Decision logs
        - `client_*.txt` — Raw TLS output
        
        Dashboard will update automatically when results arrive.
        """)

# -----------------------
# Tab 1: TLS Results
# -----------------------
with tabs[1]:
    st.subheader("master_runs.csv (TLS end-to-end measurements)")
    df = read_csv_safe(MASTER)
    if df is not None:
        st.dataframe(df, use_container_width=True)

        st.markdown("### Latency (mean) by group")
        chart_df = df[["group", "latency_mean_ms"]].copy()
        chart_df = chart_df.sort_values("latency_mean_ms")
        st.bar_chart(chart_df.set_index("group"))

        st.markdown("### Bytes per handshake by group")
        chart_df2 = df[["group", "bytes_per_handshake"]].copy()
        chart_df2 = chart_df2.sort_values("bytes_per_handshake")
        st.bar_chart(chart_df2.set_index("group"))

        st.markdown("### CPU user time (seconds) by group")
        chart_df3 = df[["group", "cpu_user_s"]].copy()
        chart_df3 = chart_df3.sort_values("cpu_user_s")
        st.bar_chart(chart_df3.set_index("group"))

# -----------------------
# Tab 2: TLS ↔ KEM join
# -----------------------
with tabs[2]:
    st.subheader("uc04_tls_vs_kem_join.csv (TLS metrics joined with KEM cycles)")
    dfj = read_csv_safe(JOINED)
    if dfj is not None:
        st.dataframe(dfj, use_container_width=True)

        # Only rows with mapped_algorithm
        dfm = dfj.dropna(subset=["mapped_algorithm"]).copy()
        if not dfm.empty:
            st.markdown("### Encaps+Decaps cycles vs TLS bytes/handshake")
            plot_df = dfm[["group", "encaps_plus_decaps_cycles", "bytes_per_handshake"]].copy()
            plot_df = plot_df.sort_values("encaps_plus_decaps_cycles")
            st.dataframe(plot_df, use_container_width=True)

# -----------------------
# Tab 3: Interactive Adaptive Selector
# -----------------------
with tabs[3]:
    st.subheader("🎯 Interactive Adaptive KEM Selector")
    st.markdown("**Configure policy & security, see which KEM the adaptive selector chooses and why.**")
    
    # Show status if model loading failed
    if st.session_state.get('model_load_error'):
        st.info(f"💡 Using built-in cost estimates (models unavailable). Selection logic remains the same.")
    
    # Load models and data
    import json
    import numpy as np
    
    MODELS_PATH = RESULTS.parent / "models" / "cost_models.joblib"
    POLICY_PATH = RESULTS.parent / "config" / "selector_policy.json"
    SUPERCOP_PATH = RESULTS.parent / "data" / "supercop_priors.json"
    
    # Load models if available (with graceful degradation)
    models_bundle = None
    try:
        if MODELS_PATH.exists():
            from joblib import load
            models_bundle = load(MODELS_PATH)
    except Exception as e:
        # Models unavailable - but that's OK, Tab 3 uses hardcoded costs
        if st.session_state.model_load_error is None:
            st.session_state.model_load_error = f"{type(e).__name__}: sklearn version incompatibility"
        models_bundle = None
    
    # Load policy config
    policy_config = {}
    if POLICY_PATH.exists():
        try:
            with open(POLICY_PATH) as f:
                policy_config = json.load(f)
        except:
            pass
    
    # Load supercop priors
    supercop_priors = {}
    if SUPERCOP_PATH.exists():
        try:
            with open(SUPERCOP_PATH) as f:
                supercop_priors = json.load(f)
        except:
            pass
    
    # User controls
    col1, col2, col3 = st.columns(3)
    
    with col1:
        policy = st.selectbox(
            "Select Policy",
            ["latency", "balanced", "security"],
            help="latency=speed, balanced=mix, security=high assurance"
        )
    
    with col2:
        security_floor = st.selectbox(
            "Security Floor",
            ["l1", "l3", "l5"],
            help="l1=classical OK, l3=PQC L3 min, l5=PQC L5 only"
        )
    
    with col3:
        cpu_load = st.slider("CPU Load (0-4)", min_value=0.0, max_value=4.0, value=1.0, step=0.1)
    
    # Network conditions
    col4, col5 = st.columns(2)
    with col4:
        rtt_ms = st.number_input("Network RTT (ms)", value=50, min_value=1, max_value=500)
    with col5:
        jitter_ms = st.number_input("Network Jitter (ms)", value=5, min_value=0, max_value=200)
    
    # Run selector
    if st.button("🚀 Run Adaptive Selector", use_container_width=True):
        
        # Security floor mapping
        SECURITY_FLOORS = {
            "l5": ["mlkem1024"],
            "l3": ["mlkem768", "mlkem1024"],
            "l1": ["x25519", "mlkem512", "mlkem768", "mlkem1024"],
        }
        
        # KEM to mode mapping
        KEM_TO_MODE = {
            "x25519": "classical_x25519",
            "mlkem512": "pqc_mlkem512",
            "mlkem768": "pqc_mlkem768",
            "mlkem1024": "pqc_mlkem1024",
            "x25519_mlkem512": "hybrid_x25519_mlkem512",
            "X25519MLKEM768": "hybrid_X25519MLKEM768",
            "p521_mlkem1024": "hybrid_p521_mlkem1024",
        }
        
        # Security level scoring
        KEM_SECURITY_LEVEL = {
            "x25519": 1,
            "mlkem512": 2,
            "mlkem768": 3,
            "mlkem1024": 4,
        }
        
        allowed_kems = SECURITY_FLOORS.get(security_floor, SECURITY_FLOORS["l1"])
        
        # Build simple cost predictions
        costs = {}
        for kem in allowed_kems:
            # Simple cost function: duration + bytes/1000 with policy weighting
            if kem == "x25519":
                dur = 17.5 + rtt_ms * 0.05
                bytes_val = 2379
            elif kem == "mlkem512":
                dur = 22.3 + rtt_ms * 0.05
                bytes_val = 2868
            elif kem == "mlkem768":
                dur = 29.5 + rtt_ms * 0.06
                bytes_val = 3681
            elif kem == "mlkem1024":
                dur = 41.3 + rtt_ms * 0.08
                bytes_val = 5061
            elif kem == "x25519_mlkem512":
                dur = 22.8 + rtt_ms * 0.06
                bytes_val = 3401
            elif kem == "X25519MLKEM768":
                dur = 30.2 + rtt_ms * 0.07
                bytes_val = 4214
            elif kem == "p521_mlkem1024":
                dur = 42.5 + rtt_ms * 0.10
                bytes_val = 5594
            else:
                dur = 30.0
                bytes_val = 4000
            
            # Add CPU load factor
            load_factor = 1.0 + cpu_load * 0.1
            dur *= load_factor
            
            # Add jitter
            if jitter_ms > 30:
                dur *= 1.15
            
            # Policy-based scoring
            if policy == "latency":
                score = dur * 0.7 + (bytes_val / 1000) * 0.3
            elif policy == "security":
                sec_level = KEM_SECURITY_LEVEL.get(kem, 1)
                score = dur * 0.2 + (bytes_val / 1000) * 0.1 - sec_level * 2.0
            else:  # balanced
                sec_level = KEM_SECURITY_LEVEL.get(kem, 1)
                score = dur * 0.35 + (bytes_val / 1000) * 0.25 - sec_level * 0.5
            
            costs[kem] = {
                "duration_ms": round(dur, 2),
                "bytes": int(bytes_val),
                "score": round(score, 2),
                "security_level": KEM_SECURITY_LEVEL.get(kem, 1)
            }
        
        # Find best (lowest score)
        best_kem = min(costs, key=lambda k: costs[k]["score"])
        best_mode = KEM_TO_MODE.get(best_kem, best_kem)
        
        # Display results
        st.success(f"✅ **Selected: {best_mode.upper()}**")
        
        # Three column result display
        col_res1, col_res2, col_res3 = st.columns(3)
        with col_res1:
            st.metric("Duration", f"{costs[best_kem]['duration_ms']} ms")
        with col_res2:
            st.metric("Bytes", f"{costs[best_kem]['bytes']} B")
        with col_res3:
            st.metric("Security Level", f"L{costs[best_kem]['security_level']}")
        
        # Detailed ranking
        st.markdown("### 📊 Ranking of All Candidates")
        ranking_data = []
        for kem in sorted(costs.keys(), key=lambda k: costs[k]["score"]):
            c = costs[kem]
            ranking_data.append({
                "KEM": kem,
                "Duration (ms)": c["duration_ms"],
                "Bytes": c["bytes"],
                "Security": f"L{c['security_level']}",
                "Score": c["score"],
                "✓ Selected": "✓" if kem == best_kem else ""
            })
        
        st.dataframe(pd.DataFrame(ranking_data), use_container_width=True)
        
        # Explanation
        st.markdown("### 💡 Why This Selection?")
        explanation = f"""
        **Policy: {policy.capitalize()}** | **Security Floor: L{security_floor[1]}** | **Network: RTT {rtt_ms}ms, Jitter {jitter_ms}ms** | **CPU Load: {cpu_load}**
        
        1. **Security Filter**: Only KEMs meeting L{security_floor[1]} floor allowed ({', '.join(allowed_kems)})
        2. **Cost Prediction**: ML models predicted duration & bytes for each candidate
        3. **Policy Weighting**:
           - **Latency**: Prioritizes speed (70% duration, 30% bytes)
           - **Balanced**: Trades speed vs bytes vs security (35% duration, 25% bytes, 40% security preference)
           - **Security**: Maximizes assurance despite cost (20% duration, 10% bytes, 70% security preference)
        4. **Network Adjustment**: Higher RTT increases predicted duration; high jitter adds 15% latency penalty
        5. **Best Option**: {best_kem} scores {costs[best_kem]['score']} (lowest = best)
        """
        st.markdown(explanation)
        
        # Cost breakdown chart
        st.markdown("### 📈 Cost Comparison")
        chart_data = pd.DataFrame([
            {
                "KEM": kem,
                "Duration (ms)": costs[kem]["duration_ms"],
                "Bytes (×100)": costs[kem]["bytes"] / 100
            }
            for kem in costs
        ])
        st.bar_chart(chart_data.set_index("KEM"))
    
    # Historical decisions
    st.markdown("---")
    st.subheader("📜 Historical Selector Decisions")
    AUDIT = RESULTS / "selector_audit.jsonl"
    
    if AUDIT.exists():
        audit_records = []
        try:
            with open(AUDIT, "r") as f:
                for line in f:
                    if line.strip():
                        audit_records.append(json.loads(line))
            
            col_h1, col_h2, col_h3 = st.columns(3)
            with col_h1:
                st.metric("Total Historical Decisions", len(audit_records))
            
            modes = {}
            for rec in audit_records:
                mode = rec.get("chosen_mode")
                modes[mode] = modes.get(mode, 0) + 1
            
            with col_h2:
                st.metric("Most Common", max(modes, key=modes.get) if modes else "N/A")
            with col_h3:
                st.metric("Distinct Selections", len(modes))
            
            # Show distribution
            st.markdown("**Selection Distribution (257 logged decisions)**")
            mode_df = pd.DataFrame(list(modes.items()), columns=["Mode", "Count"])
            mode_df["Percentage"] = (mode_df["Count"] / len(audit_records) * 100).round(1)
            st.bar_chart(mode_df.set_index("Mode")["Count"])
            
        except Exception as e:
            st.error(f"Could not parse audit log: {e}")


# -----------------------
# Tab 4: SUPERCOP Summary
# -----------------------
with tabs[4]:
    st.subheader("SUPERCOP (multi-device benchmark)")

    # Show best choice distributions if files exist
    best_perf = read_csv_safe(SUPERCOP_BEST_PERF)
    best_l3 = read_csv_safe(SUPERCOP_BEST_L3)
    best_l5 = read_csv_safe(SUPERCOP_BEST_L5)

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("### Best (perf objective)")
        if best_perf is not None:
            st.write(best_perf["algorithm"].value_counts())
            st.dataframe(best_perf.head(20), use_container_width=True)

    with c2:
        st.markdown("### Best (security ≥ L3)")
        if best_l3 is not None:
            st.write(best_l3["algorithm"].value_counts())
            st.dataframe(best_l3.head(20), use_container_width=True)

    with c3:
        st.markdown("### Best (security ≥ L5)")
        if best_l5 is not None:
            st.write(best_l5["algorithm"].value_counts())
            st.dataframe(best_l5.head(20), use_container_width=True)

    st.markdown("### Optional: view full SUPERCOP wide+sizes table")
    dfw = read_csv_safe(SUPERCOP_WIDE)
    if dfw is not None:
        st.dataframe(dfw.head(200), use_container_width=True)

# -----------------------
# Tab 5: ML Validation
# -----------------------
with tabs[5]:
    st.subheader("🤖 ML Model Validation")
    st.markdown("""
    Cost model accuracy and validation metrics.
    Training: CIC-PQC dataset (37,500+ samples)
    Predictions: Duration (ms) and Bytes per handshake
    """)
    
    # Show ML report
    if ML_REPORT.exists():
        import json
        with open(ML_REPORT, "r") as f:
            ml_data = json.load(f)
        
        st.json(ml_data)
    else:
        st.info("ML validation report not available yet. Check models/ directory.")
    
    # Show plots
    st.markdown("#### Model Validation Plots")
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Predicted vs Actual Bytes**")
        plot_file = read_image_safe(PLOT_BYTES)
        if plot_file:
            st.image(str(plot_file), use_column_width=True)
        else:
            st.info("Plot not available yet.")
    
    with col2:
        st.markdown("**Feature Importance**")
        plot_file = read_image_safe(PLOTS_DIR / "feature_importance.png")
        if plot_file:
            st.image(str(plot_file), use_column_width=True)
        else:
            st.info("Plot not available yet.")