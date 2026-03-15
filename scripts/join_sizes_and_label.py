#!/usr/bin/env python3
"""
join_sizes_and_label.py (revised)

Fixes the row-doubling issue caused by canonicalizing both Kyber + ML-KEM names
to the same keys (mlkem512/768/1024), which can create duplicate rows in the
sizes table and inflate the merge (e.g., 186 -> 372).

Outputs:
- supercop_kem_cycles_wide_with_sizes.csv   (should be 186 rows = 62 devices × 3 levels)
- supercop_best_kem_perf.csv
- supercop_best_kem_sec3.csv
- supercop_best_kem_sec5.csv
"""

import re
import argparse
import pathlib
import pandas as pd


def canonical_algo(x: str) -> str | None:
    """
    Convert various forms to: mlkem512 / mlkem768 / mlkem1024

    Accepts examples:
    - kyber512, Kyber-768, kyber_1024
    - ML-KEM-512, ml_kem768, mlkem1024
    """
    s = str(x).strip().lower()

    # normalize separators
    s = s.replace("ml-kem", "mlkem").replace("ml_kem", "mlkem").replace("ml kem", "mlkem")

    # treat kyber as same family naming for canonicalization
    s = s.replace("kyber", "mlkem")

    m = re.search(r"(mlkem)\s*[-_ ]*(512|768|1024)", s)
    if not m:
        return None
    return f"mlkem{m.group(2)}"


def minmax(series: pd.Series) -> pd.Series:
    mn = series.min()
    mx = series.max()
    if pd.isna(mn) or pd.isna(mx) or mx == mn:
        return pd.Series([0.0] * len(series), index=series.index)
    return (series - mn) / (mx - mn)


