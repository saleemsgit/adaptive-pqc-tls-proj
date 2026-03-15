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

if IS_WINDOWS:
    # Running from PowerShell - use UNC path to WSL
    RESULTS = Path(r"\\wsl.localhost\Ubuntu\home\saleem\pqc_bench\results")
else:
    # Running natively in WSL/Linux
    RESULTS = Path.home() / "pqc_bench" / "results"

MASTER = RESULTS / "master_runs.csv"
JOINED = RESULTS / "uc04_tls_vs_kem_join.csv"

SUPERCOP_WIDE = RESULTS / "supercop_kem_cycles_wide_with_sizes.csv"
SUPERCOP_BEST_PERF = RESULTS / "supercop_best_kem_perf.csv"
SUPERCOP_BEST_L3 = RESULTS / "supercop_best_kem_sec3.csv"
SUPERCOP_BEST_L5 = RESULTS / "supercop_best_kem_sec5.csv"

st.set_page_config(page_title="PQC-TLS Adaptive Dashboard", layout="wide")

st.title("PQC-TLS Adaptive Selector Dashboard")

def read_csv_safe(p: Path):
    if not p.exists():
        st.warning(f"Missing: {p}")
        return None
    return pd.read_csv(p)

tabs = st.tabs(["TLS Results", "TLS ↔ KEM Join", "Adaptive Demo", "SUPERCOP Summary"])

# -----------------------
# Tab 1: TLS Results
# -----------------------
with tabs[0]:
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
with tabs[1]:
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
# Tab 3: Adaptive demo
# -----------------------
with tabs[2]:
    st.subheader("Adaptive selection (rule-based)")

    col1, col2, col3 = st.columns(3)
    with col1:
        policy = st.selectbox("Policy", ["latency", "balanced", "security"], index=1)
    with col2:
        sec = st.selectbox("Security mode", ["l1", "l3", "l5"], index=1)
    with col3:
        run_now = st.checkbox("Run handshake (100 trials)", value=False)

    capture = st.checkbox("Capture PCAP (requires sudo tcpdump)", value=False)
    port = st.number_input("TLS server port", value=4433, step=1)

    # Build command - run through WSL on Windows
    if IS_WINDOWS:
        wsl_script = "/home/saleem/pqc_bench/scripts/adaptive_select.py"
        inner_cmd = f"cd ~/pqc_bench && source .venv/bin/activate && python3 {wsl_script} --policy {policy} --security-mode {sec}"
        if run_now:
            inner_cmd += " --run"
            if capture:
                inner_cmd += " --capture"
            inner_cmd += f" --port {int(port)}"
        cmd = ["wsl", "-d", "Ubuntu", "--", "bash", "-c", inner_cmd]
        display_cmd = f"wsl -d Ubuntu -- bash -c \"{inner_cmd}\""
    else:
        SCRIPTS_DIR = RESULTS.parent / "scripts"
        cmd = ["python3", str(SCRIPTS_DIR / "adaptive_select.py"),
               "--policy", policy, "--security-mode", sec]
        if run_now:
            cmd.append("--run")
            if capture:
                cmd.append("--capture")
            cmd += ["--port", str(int(port))]
        display_cmd = " ".join(cmd)

    st.code(display_cmd)

    if st.button("Execute"):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, check=False)
            st.text_area("Output", value=(out.stdout + "\n" + out.stderr), height=300)
        except Exception as e:
            st.error(str(e))

# -----------------------
# Tab 4: SUPERCOP Summary
# -----------------------
with tabs[3]:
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
