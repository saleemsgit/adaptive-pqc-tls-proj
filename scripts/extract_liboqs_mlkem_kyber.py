
import re, csv, pathlib

p = pathlib.Path.home() / "pqc_bench/results/liboqs_speed_kem.txt"
out = pathlib.Path.home() / "pqc_bench/results/liboqs_speed_kem_selected.csv"

algo = None
rows = []

# operation line example:
# keygen | 18614 | 3.000 | 161.172 | 10.001 | 514677 | 31894
op_re = re.compile(
    r'^(keygen|encaps|decaps)\s+\|\s+(\d+)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)\s+\|\s+(\d+)\s+\|\s+(\d+)'
)

skip_prefixes = (
    "Configuration", "====", "Speed test", "Started", "Operation", "---", "Ended"
)

for raw in p.read_text(errors="ignore").splitlines():
    line = raw.strip()
    if not line:
        continue

    # Detect algorithm header lines that look like:
    # "Kyber512 |            | ..."
    if "|" in line and not line.startswith(skip_prefixes) and not line.startswith(("keygen", "encaps", "decaps")):
        first_col = line.split("|", 1)[0].strip()
        if first_col and first_col.lower() not in ("operation",):
            algo = first_col
        continue

    m = op_re.match(line)
    if m and algo:
        op, iters, total_s, mean_us, stdev_us, mean_cycles, stdev_cycles = m.groups()

        # Keep only Kyber and ML-KEM
        if re.search(r'(ml-?kem|kyber)', algo, re.IGNORECASE):
            rows.append([
                algo, op,
                int(iters), float(total_s),
                float(mean_us), float(stdev_us),
                int(mean_cycles), int(stdev_cycles)
            ])

out.parent.mkdir(parents=True, exist_ok=True)
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["algorithm","operation","iterations","total_time_s","mean_us","stdev_us","mean_cycles","stdev_cycles"])
    w.writerows(rows)

print("Wrote:", out)
print("Rows:", len(rows))
