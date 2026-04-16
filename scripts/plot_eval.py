#!/usr/bin/env python3
"""
Generate 3 thesis-ready plots from evaluation matrix results.
Requires: eval_summary.csv from run_matrix.py

Plots:
  1. p95_latency.png: P95 latency by method for each condition
  2. bytes_per_handshake.png: Bytes/handshake by method for each condition
  3. choice_distribution.png: Adaptive chosen groups by condition
"""

import csv
import sys
from pathlib import Path
from collections import defaultdict
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

HOME = Path.home()
PROJECT_ROOT = HOME / "pqc_bench"
RESULTS_DIR = PROJECT_ROOT / "results" / "eval"
PLOTS_DIR = PROJECT_ROOT / "results" / "plots"
RAW_FILE = RESULTS_DIR / "eval_runs.csv"
SUMMARY_FILE = RESULTS_DIR / "eval_summary.csv"

PLOTS_DIR.mkdir(parents=True, exist_ok=True)

# Styling
COLORS = {
    "static_classical_x25519": "#1f77b4",      # blue
    "static_hybrid_l3": "#2ca02c",             # green
    "static_hybrid_l5": "#d62728",             # red
    "adaptive": "#ff7f0e",                     # orange
}

CONDITION_ORDER = ["normal", "high_rtt", "high_jitter", "high_cpu_load"]


def load_summary() -> list[dict]:
    """Load eval_summary.csv."""
    if not SUMMARY_FILE.exists():
        raise FileNotFoundError(f"eval_summary.csv not found: {SUMMARY_FILE}")
    
    rows = []
    with SUMMARY_FILE.open("r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Convert numeric fields
            row["latency_p95_avg"] = float(row["latency_p95_avg"])
            row["bytes_avg"] = float(row["bytes_avg"])
            row["latency_p95_std"] = float(row["latency_p95_std"])
            row["bytes_std"] = float(row["bytes_std"])
            rows.append(row)
    return rows


def load_raw() -> list[dict]:
    """Load eval_runs.csv for choice distribution."""
    if not RAW_FILE.exists():
        raise FileNotFoundError(f"eval_runs.csv not found: {RAW_FILE}")
    
    rows = []
    with RAW_FILE.open("r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def plot_p95_latency(summary: list[dict]) -> None:
    """Plot P95 latency by method for each condition."""
    fig, axes = plt.subplots(1, 4, figsize=(16, 4), sharey=True)
    fig.suptitle("P95 Latency Comparison by Network Condition", fontsize=14, fontweight="bold")

    methods = ["static_classical_x25519", "static_hybrid_l3", "static_hybrid_l5", "adaptive"]
    
    for ax_idx, condition in enumerate(CONDITION_ORDER):
        ax = axes[ax_idx]
        
        data = {m: [] for m in methods}
        for row in summary:
            if row["condition"] == condition:
                data[row["method"]].append(row["latency_p95_avg"])
        
        x_pos = list(range(len(methods)))
        heights = [data[m][0] if data[m] else 0.0 for m in methods]
        colors = [COLORS[m] for m in methods]
        
        bars = ax.bar(x_pos, heights, color=colors, alpha=0.8, edgecolor="black", linewidth=1.5)
        ax.set_xticks(x_pos)
        ax.set_xticklabels([m.replace("static_", "").replace("_", " ") for m in methods], rotation=45, ha="right", fontsize=9)
        ax.set_title(condition.replace("_", " ").title(), fontsize=11, fontweight="bold")
        ax.grid(axis="y", alpha=0.3, linestyle="--")
        
        if ax_idx == 0:
            ax.set_ylabel("P95 Latency (ms)", fontsize=11, fontweight="bold")
    
    plt.tight_layout()
    plot_file = PLOTS_DIR / "p95_latency.png"
    plt.savefig(plot_file, dpi=150, bbox_inches="tight", facecolor="white")
    print(f"[PLOT] {plot_file}")
    plt.close()


def plot_bytes_per_handshake(summary: list[dict]) -> None:
    """Plot bytes/handshake by method for each condition."""
    fig, axes = plt.subplots(1, 4, figsize=(16, 4), sharey=True)
    fig.suptitle("Bytes per Handshake by Network Condition", fontsize=14, fontweight="bold")

    methods = ["static_classical_x25519", "static_hybrid_l3", "static_hybrid_l5", "adaptive"]
    
    for ax_idx, condition in enumerate(CONDITION_ORDER):
        ax = axes[ax_idx]
        
        data = {m: [] for m in methods}
        for row in summary:
            if row["condition"] == condition:
                data[row["method"]].append(row["bytes_avg"])
        
        x_pos = list(range(len(methods)))
        heights = [data[m][0] if data[m] else 0.0 for m in methods]
        colors = [COLORS[m] for m in methods]
        
        bars = ax.bar(x_pos, heights, color=colors, alpha=0.8, edgecolor="black", linewidth=1.5)
        ax.set_xticks(x_pos)
        ax.set_xticklabels([m.replace("static_", "").replace("_", " ") for m in methods], rotation=45, ha="right", fontsize=9)
        ax.set_title(condition.replace("_", " ").title(), fontsize=11, fontweight="bold")
        ax.grid(axis="y", alpha=0.3, linestyle="--")
        
        if ax_idx == 0:
            ax.set_ylabel("Bytes per Handshake", fontsize=11, fontweight="bold")
    
    plt.tight_layout()
    plot_file = PLOTS_DIR / "bytes_per_handshake.png"
    plt.savefig(plot_file, dpi=150, bbox_inches="tight", facecolor="white")
    print(f"[PLOT] {plot_file}")
    plt.close()


def plot_choice_distribution(raw: list[dict]) -> None:
    """Plot adaptive chosen groups by condition (pie charts)."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    fig.suptitle("Adaptive Selector: Chosen Group Distribution by Condition", fontsize=14, fontweight="bold")
    axes = axes.flatten()
    
    for ax_idx, condition in enumerate(CONDITION_ORDER):
        ax = axes[ax_idx]
        
        # Get all adaptive runs for this condition
        adaptive_runs = [r for r in raw if r["method"] == "adaptive" and r["condition"] == condition]
        
        if not adaptive_runs:
            ax.text(0.5, 0.5, f"No adaptive runs\nfor {condition}", ha="center", va="center")
            ax.axis("off")
            continue
        
        # Count chosen groups
        choices = defaultdict(int)
        for run in adaptive_runs:
            group = run["chosen_group"]
            choices[group] += 1
        
        # Plot pie chart
        labels = list(choices.keys())
        sizes = list(choices.values())
        colors_pie = plt.cm.Set3(range(len(labels)))
        
        wedges, texts, autotexts = ax.pie(
            sizes, labels=labels, autopct="%1.0f%%",
            colors=colors_pie, startangle=90,
            textprops={"fontsize": 9}
        )
        ax.set_title(condition.replace("_", " ").title(), fontsize=11, fontweight="bold")
    
    plt.tight_layout()
    plot_file = PLOTS_DIR / "choice_distribution.png"
    plt.savefig(plot_file, dpi=150, bbox_inches="tight", facecolor="white")
    print(f"[PLOT] {plot_file}")
    plt.close()


def main() -> int:
    """Generate all plots."""
    print("=" * 80)
    print("PLOT GENERATOR")
    print("=" * 80)
    
    try:
        summary = load_summary()
        raw = load_raw()
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    
    try:
        print("\nGenerating plots...")
        plot_p95_latency(summary)
        plot_bytes_per_handshake(summary)
        plot_choice_distribution(raw)
        print("\n[SUCCESS] All plots generated.")
        return 0
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
