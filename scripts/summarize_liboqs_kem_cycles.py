import csv, pathlib

inp = pathlib.Path.home()/"pqc_bench/results/liboqs_speed_kem_selected.csv"
out = pathlib.Path.home()/"pqc_bench/results/liboqs_kem_cycles_summary.csv"

data = {}
with inp.open() as f:
    r = csv.DictReader(f)
    for row in r:
        alg = row["algorithm"]
        op  = row["operation"]
        cyc = int(row["mean_cycles"])
        data.setdefault(alg, {})[op] = cyc

rows = []
for alg, ops in sorted(data.items()):
    keygen = ops.get("keygen")
    encaps = ops.get("encaps")
    decaps = ops.get("decaps")
    if keygen is None or encaps is None or decaps is None:
        continue
    rows.append([alg, keygen, encaps, decaps, keygen+encaps+decaps])

with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["algorithm","keygen_cycles","encaps_cycles","decaps_cycles","total_cycles"])
    w.writerows(rows)

print("Wrote:", out)
print("Algorithms:", len(rows))
