#!/usr/bin/env python3
"""
Build SUPERCOP priors for adaptive selector tuning.

Input:
  - wide merged table (e.g., supercop_kem_cycles_wide_with_sizes.csv), OR
  - long table with operation/q50 columns (e.g., supercop_kem_cycles_per_device.csv)

Output:
  - data/supercop_priors.json

Output JSON shape:
{
  "baseline_kem": "mlkem768",
  "source_file": "...",
  "kems": {
    "mlkem512": {"cycles_multiplier_q50": 0.67, "size_norm": 0.70},
    "mlkem768": {"cycles_multiplier_q50": 1.00, "size_norm": 1.00},
    "mlkem1024": {"cycles_multiplier_q50": 1.52, "size_norm": 1.44}
  }
}
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd


HOME = Path.home()
DEFAULT_OUT = HOME / "pqc_bench" / "data" / "supercop_priors.json"
DEFAULT_BASELINE = "mlkem768"


def canonical_algo(x: str) -> str | None:
    s = str(x).strip().lower()
    s = s.replace("ml-kem", "mlkem").replace("ml_kem", "mlkem").replace("ml kem", "mlkem")
    s = s.replace("kyber", "mlkem")
    m = re.search(r"mlkem\s*[-_ ]*(512|768|1024)", s)
    if not m:
        return None
    return f"mlkem{m.group(1)}"


def find_default_input() -> Path:
    candidates = [
        HOME / "pqc_bench" / "data" / "supercop_kem_cycles_wide_with_sizes.csv",
        HOME / "pqc_bench" / "results" / "supercop_kem_cycles_wide_with_sizes.csv",
        HOME / "pqc_bench" / "data" / "supercop" / "supercop_kem_cycles_wide_with_sizes.csv",
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(
        "Could not auto-find SUPERCOP merged file. Pass --in with a CSV path."
    )


def build_from_wide(df: pd.DataFrame) -> pd.DataFrame:
    """Build per-device per-kem cycles_q50 and size metric from wide table."""
    out = df.copy()
    out["algorithm"] = out["algorithm"].map(canonical_algo)
    out = out.dropna(subset=["algorithm"]).copy()

    if not {"encaps_cycles", "decaps_cycles"}.issubset(set(out.columns)):
        raise ValueError("Wide table missing encaps_cycles/decaps_cycles columns")

    out["cycles_q50"] = pd.to_numeric(out["encaps_cycles"], errors="coerce") + pd.to_numeric(
        out["decaps_cycles"], errors="coerce"
    )

    # Optional size metric for prior (not required for scoring).
    if "bytes_metric" in out.columns:
        out["size_metric"] = pd.to_numeric(out["bytes_metric"], errors="coerce")
    elif "ct_bytes" in out.columns:
        out["size_metric"] = pd.to_numeric(out["ct_bytes"], errors="coerce")
    elif {"pk_bytes", "ct_bytes"}.issubset(set(out.columns)):
        out["size_metric"] = pd.to_numeric(out["pk_bytes"], errors="coerce") + pd.to_numeric(
            out["ct_bytes"], errors="coerce"
        )
    else:
        out["size_metric"] = pd.NA

    # Keep one row per device_id + algorithm when available.
    id_cols = [c for c in ["device_id", "algorithm"] if c in out.columns]
    if id_cols:
        out = out.sort_values("cycles_q50").groupby(id_cols, as_index=False).first()

    return out[["algorithm", "cycles_q50", "size_metric"]]


def build_from_long(df: pd.DataFrame) -> pd.DataFrame:
    """Build per-device per-kem cycles_q50 from long operation table."""
    required = {"algorithm", "operation", "q50_cycles"}
    if not required.issubset(set(df.columns)):
        raise ValueError("Long table missing one of: algorithm, operation, q50_cycles")

    out = df.copy()
    out["algorithm"] = out["algorithm"].map(canonical_algo)
    out = out.dropna(subset=["algorithm"]).copy()

    out["q50_cycles"] = pd.to_numeric(out["q50_cycles"], errors="coerce")
    out = out[out["operation"].isin(["encaps", "decaps"])].copy()

    index_cols = [c for c in ["device_id", "algorithm"] if c in out.columns]
    if not index_cols:
        index_cols = ["algorithm"]

    piv = out.pivot_table(index=index_cols, columns="operation", values="q50_cycles", aggfunc="median").reset_index()
    if not {"encaps", "decaps"}.issubset(set(piv.columns)):
        raise ValueError("Could not derive both encaps and decaps columns from long table")

    piv["cycles_q50"] = piv["encaps"] + piv["decaps"]
    piv["size_metric"] = pd.NA

    return piv[["algorithm", "cycles_q50", "size_metric"]]


def build_priors(df: pd.DataFrame, baseline_kem: str) -> dict:
    agg = (
        df.groupby("algorithm", as_index=False)
        .agg(cycles_q50_median=("cycles_q50", "median"), size_median=("size_metric", "median"))
        .dropna(subset=["cycles_q50_median"])
    )

    if agg.empty:
        raise ValueError("No usable SUPERCOP rows after preprocessing")

    if baseline_kem in set(agg["algorithm"]):
        baseline_cycles = float(agg.loc[agg["algorithm"] == baseline_kem, "cycles_q50_median"].iloc[0])
        baseline_size = float(agg.loc[agg["algorithm"] == baseline_kem, "size_median"].iloc[0]) if pd.notna(
            agg.loc[agg["algorithm"] == baseline_kem, "size_median"].iloc[0]
        ) else 1.0
    else:
        baseline_cycles = float(agg["cycles_q50_median"].median())
        baseline_size = float(agg["size_median"].median()) if agg["size_median"].notna().any() else 1.0

    out = {
        "baseline_kem": baseline_kem,
        "normalization": "median_per_kem_over_devices_of(encaps_q50+decaps_q50)",
        "kems": {},
    }

    for _, r in agg.iterrows():
        algo = str(r["algorithm"])
        cyc = float(r["cycles_q50_median"])
        size_val = float(r["size_median"]) if pd.notna(r["size_median"]) else None
        row = {
            "cycles_multiplier_q50": round(cyc / baseline_cycles, 6) if baseline_cycles > 0 else 1.0,
        }
        if size_val is not None and baseline_size > 0:
            row["size_norm"] = round(size_val / baseline_size, 6)
        out["kems"][algo] = row

    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build SUPERCOP compute priors for adaptive selector")
    ap.add_argument("--in", dest="inp", default=None, help="Input CSV path (wide or long SUPERCOP format)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="Output JSON path")
    ap.add_argument("--baseline-kem", default=DEFAULT_BASELINE, help="Baseline KEM for normalization")
    args = ap.parse_args()

    in_path = Path(args.inp).expanduser() if args.inp else find_default_input()
    out_path = Path(args.out).expanduser()

    df = pd.read_csv(in_path)

    if {"encaps_cycles", "decaps_cycles", "algorithm"}.issubset(set(df.columns)):
        prepped = build_from_wide(df)
    elif {"algorithm", "operation", "q50_cycles"}.issubset(set(df.columns)):
        prepped = build_from_long(df)
    else:
        raise ValueError(
            "Unsupported input columns. Need wide (encaps_cycles/decaps_cycles) "
            "or long (operation/q50_cycles) format."
        )

    priors = build_priors(prepped, baseline_kem=args.baseline_kem)
    priors["source_file"] = str(in_path)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(priors, indent=2), encoding="utf-8")

    print(f"Wrote priors: {out_path}")
    print("KEM multipliers:")
    for kem, v in sorted(priors["kems"].items()):
        print(f"  {kem}: cycles_multiplier_q50={v.get('cycles_multiplier_q50')} size_norm={v.get('size_norm', 'NA')}")


if __name__ == "__main__":
    main()
