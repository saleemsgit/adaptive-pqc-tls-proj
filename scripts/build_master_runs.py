
import csv
import glob
import os
import re
import subprocess

HOME = os.path.expanduser("~")

RAW_RUNS = os.path.join(HOME, "pqc_bench/results/raw_runs.csv")
CPU_RUNS = os.path.join(HOME, "pqc_bench/results/cpu_runs.csv")
PCAP_DIR = os.path.join(HOME, "pqc_bench/data/pcap")
OUT = os.path.join(HOME, "pqc_bench/results/master_runs.csv")

def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))

def latest_by_mode_group(rows, mode_key="mode", group_key="group", ts_key="timestamp"):
    """Pick the latest row per (mode,group) by timestamp string."""
    best = {}
    for r in rows:
        k = (r[mode_key], r[group_key])
        if k not in best or r[ts_key] > best[k][ts_key]:
            best[k] = r
    return best

def newest_pcap_for(mode, group):
    # our pcaps are named like:
    # classical_x25519_YYYYMMDD_HHMMSS.pcap
    # hybrid_x25519_mlkem512_YYYYMMDD_HHMMSS.pcap
    # mlkem768_YYYY... (older naming)
    patterns = [
        os.path.join(PCAP_DIR, f"{mode}_{group}_*.pcap"),
        os.path.join(PCAP_DIR, f"{group}_*.pcap"),
    ]
    matches = []
    for p in patterns:
        matches += glob.glob(p)
    if not matches:
        return None
    matches.sort(key=lambda x: os.path.basename(x), reverse=True)
    return matches[0]

def tshark_total_bytes(pcap_path):
    # Parse the Bytes number from: tshark -q -z io,stat,0
    cmd = ["tshark", "-r", pcap_path, "-q", "-z", "io,stat,0"]
    out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)
    # Find the last table row: | 0.000 <> ... | Frames | Bytes |
    m = re.search(r"\|\s*0\.000\s*<>\s*[\d\.]+\s*\|\s*\d+\s*\|\s*(\d+)\s*\|", out)
    if not m:
        raise RuntimeError(f"Could not parse bytes from tshark output for {pcap_path}\n{out}")
    return int(m.group(1))

raw_rows = read_csv(RAW_RUNS)
cpu_rows = read_csv(CPU_RUNS)

raw_best = latest_by_mode_group(raw_rows)
cpu_best = latest_by_mode_group(cpu_rows)

# Build rows for master output based on raw_best keys (latency is “primary”)
master = []
for (mode, group), r in raw_best.items():
    c = cpu_best.get((mode, group))
    if not c:
        raise RuntimeError(f"Missing CPU row for {mode}/{group}")

    pcap = newest_pcap_for(mode, group)
    if not pcap:
        raise RuntimeError(f"Missing pcap for {mode}/{group} in {PCAP_DIR}")

    bytes_total = tshark_total_bytes(pcap)
    bytes_per_hs = bytes_total / float(r["trials"])

    master.append({
        "timestamp": r["timestamp"],
        "mode": mode,
        "group": group,
        "trials": r["trials"],
        "latency_mean_ms": r["latency_mean_ms"],
        "latency_p50_ms": r["latency_p50_ms"],
        "latency_p95_ms": r["latency_p95_ms"],
        "elapsed": c["elapsed"],
        "cpu_user_s": c["user_s"],
        "cpu_sys_s": c["sys_s"],
        "max_rss_kb": c["max_rss_kb"],
        "pcap_file": pcap,
        "bytes_total": str(bytes_total),
        "bytes_per_handshake": f"{bytes_per_hs:.2f}",
    })

# Compute overhead vs classical bytes/handshake using classical/x25519 as baseline if present
baseline = None
for row in master:
    if row["mode"] == "classical" and row["group"] == "x25519":
        baseline = float(row["bytes_per_handshake"])
        break

for row in master:
    if baseline is None:
        row["bytes_overhead_vs_classical_pct"] = ""
    else:
        pct = (float(row["bytes_per_handshake"]) - baseline) / baseline * 100.0
        row["bytes_overhead_vs_classical_pct"] = f"{pct:.2f}"

# Write output
fields = [
    "timestamp","mode","group","trials",
    "latency_mean_ms","latency_p50_ms","latency_p95_ms",
    "elapsed","cpu_user_s","cpu_sys_s","max_rss_kb",
    "bytes_total","bytes_per_handshake","bytes_overhead_vs_classical_pct",
    "pcap_file"
]
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for row in sorted(master, key=lambda x: (x["mode"], x["group"])):
        w.writerow(row)

print("Wrote:", OUT)
