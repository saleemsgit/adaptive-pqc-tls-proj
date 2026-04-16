#!/usr/bin/env python3
"""
Generate comparison graphs for report: Latency, CPU, Bandwidth
No external dependencies beyond matplotlib (standard).
"""
import csv
from pathlib import Path
import sys

try:
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
except ImportError:
    print("ERROR: matplotlib not installed. Run: pip install matplotlib")
    sys.exit(1)

HOME = Path.home()
MASTER = HOME / "pqc_bench" / "results" / "master_runs.csv"
OUT_DIR = HOME / "pqc_bench" / "results" / "eval"

if not MASTER.exists():
    print(f"ERROR: {MASTER} not found")
    sys.exit(1)

# Read master_runs.csv
modes_seen = {}
modes_order = []
data = {}

with open(MASTER) as f:
    for row in csv.DictReader(f):
        mode = row["mode"].upper()
        group = row["group"]
        lat = float(row["latency_mean_ms"])
        p95 = float(row["latency_p95_ms"])
        byt = float(row["bytes_per_handshake"])
        cpu = float(row["cpu_user_s"])
        
        if mode not in modes_seen:
            modes_seen[mode] = True
            modes_order.append(mode)
            data[mode] = {"lats": [], "p95s": [], "bytes": [], "cpus": []}
        
        data[mode]["lats"].append(lat)
        data[mode]["p95s"].append(p95)
        data[mode]["bytes"].append(byt)
        data[mode]["cpus"].append(cpu)

# Aggregate
agg = {}
for mode in modes_order:
    lats = data[mode]["lats"]
    agg[mode] = {
        "lat": sum(lats) / len(lats) if lats else 0,
        "p95": sum(data[mode]["p95s"]) / len(data[mode]["p95s"]) if data[mode]["p95s"] else 0,
        "byt": sum(data[mode]["bytes"]) / len(data[mode]["bytes"]) if data[mode]["bytes"] else 0,
        "cpu": sum(data[mode]["cpus"]) / len(data[mode]["cpus"]) if data[mode]["cpus"] else 0,
    }

# Create figure
OUT_DIR.mkdir(parents=True, exist_ok=True)
fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle("TLS KEM Comparison: Adaptive vs Classical vs PQC vs Hybrid", fontsize=16, fontweight='bold')

# Colors
colors = {'CLASSICAL': '#1f77b4', 'PQC': '#ff7f0e', 'HYBRID': '#2ca02c'}
mode_colors = [colors.get(m, '#7f7f7f') for m in modes_order]

# 1. Latency (mean)
ax = axes[0, 0]
lats = [agg[m]["lat"] for m in modes_order]
bars = ax.bar(modes_order, lats, color=mode_colors, edgecolor='black', linewidth=1.5)
ax.set_ylabel("Latency (ms)", fontsize=11, fontweight='bold')
ax.set_title("A) Handshake Latency (Mean)", fontsize=12, fontweight='bold')
ax.set_ylim(0, max(lats) * 1.2)
for bar, val in zip(bars, lats):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5, 
            f"{val:.1f} ms", ha='center', va='bottom', fontweight='bold')
ax.grid(axis='y', alpha=0.3)

# 2. Latency p95
ax = axes[0, 1]
p95s = [agg[m]["p95"] for m in modes_order]
bars = ax.bar(modes_order, p95s, color=mode_colors, edgecolor='black', linewidth=1.5)
ax.set_ylabel("Latency P95 (ms)", fontsize=11, fontweight='bold')
ax.set_title("B) Latency (95th Percentile)", fontsize=12, fontweight='bold')
ax.set_ylim(0, max(p95s) * 1.2)
for bar, val in zip(bars, p95s):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
            f"{val:.1f} ms", ha='center', va='bottom', fontweight='bold')
ax.grid(axis='y', alpha=0.3)

# 3. Bytes per handshake
ax = axes[1, 0]
byts = [agg[m]["byt"] for m in modes_order]
bars = ax.bar(modes_order, byts, color=mode_colors, edgecolor='black', linewidth=1.5)
ax.set_ylabel("Bytes per Handshake", fontsize=11, fontweight='bold')
ax.set_title("C) Bandwidth Overhead", fontsize=12, fontweight='bold')
ax.set_ylim(0, max(byts) * 1.2)
for bar, val in zip(bars, byts):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 100,
            f"{val:.0f} B", ha='center', va='bottom', fontweight='bold')
ax.grid(axis='y', alpha=0.3)

# 4. CPU user time
ax = axes[1, 1]
cpus = [agg[m]["cpu"] for m in modes_order]
bars = ax.bar(modes_order, cpus, color=mode_colors, edgecolor='black', linewidth=1.5)
ax.set_ylabel("CPU User Time (s)", fontsize=11, fontweight='bold')
ax.set_title("D) Compute Overhead (100 trials)", fontsize=12, fontweight='bold')
ax.set_ylim(0, max(cpus) * 1.2)
for bar, val in zip(bars, cpus):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.05,
            f"{val:.2f} s", ha='center', va='bottom', fontweight='bold')
ax.grid(axis='y', alpha=0.3)

plt.tight_layout()
out_path = OUT_DIR / "comparison_graphs.png"
plt.savefig(out_path, dpi=150, bbox_inches='tight')
print(f"✓ Graphs saved to: {out_path}")

# Also create overhead comparison
fig2, ax = plt.subplots(figsize=(12, 6))
classical_lat = agg.get('CLASSICAL', {}).get('lat', 1)
classical_byt = agg.get('CLASSICAL', {}).get('byt', 1)
classical_cpu = agg.get('CLASSICAL', {}).get('cpu', 1)

modes_list = list(modes_order)
lat_overhead = [((agg[m]["lat"] - classical_lat) / classical_lat) * 100 for m in modes_list]
byt_overhead = [((agg[m]["byt"] - classical_byt) / classical_byt) * 100 for m in modes_list]
cpu_overhead = [((agg[m]["cpu"] - classical_cpu) / classical_cpu) * 100 for m in modes_list]

x = range(len(modes_list))
width = 0.25

bars1 = ax.bar([i - width for i in x], lat_overhead, width, label='Latency Δ%', color='#1f77b4', edgecolor='black')
bars2 = ax.bar(x, byt_overhead, width, label='Bytes Δ%', color='#ff7f0e', edgecolor='black')
bars3 = ax.bar([i + width for i in x], cpu_overhead, width, label='CPU Δ%', color='#2ca02c', edgecolor='black')

ax.axhline(y=0, color='black', linestyle='-', linewidth=0.8)
ax.set_ylabel("Overhead vs Classical (%)", fontsize=12, fontweight='bold')
ax.set_title("E) Overhead Comparison (Relative to Classical X25519)", fontsize=13, fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels(modes_list)
ax.legend(fontsize=11)
ax.grid(axis='y', alpha=0.3)

# Add value labels
for bars in [bars1, bars2, bars3]:
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2, height + (2 if height > 0 else -8),
                f'{height:.0f}%', ha='center', va='bottom' if height > 0 else 'top', fontsize=9, fontweight='bold')

plt.tight_layout()
out_path2 = OUT_DIR / "overhead_comparison.png"
plt.savefig(out_path2, dpi=150, bbox_inches='tight')
print(f"✓ Overhead comparison saved to: {out_path2}")

print("\n✅ Ready for report!")
print(f"\n📊 Insert these into Word:")
print(f"   Figure 7.A: {out_path}")
print(f"   Figure 7.B: {out_path2}")
