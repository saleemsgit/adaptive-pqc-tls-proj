#!/usr/bin/env python3
"""
Generate summary tables and plots from evaluation results.

Reads raw_eval_results.csv and produces:
- eval_latency_summary.csv
- eval_bytes_summary.csv
- eval_decision_summary.csv
- plots/*.png
"""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
import numpy as np

# Try to import matplotlib, handle if not available
try:
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("Warning: matplotlib not available, skipping plots")

RESULTS_EVAL = Path.home() / "pqc_bench" / "results" / "eval"


def load_results(path: Path) -> pd.DataFrame:
    """Load raw evaluation results."""
    df = pd.read_csv(path)
    print(f"Loaded {len(df)} rows from {path}")
    return df


def generate_latency_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate latency summary table.
    Columns: scenario, security_floor, policy, method, latency_mean, latency_p50, latency_p95, success_rate
    """
    summary = df.groupby(["scenario", "security_floor", "policy", "method"]).agg({
        "latency_mean_ms": "mean",
        "latency_p50_ms": "mean",
        "latency_p95_ms": "mean",
        "success_count": "sum",
        "total_count": "sum",
    }).reset_index()
    
    summary["success_rate"] = (summary["success_count"] / summary["total_count"] * 100).round(1)
    summary = summary.rename(columns={
        "latency_mean_ms": "latency_mean",
        "latency_p50_ms": "latency_p50",
        "latency_p95_ms": "latency_p95",
    })
    
    # Round latencies
    for col in ["latency_mean", "latency_p50", "latency_p95"]:
        summary[col] = summary[col].round(2)
    
    return summary[["scenario", "security_floor", "policy", "method", 
                    "latency_mean", "latency_p50", "latency_p95", "success_rate"]]


def generate_bytes_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate bytes summary table.
    Columns: scenario, security_floor, policy, method, bytes_median, bytes_total
    """
    summary = df.groupby(["scenario", "security_floor", "policy", "method"]).agg({
        "bytes_estimate": ["median", "sum"],
        "total_count": "sum",
    }).reset_index()
    
    summary.columns = ["scenario", "security_floor", "policy", "method", 
                       "bytes_median", "bytes_total", "handshake_count"]
    
    summary["bytes_median"] = summary["bytes_median"].round(0).astype(int)
    summary["bytes_total"] = summary["bytes_total"].round(0).astype(int)
    
    return summary[["scenario", "security_floor", "policy", "method", 
                    "bytes_median", "bytes_total", "handshake_count"]]


