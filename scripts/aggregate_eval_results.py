#!/usr/bin/env python3
"""
Aggregate eval_results.csv into summary tables.

Produces:
  - eval_summary.csv (metrics by strategy/scenario/policy/floor)
  - selection_distribution.csv (KEM choices across conditions)
  - adaptive_vs_static.csv (adaptive advantage over baselines)
  - failure_analysis.csv (errors and mismatches)
"""

import sys
from pathlib import Path
import pandas as pd

def aggregate_results(results_csv: Path, output_dir: Path):
    """
    Load eval_results.csv and produce aggregated tables.
    
    Args:
        results_csv: Path to eval_results.csv
        output_dir: Where to write summary CSVs
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if not results_csv.exists():
        print(f"Error: Results file not found: {results_csv}", file=sys.stderr)
        sys.exit(1)
    
    print(f"Loading {results_csv}...", file=sys.stderr)
    df = pd.read_csv(results_csv)
    
    if df.empty:
        print("Error: No data in results file", file=sys.stderr)
        sys.exit(1)
    
    print(f"  {len(df)} rows loaded", file=sys.stderr)
    
    # ============================================================================
    # 1. Evaluation Summary (by strategy/scenario/policy/floor)
    # ============================================================================
    print("\n[1/4] Generating eval_summary.csv...", file=sys.stderr)
    
    summary = df.groupby(["strategy", "scenario", "policy", "security_floor"]).agg({
        "latency_mean_ms": "mean",
        "latency_p95_ms": "mean",
        "handshake_bytes": "mean",
        "success_rate": "mean",
        "group_match": "mean",  # Proportion of successful negotiations
        "run_id": "count"  # Number of runs in this group
    }).round(2)
    summary.rename(columns={"run_id": "n_runs"}, inplace=True)
    summary_csv = output_dir / "eval_summary.csv"
    summary.to_csv(summary_csv)
    print(f"  Written to {summary_csv}", file=sys.stderr)
    
    # ============================================================================
    # 2. Selection Distribution (what KEM was chosen in each condition)
    # ============================================================================
    print("\n[2/4] Generating selection_distribution.csv...", file=sys.stderr)
    
    # Group by strategy and count candidates
    dist = df.groupby(["strategy", "candidate_id"]).size().reset_index(name="count")
    dist["percentage"] = (dist.groupby("strategy")["count"].transform(lambda x: x / x.sum() * 100)).round(1)
    dist_csv = output_dir / "selection_distribution.csv"
    dist.to_csv(dist_csv, index=False)
    print(f"  Written to {dist_csv}", file=sys.stderr)
    
    # ============================================================================
    # 3. Adaptive vs Static Baselines
    # ============================================================================
    print("\n[3/4] Generating adaptive_vs_static.csv...", file=sys.stderr)
    
    # Group by scenario/policy/floor, compute deltas
    comparison = []
    
    for (scenario, policy, floor), group in df.groupby(["scenario", "policy", "security_floor"]):
        adaptive_rows = group[group["strategy"] == "adaptive"]
        classical_rows = group[group["strategy"] == "static_classical_x25519"]
        hybrid_rows = group[group["strategy"] == "static_hybrid_l3"]
        pqc_rows = group[group["strategy"] == "static_pqc_l3"]
        
        if len(adaptive_rows) == 0:
            continue
        
        # Compute means
        adaptive_lat = adaptive_rows["latency_mean_ms"].mean()
        adaptive_bytes = adaptive_rows["handshake_bytes"].mean()
        adaptive_success = adaptive_rows["success_rate"].mean()
        
        def delta_vs(baseline_rows):
            if len(baseline_rows) == 0:
                return None, None, None
            baseline_lat = baseline_rows["latency_mean_ms"].mean()
            baseline_bytes = baseline_rows["handshake_bytes"].mean()
            baseline_success = baseline_rows["success_rate"].mean()
            return (
                ((adaptive_lat - baseline_lat) / baseline_lat * 100) if baseline_lat > 0 else 0,
                ((adaptive_bytes - baseline_bytes) / baseline_bytes * 100) if baseline_bytes > 0 else 0,
                adaptive_success - baseline_success
            )
        
        classical_lat_delta, classical_bytes_delta, classical_success_delta = delta_vs(classical_rows)
        hybrid_lat_delta, hybrid_bytes_delta, hybrid_success_delta = delta_vs(hybrid_rows)
        pqc_lat_delta, pqc_bytes_delta, pqc_success_delta = delta_vs(pqc_rows)
        
        comparison.append({
            "scenario": scenario,
            "policy": policy,
            "floor": floor,
            "adaptive_latency_ms": round(adaptive_lat, 2),
            "adaptive_bytes": round(adaptive_bytes, 0),
            "adaptive_success": round(adaptive_success, 3),
            "vs_classical_lat_pct": round(classical_lat_delta, 1) if classical_lat_delta is not None else None,
            "vs_classical_bytes_pct": round(classical_bytes_delta, 1) if classical_bytes_delta is not None else None,
            "vs_hybrid_lat_pct": round(hybrid_lat_delta, 1) if hybrid_lat_delta is not None else None,
            "vs_hybrid_bytes_pct": round(hybrid_bytes_delta, 1) if hybrid_bytes_delta is not None else None,
            "vs_pqc_lat_pct": round(pqc_lat_delta, 1) if pqc_lat_delta is not None else None,
            "vs_pqc_bytes_pct": round(pqc_bytes_delta, 1) if pqc_bytes_delta is not None else None,
        })
    
    comp_df = pd.DataFrame(comparison)
    comp_csv = output_dir / "adaptive_vs_static.csv"
    comp_df.to_csv(comp_csv, index=False)
    print(f"  Written to {comp_csv}", file=sys.stderr)
    
    # ============================================================================
    # 4. Failure Analysis
    # ============================================================================
    print("\n[4/4] Generating failure_analysis.csv...", file=sys.stderr)
    
    # Count errors and mismatches
    failed = df[df["error"].notna()]
    mismatched = df[df["group_match"] == False]
    
    failures = []
    
    for strategy in df["strategy"].unique():
        strat_df = df[df["strategy"] == strategy]
        strat_failed = failed[failed["strategy"] == strategy]
        strat_mismatched = mismatched[mismatched["strategy"] == strategy]
        
        failures.append({
            "strategy": strategy,
            "total_runs": len(strat_df),
            "failed_runs": len(strat_failed),
            "failure_rate_pct": round(len(strat_failed) / len(strat_df) * 100, 1) if len(strat_df) > 0 else 0,
            "negotiation_mismatches": len(strat_mismatched),
            "mismatch_rate_pct": round(len(strat_mismatched) / len(strat_df) * 100, 1) if len(strat_df) > 0 else 0,
        })
    
    fail_df = pd.DataFrame(failures)
    fail_csv = output_dir / "failure_analysis.csv"
    fail_df.to_csv(fail_csv, index=False)
    print(f"  Written to {fail_csv}", file=sys.stderr)
    
    # ============================================================================
    # Summary
    # ============================================================================
    print(f"\n{'='*80}", file=sys.stderr)
    print(f"Aggregation complete:", file=sys.stderr)
    print(f"  - eval_summary.csv: {summary_csv}", file=sys.stderr)
    print(f"  - selection_distribution.csv: {dist_csv}", file=sys.stderr)
    print(f"  - adaptive_vs_static.csv: {comp_csv}", file=sys.stderr)
    print(f"  - failure_analysis.csv: {fail_csv}", file=sys.stderr)
    print(f"{'='*80}", file=sys.stderr)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Aggregate eval_results.csv")
    parser.add_argument(
        "--results",
        type=Path,
        default=Path(__file__).parent.parent / "results" / "eval_results.csv",
        help="Path to eval_results.csv"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).parent.parent / "results",
        help="Where to write summary CSVs"
    )
    
    args = parser.parse_args()
    aggregate_results(args.results, args.output_dir)


if __name__ == "__main__":
    main()
