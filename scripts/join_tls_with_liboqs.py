
import csv, pathlib, re

tls_in = pathlib.Path.home()/"pqc_bench/results/master_runs.csv"
kem_in = pathlib.Path.home()/"pqc_bench/results/liboqs_kem_cycles_summary.csv"
out    = pathlib.Path.home()/"pqc_bench/results/uc04_tls_vs_kem_join.csv"

# Load KEM cycles
kem = {}
with kem_in.open() as f:
    r = csv.DictReader(f)
    for row in r:
        kem[row["algorithm"].lower()] = row

def norm_group(g: str) -> str:
    return g.lower().replace("-", "_")

def match_alg(group: str):
    g = norm_group(group)
    # map openssl group names to liboqs algorithm rows
    if "mlkem512" in g: return "ml-kem-512"
    if "mlkem768" in g: return "ml-kem-768"
    if "mlkem1024" in g: return "ml-kem-1024"
    if "kyber512" in g: return "kyber512"
    if "kyber768" in g: return "kyber768"
    if "kyber1024" in g: return "kyber1024"
    return None

rows = []
with tls_in.open() as f:
    r = csv.DictReader(f)
    for row in r:
        alg = match_alg(row["group"])
        keygen=encaps=decaps=hs_cycles=""
        if alg and alg in kem:
            k = kem[alg]
            keygen = k["keygen_cycles"]
            encaps = k["encaps_cycles"]
            decaps = k["decaps_cycles"]
            hs_cycles = str(int(encaps) + int(decaps))
        rows.append([
            row["timestamp"], row["mode"], row["group"], row["trials"],
            row["latency_mean_ms"], row["latency_p95_ms"],
            row["bytes_per_handshake"],
            alg or "",
            keygen, encaps, decaps, hs_cycles
        ])

with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow([
        "timestamp","mode","group","trials",
        "latency_mean_ms","latency_p95_ms",
        "bytes_per_handshake",
        "mapped_algorithm",
        "keygen_cycles","encaps_cycles","decaps_cycles","encaps_plus_decaps_cycles"
    ])
    w.writerows(rows)

print("Wrote:", out)
print("Rows:", len(rows))