def generate_decision_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate decision behavior summary.
    Shows % of times each group was selected per method.
    """
    # Count selections by method and group
    selection_counts = df.groupby(["method", "chosen_group"]).size().unstack(fill_value=0)
    
    # Convert to percentages
    selection_pct = selection_counts.div(selection_counts.sum(axis=1), axis=0) * 100
    selection_pct = selection_pct.round(1)
    
    # Also count ML fallbacks
    ml_fallback = df.groupby("method").agg({
        "ml_enabled": "sum",
        "fallback_used": "sum",
    }).reset_index()
    ml_fallback.columns = ["method", "ml_enabled_count", "fallback_count"]
    
    # Flatten the percentage table
    selection_pct_flat = selection_pct.reset_index()
    
    # Merge with fallback counts
    result = selection_pct_flat.merge(ml_fallback, on="method", how="left")
    
    return result


def plot_latency_by_method(df: pd.DataFrame, output_dir: Path) -> None:
    """Plot P95 latency by method for each scenario."""
    if not HAS_MATPLOTLIB:
        return
    
    scenarios = df["scenario"].unique()
    methods = df["method"].unique()
    
    fig, axes = plt.subplots(1, len(scenarios), figsize=(5 * len(scenarios), 6), sharey=True)
    if len(scenarios) == 1:
        axes = [axes]
    
    colors = plt.cm.Set2(np.linspace(0, 1, len(methods)))
    
    for ax, scenario in zip(axes, scenarios):
        scenario_data = df[df["scenario"] == scenario]
        
        # Aggregate across floors and policies
        agg = scenario_data.groupby("method")["latency_p95_ms"].mean()
        
        bars = ax.bar(range(len(agg)), agg.values, color=colors[:len(agg)])
        ax.set_xticks(range(len(agg)))
        ax.set_xticklabels([m.replace("_", "\n") for m in agg.index], rotation=0, fontsize=8)
        ax.set_title(f"{scenario}")
        ax.set_ylabel("P95 Latency (ms)" if ax == axes[0] else "")
        ax.grid(axis="y", alpha=0.3)
        
        # Add value labels on bars
        for bar, val in zip(bars, agg.values):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1, 
                   f"{val:.1f}", ha="center", va="bottom", fontsize=8)
    
    plt.suptitle("P95 Latency by Selection Method", fontsize=14, y=1.02)
    plt.tight_layout()
    
    output_path = output_dir / "latency_p95_by_method.png"
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def plot_bytes_by_method(df: pd.DataFrame, output_dir: Path) -> None:
    """Plot bytes per handshake by method for each scenario."""
    if not HAS_MATPLOTLIB:
        return
    
    scenarios = df["scenario"].unique()
    methods = df["method"].unique()
    
    fig, axes = plt.subplots(1, len(scenarios), figsize=(5 * len(scenarios), 6), sharey=True)
    if len(scenarios) == 1:
        axes = [axes]
    
    colors = plt.cm.Set3(np.linspace(0, 1, len(methods)))
    
    for ax, scenario in zip(axes, scenarios):
        scenario_data = df[df["scenario"] == scenario]
        agg = scenario_data.groupby("method")["bytes_estimate"].median()
        
        bars = ax.bar(range(len(agg)), agg.values, color=colors[:len(agg)])
        ax.set_xticks(range(len(agg)))
        ax.set_xticklabels([m.replace("_", "\n") for m in agg.index], rotation=0, fontsize=8)
        ax.set_title(f"{scenario}")
        ax.set_ylabel("Bytes per Handshake" if ax == axes[0] else "")
        ax.grid(axis="y", alpha=0.3)
        
        for bar, val in zip(bars, agg.values):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 50, 
                   f"{int(val)}", ha="center", va="bottom", fontsize=8)
    
    plt.suptitle("Bytes per Handshake by Selection Method", fontsize=14, y=1.02)
    plt.tight_layout()
    
    output_path = output_dir / "bytes_by_method.png"
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def plot_selection_distribution(df: pd.DataFrame, output_dir: Path) -> None:
    """Plot stacked bar chart of KEM selection distribution by method."""
    if not HAS_MATPLOTLIB:
        return
    
    # Compute selection percentages
    selection_counts = df.groupby(["method", "chosen_group"]).size().unstack(fill_value=0)
    selection_pct = selection_counts.div(selection_counts.sum(axis=1), axis=0) * 100
    
    # Define colors for each group
    group_colors = {
        "x25519": "#FF6B6B",
        "mlkem512": "#4ECDC4",
        "mlkem768": "#45B7D1",
        "mlkem1024": "#96CEB4",
        "X25519MLKEM768": "#FFEAA7",
        "p521_mlkem1024": "#DDA0DD",
    }
    
    fig, ax = plt.subplots(figsize=(12, 6))
    
    methods = selection_pct.index.tolist()
    groups = selection_pct.columns.tolist()
    x = np.arange(len(methods))
    
    bottom = np.zeros(len(methods))
    
    for group in groups:
        if group in selection_pct.columns:
            values = selection_pct[group].values
            color = group_colors.get(group, "#888888")
            ax.bar(x, values, bottom=bottom, label=group, color=color)
            bottom += values
    
    ax.set_xticks(x)
    ax.set_xticklabels([m.replace("_", "\n") for m in methods], fontsize=9)
    ax.set_ylabel("Selection Distribution (%)")
    ax.set_title("KEM Selection Distribution by Method")
    ax.legend(loc="upper right", bbox_to_anchor=(1.15, 1))
    ax.set_ylim(0, 100)
    ax.grid(axis="y", alpha=0.3)
    
    plt.tight_layout()
    
    output_path = output_dir / "selection_distribution.png"
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Generate evaluation summaries and plots")
    parser.add_argument("--input", type=Path, default=RESULTS_EVAL / "raw_eval_results.csv")
    parser.add_argument("--output-dir", type=Path, default=RESULTS_EVAL)
    parser.add_argument("--no-plots", action="store_true", help="Skip generating plots")
    args = parser.parse_args()
    
    if not args.input.exists():
        print(f"ERROR: Input file not found: {args.input}")
        print("Run run_eval.py first to generate raw results.")
        return 1
    
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plots_dir = args.output_dir / "plots"
    plots_dir.mkdir(exist_ok=True)
    
    # Load data
    df = load_results(args.input)
    
    # Generate summary tables
    print("\n=== Generating Summary Tables ===")
    
    latency_summary = generate_latency_summary(df)
    latency_path = args.output_dir / "eval_latency_summary.csv"
    latency_summary.to_csv(latency_path, index=False)
    print(f"Saved: {latency_path}")
    print(latency_summary.to_string(index=False))
    print()
    
    bytes_summary = generate_bytes_summary(df)
    bytes_path = args.output_dir / "eval_bytes_summary.csv"
    bytes_summary.to_csv(bytes_path, index=False)
    print(f"Saved: {bytes_path}")
    print(bytes_summary.to_string(index=False))
    print()
    
    decision_summary = generate_decision_summary(df)
    decision_path = args.output_dir / "eval_decision_summary.csv"
    decision_summary.to_csv(decision_path, index=False)
    print(f"Saved: {decision_path}")
    print(decision_summary.to_string(index=False))
    print()
    
    # Generate plots
    if not args.no_plots and HAS_MATPLOTLIB:
        print("\n=== Generating Plots ===")
        plot_latency_by_method(df, plots_dir)
        plot_bytes_by_method(df, plots_dir)
        plot_selection_distribution(df, plots_dir)
    
    print("\n=== Summary Generation Complete ===")
    return 0


if __name__ == "__main__":
    exit(main())