def extract_level(algo: str) -> int | None:
    m = re.search(r"(512|768|1024)", str(algo))
    return int(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles-wide", default="~/pqc_bench/results/supercop_kem_cycles_wide.csv")
    ap.add_argument("--sizes", default="~/pqc_bench/results/supercop_kem_sizes_merged.csv")

    ap.add_argument("--out-wide", default="~/pqc_bench/results/supercop_kem_cycles_wide_with_sizes.csv")
    ap.add_argument("--out-best-perf", default="~/pqc_bench/results/supercop_best_kem_perf.csv")
    ap.add_argument("--out-best-sec3", default="~/pqc_bench/results/supercop_best_kem_sec3.csv")
    ap.add_argument("--out-best-sec5", default="~/pqc_bench/results/supercop_best_kem_sec5.csv")

    ap.add_argument("--alpha", type=float, default=0.35, help="Weight for bytes term in score.")
    ap.add_argument("--bytes-metric", choices=["ct", "pkct"], default="ct",
                    help="ct=ct_bytes only, pkct=pk_bytes+ct_bytes")
    args = ap.parse_args()

    cycles_path = pathlib.Path(args.cycles_wide).expanduser()
    sizes_path = pathlib.Path(args.sizes).expanduser()

    cyc = pd.read_csv(cycles_path)
    sz = pd.read_csv(sizes_path)

    # ---- Canonicalize algorithm naming ----
    cyc["algorithm"] = cyc["algorithm"].map(canonical_algo)
    sz["algorithm"] = sz["algorithm"].map(canonical_algo)

    cyc = cyc.dropna(subset=["algorithm"]).copy()
    sz = sz.dropna(subset=["algorithm"]).copy()

    wanted = {"mlkem512", "mlkem768", "mlkem1024"}
    cyc = cyc[cyc["algorithm"].isin(wanted)].copy()
    sz = sz[sz["algorithm"].isin(wanted)].copy()

    # ---- Ensure numeric ----
    for col in ["sk_bytes", "pk_bytes", "ct_bytes", "ss_bytes"]:
        if col in sz.columns:
            sz[col] = pd.to_numeric(sz[col], errors="coerce")

    for col in ["keygen_cycles", "encaps_cycles", "decaps_cycles", "total_cycles"]:
        if col in cyc.columns:
            cyc[col] = pd.to_numeric(cyc[col], errors="coerce")

    # ---- Compute total_cycles if missing ----
    if "total_cycles" not in cyc.columns:
        cyc["total_cycles"] = cyc["keygen_cycles"] + cyc["encaps_cycles"] + cyc["decaps_cycles"]

    # ---- Deduplicate sizes AFTER canonicalization (THIS FIXES 186->372) ----
    # If sizes file contains both kyber* and mlkem* rows, after canonical_algo they collide.
    # We keep a single representative row per algorithm. (min is safe because sizes are identical for kyber/mlkem levels)
    sz = (
        sz.groupby("algorithm", as_index=False)[["sk_bytes", "pk_bytes", "ct_bytes", "ss_bytes"]]
          .min()
    )

    # ---- Deduplicate cycles just in case (should already be unique) ----
    # Keep the first row per (device_id, algorithm). If duplicates exist, pick the smallest total_cycles.
    cyc = (
        cyc.sort_values("total_cycles", ascending=True)
           .groupby(["device_id", "algorithm"], as_index=False)
           .first()
    )

    # ---- Build bytes metric ----
    if args.bytes_metric == "ct":
        sz["bytes_metric"] = sz["ct_bytes"]
    else:
        sz["bytes_metric"] = sz["pk_bytes"] + sz["ct_bytes"]

    # ---- Merge sizes into cycles ----
    wide = cyc.merge(
        sz[["algorithm", "sk_bytes", "pk_bytes", "ct_bytes", "ss_bytes", "bytes_metric"]],
        on="algorithm",
        how="left"
    )

    # If any sizes missing, drop (shouldn't happen)
    wide = wide.dropna(subset=["bytes_metric"]).copy()

    # ---- Add level ----
    wide["level"] = wide["algorithm"].map(extract_level)

    # ---- Normalize within each device (across the 3 algorithms) ----
    wide["cycles_norm"] = wide.groupby("device_id")["total_cycles"].transform(minmax)
    wide["bytes_norm"] = wide.groupby("device_id")["bytes_metric"].transform(minmax)

    # Weighted score
    wide["score"] = (1.0 - args.alpha) * wide["cycles_norm"] + args.alpha * wide["bytes_norm"]
    # Note: alpha here is "bytes weight". If you prefer alpha=cycles weight, flip formula.

    # ---- Pick best per device with optional minimum security level ----
    def pick_best(df: pd.DataFrame, min_level: int | None) -> pd.DataFrame:
        tmp = df.copy()
        if min_level is not None:
            tmp = tmp[tmp["level"] >= min_level].copy()
        best = (
            tmp.sort_values(["device_id", "score"], ascending=True)
               .groupby("device_id", as_index=False)
               .first()
        )
        return best

    best_perf = pick_best(wide, None)    # any of 512/768/1024
    best_sec3 = pick_best(wide, 768)     # >=768
    best_sec5 = pick_best(wide, 1024)    # >=1024

    # ---- Write outputs ----
    out_wide = pathlib.Path(args.out_wide).expanduser()
    out_wide.parent.mkdir(parents=True, exist_ok=True)

    wide.to_csv(out_wide, index=False)
    pathlib.Path(args.out_best_perf).expanduser().write_text(best_perf.to_csv(index=False))
    pathlib.Path(args.out_best_sec3).expanduser().write_text(best_sec3.to_csv(index=False))
    pathlib.Path(args.out_best_sec5).expanduser().write_text(best_sec5.to_csv(index=False))

    print("Wrote wide with sizes:", out_wide, "rows:", len(wide))
    print("Devices:", wide["device_id"].nunique(), "Algorithms per device (expected 3):",
          int(len(wide) / max(1, wide["device_id"].nunique())))

    print("Best (perf) devices:", best_perf["device_id"].nunique())
    print("Best (sec3>=768) devices:", best_sec3["device_id"].nunique())
    print("Best (sec5>=1024) devices:", best_sec5["device_id"].nunique())

    print("\nChoice distribution (perf):")
    print(best_perf["algorithm"].value_counts().to_string())

    print("\nChoice distribution (sec3>=768):")
    print(best_sec3["algorithm"].value_counts().to_string())

    print("\nChoice distribution (sec5>=1024):")
    print(best_sec5["algorithm"].value_counts().to_string())


if __name__ == "__main__":
    main()
