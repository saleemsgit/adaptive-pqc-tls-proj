#!/usr/bin/env python3
import re
import argparse
import pathlib
import pandas as pd

def normalize_algo(a: str) -> str:
    a = str(a).strip().lower()
    # Optional: map kyber -> mlkem naming (same parameter levels)
    # Comment this out if you want to keep kyber separate.
    a = re.sub(r"^kyber", "mlkem", a)
    return a

def extract_level(a: str) -> int | None:
    m = re.search(r"(512|768|1024)", str(a))
    return int(m.group(1)) if m else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default="~/pqc_bench/results/supercop_kem_cycles_per_device.csv")
    ap.add_argument("--out-wide", default="~/pqc_bench/results/supercop_kem_cycles_wide.csv")
    ap.add_argument("--out-best", default="~/pqc_bench/results/supercop_best_kem_per_device.csv")
    ap.add_argument("--alg-filter", default=r"ml-?kem(512|768|1024)")  # after normalization
    ap.add_argument("--use-q", default="q50_cycles", choices=["q25_cycles","q50_cycles","q75_cycles"])
    ap.add_argument("--alpha-bytes", type=float, default=0.0, help="If you later join bytes, use alpha>0 in score.")
    args = ap.parse_args()

    inp = pathlib.Path(args.inp).expanduser()
    df = pd.read_csv(inp)

    # Normalize algorithm naming
    df["algorithm_raw"] = df["algorithm"].astype(str)
    df["algorithm"] = df["algorithm_raw"].map(normalize_algo)
    df["level"] = df["algorithm"].map(extract_level)

    # Keep only keygen/encaps/decaps
    df = df[df["operation"].isin(["keygen", "encaps", "decaps"])].copy()

    # Filter algorithms you want
    alg_re = re.compile(args.alg_filter, re.IGNORECASE)
    df = df[df["algorithm"].astype(str).str.contains(alg_re, na=False)].copy()

    # Pivot: one row per device_id + algorithm
    value_col = args.use_q
    wide = df.pivot_table(
        index=["device_id", "device", "algorithm", "level", "source_url"],
        columns="operation",
        values=value_col,
        aggfunc="first"
    ).reset_index()

    # Rename pivot columns to explicit names
    wide = wide.rename(columns={
        "keygen": "keygen_cycles",
        "encaps": "encaps_cycles",
        "decaps": "decaps_cycles",
    })

    # Some pages might miss a table; drop incomplete rows
    wide = wide.dropna(subset=["keygen_cycles", "encaps_cycles", "decaps_cycles"]).copy()

    # Total cycles (simple cost proxy)
    wide["total_cycles"] = wide["keygen_cycles"] + wide["encaps_cycles"] + wide["decaps_cycles"]

    # Score (extend later with bytes if you join sizes)
    # For now score == total_cycles
    wide["score"] = wide["total_cycles"]

    # Choose best algorithm per device (min score)
    best = wide.sort_values(["device_id", "score"]).groupby("device_id", as_index=False).first()

    out_wide = pathlib.Path(args.out_wide).expanduser()
    out_best = pathlib.Path(args.out_best).expanduser()
    out_wide.parent.mkdir(parents=True, exist_ok=True)

    wide.to_csv(out_wide, index=False)
    best.to_csv(out_best, index=False)

    print("Wrote wide:", out_wide, "rows:", len(wide))
    print("Wrote best:", out_best, "devices:", best["device_id"].nunique())
    print("\nSample best picks:")
    print(best[["device_id","algorithm","total_cycles","score"]].head(15).to_string(index=False))

if __name__ == "__main__":
    main()
