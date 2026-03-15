
#!/usr/bin/env python3
"""
Adaptive TLS KEM selector with ML-based cost prediction.

Uses regression models trained on CIC-PQC dataset (37,500+ samples) to predict
handshake duration and bytes for each KEM, then selects the lowest-cost option
that meets security floor requirements.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from joblib import load

HOME = Path.home()
MASTER = HOME / "pqc_bench" / "results" / "master_runs.csv"
COST_MODELS_PATH = HOME / "pqc_bench" / "models" / "cost_models.joblib"

GROUPS = {
    "classical": "x25519",
    "pqc_l1": "mlkem512",
    "pqc_l3": "mlkem768",
    "pqc_l5": "mlkem1024",
    "hybrid_l1": "x25519_mlkem512",
    "hybrid_l3": "X25519MLKEM768",
    "hybrid_l5": "p521_mlkem1024",
}

# Security floor: minimum allowed KEMs per security mode
SECURITY_FLOORS = {
    "l5": ["mlkem1024"],
    "l3": ["mlkem768", "mlkem1024"],
    "l1": ["x25519", "mlkem512", "mlkem768", "mlkem1024"],
}

# --------------- Cost-Based ML Helpers ---------------

def load_cost_models():
    """Load trained cost prediction models."""
    if not COST_MODELS_PATH.exists():
        return None
    try:
        return load(COST_MODELS_PATH)
    except Exception as e:
        print(f"Warning: Failed to load cost models: {e}", file=sys.stderr)
        return None

def get_allowed_kems(security_mode: str) -> list[str]:
    """Get KEMs allowed by security floor. This is the hard constraint."""
    return SECURITY_FLOORS.get(security_mode, SECURITY_FLOORS["l1"])

def build_runtime_features(rtt_ms: float | None, jitter_ms: float | None, 
                           load1: float) -> dict:
    """
    Build feature vector for cost prediction.
    Maps runtime measurements to training feature space.
    """
    # Default feature values (will be refined based on runtime)
    features = {
        "e2c_total_bytes": 10000,  # placeholder, model predicts this
        "e4_entropy_h": 7.5,       # typical TLS entropy
        "e5_entropy_c": 7.5,
        "e6b_flow_duration_ms": rtt_ms * 2 if rtt_ms else 50,  # rough estimate
        "e2_client_size": 500,
        "e2_client_record_len": 200,
        "e2_server_record_len": 200,
        "e8_proto_context_TLSv1.2_or_older": 0,
        "e8_proto_context_TLSv1.3": 1,
        "e1b_tls_version_SSL3.0": 0,
        "e1b_tls_version_TLS1.0": 0,
    }
    
    # Adjust based on network conditions
    if rtt_ms is not None:
        # Higher RTT → longer expected duration
        features["e6b_flow_duration_ms"] = rtt_ms * 2.5
    
    if jitter_ms is not None and jitter_ms > 30:
        # High jitter → add variance to duration estimate
        features["e6b_flow_duration_ms"] *= 1.2
    
    return features

def predict_kem_costs(model_bundle, runtime_features: dict, 
                      allowed_kems: list[str]) -> dict[str, dict]:
    """
    Predict duration and bytes cost for each allowed KEM.
    Returns: {kem: {"duration": float, "bytes": float, "score": float}}
    """
    if model_bundle is None:
        return {}
    
    models = model_bundle.get("models", {})
    feature_cols = model_bundle.get("feature_columns", [])
    
    predictions = {}
    
    for kem in allowed_kems:
        if kem not in models:
            continue
        
        kem_models = models[kem]
        dur_model = kem_models.get("duration")
        bytes_model = kem_models.get("bytes")
        
        if dur_model is None:
            continue
        
        # Build feature vector in correct column order
        X = np.array([[runtime_features.get(c, 0) for c in feature_cols]])
        
        try:
            pred_duration = float(dur_model.predict(X)[0])
            
            # For bytes model, use its specific features if different
            bytes_features = kem_models.get("bytes_features", feature_cols)
            X_bytes = np.array([[runtime_features.get(c, 0) for c in bytes_features]])
            pred_bytes = float(bytes_model.predict(X_bytes)[0]) if bytes_model else 10000
            
            predictions[kem] = {
                "duration_ms": max(0.1, pred_duration),  # ensure positive
                "bytes": max(100, pred_bytes),
            }
        except Exception as e:
            print(f"Warning: prediction failed for {kem}: {e}", file=sys.stderr)
            continue
    
    return predictions

# Security level ranking (higher = more secure)
KEM_SECURITY_LEVEL = {
    "x25519": 1,      # Classical, no PQC protection
    "mlkem512": 2,    # NIST Level 1
    "mlkem768": 3,    # NIST Level 3
    "mlkem1024": 4,   # NIST Level 5
}

def score_predictions(predictions: dict[str, dict], policy: str, 
                      rtt_ms: float | None = None) -> tuple[dict[str, float], dict[str, dict]]:
    """
    Score each KEM based on ML predictions and policy. Lower score = better.
    
    Uses both predicted duration (even if weak R^2~0.07) and bytes (R^2~0.99).
    Policy adjusts weights:
      - latency: minimize predicted duration, then bytes
      - security: prefer higher security level, tolerate some cost
      - balanced: trade off between cost and security
    
    Returns: (scores_dict, breakdown_dict)
    """
    scores = {}
    breakdown = {}
    
    for kem, pred in predictions.items():
        duration_ms = pred["duration_ms"]  # ML-predicted handshake duration
        bytes_total = pred["bytes"]        # ML-predicted bytes transferred
        sec_level = KEM_SECURITY_LEVEL.get(kem, 1)
        
        # Normalize to similar scales (~0-5 range each)
        # Duration: typical range ~2-40ms -> divide by 10
        duration_cost = duration_ms / 10.0
        # Bytes: typical range ~8000-12000 -> divide by 5000
        bytes_cost = bytes_total / 5000.0
        
        if policy == "latency":
            # Minimize latency: primarily use predicted duration
            w_duration, w_bytes, w_security = 0.6, 0.4, 0.0
        elif policy == "security":
            # Prefer security: penalty for weaker security dominates
            w_duration, w_bytes, w_security = 0.2, 0.1, 5.0
        else:  # balanced
            # Trade off latency/cost and security
            w_duration, w_bytes, w_security = 0.4, 0.3, 2.0
        
        # Security penalty: (4 - level) so mlkem1024=0, mlkem768=1, mlkem512=2, x25519=3
        security_penalty = w_security * (4 - sec_level)
        
        total_score = w_duration * duration_cost + w_bytes * bytes_cost + security_penalty
        
        scores[kem] = round(total_score, 4)
        breakdown[kem] = {
            "duration_ms": round(duration_ms, 2),
            "duration_cost": round(duration_cost, 4),
            "bytes": round(bytes_total, 0),
            "bytes_cost": round(bytes_cost, 4),
            "security_level": sec_level,
            "security_penalty": round(security_penalty, 4),
            "weights": f"duration={w_duration}, bytes={w_bytes}, security={w_security}",
            "total_score": round(total_score, 4),
        }
    
    return scores, breakdown

def select_best_kem_ml(model_bundle, signals, allowed_kems: list[str]) -> tuple[str | None, dict]:
    """
    Use ML to select best KEM from allowed set.
    Returns (best_kem, details_dict) or (None, {}) if ML unavailable.
    """
    if model_bundle is None:
        return None, {"reason": "no model loaded"}
    
    runtime_features = build_runtime_features(
        signals.rtt_ms, signals.jitter_ms, signals.load1
    )
    
    predictions = predict_kem_costs(model_bundle, runtime_features, allowed_kems)
    
    if not predictions:
        return None, {"reason": "no predictions available"}
    
    scores, breakdown = score_predictions(predictions, signals.policy, signals.rtt_ms)
    
    if not scores:
        return None, {"reason": "no scores computed"}
    
    # Pick lowest score (lower = better)
    best_kem = min(scores, key=scores.get)
    
    details = {
        "predictions": predictions,
        "scores": scores,
        "breakdown": breakdown,
        "best_kem": best_kem,
        "best_score": scores[best_kem],
    }
    
    return best_kem, details

def kem_to_group(kem: str, policy: str) -> str:
    """
    Map KEM to OpenSSL group string.
    Chooses hybrid vs pure PQC based on policy.
    """
    if kem == "x25519":
        return GROUPS["classical"]
    if kem == "mlkem512":
        return GROUPS["hybrid_l1"] if policy in ["balanced", "security"] else GROUPS["pqc_l1"]
    if kem == "mlkem768":
        return GROUPS["hybrid_l3"] if policy in ["balanced", "security"] else GROUPS["pqc_l3"]
    if kem == "mlkem1024":
        return GROUPS["hybrid_l5"] if policy in ["balanced", "security"] else GROUPS["pqc_l5"]
    return GROUPS["classical"]

def ping_rtt_jitter(host: str, count: int = 5, timeout_s: int = 2) -> tuple[float | None, float | None]:
    """Get RTT average and jitter (mdev) from ping."""
    try:
        cmd = ["ping", "-c", str(count), "-W", str(timeout_s), host]
        out = subprocess.run(cmd, capture_output=True, text=True, check=False).stdout
        for line in out.splitlines():
            if "min/avg/max/mdev" in line:
                parts = line.split("=")[1].strip().split("/")
                avg = float(parts[1])
                mdev = float(parts[3].split()[0])
                return avg, mdev
    except Exception:
        pass
    return None, None

def classify_network(rtt_ms: float | None, jitter_ms: float | None) -> str:
    """Classify network conditions for logging/reporting."""
    if jitter_ms is not None and jitter_ms > 50:
        return "high_jitter"
    if rtt_ms is not None and rtt_ms > 150:
        return "high_rtt"
    return "normal"

# --------------- End ML Helpers ---------------

@dataclass
class Signals:
    load1: float
    rtt_ms: float | None
    jitter_ms: float | None
    bytes_budget: float | None
    latency_budget_ms: float | None
    security_mode: str
    policy: str
    net_class: str  # ML feature: normal, high_jitter, high_rtt, loss

def read_load1() -> float:
    with open("/proc/loadavg", "r") as f:
        return float(f.read().split()[0])

def ping_rtt_ms(host: str, count: int = 3, timeout_s: int = 2) -> float | None:
    """Legacy function for backward compatibility. Use ping_rtt_jitter instead."""
    rtt, _ = ping_rtt_jitter(host, count, timeout_s)
    return rtt

def latest_rows_by_group(master_path: Path) -> dict[str, dict]:
    """
    Returns latest row per group from master_runs.csv (based on timestamp string).
    """
    if not master_path.exists():
        raise FileNotFoundError(f"Missing: {master_path}")

    rows = []
    with master_path.open(newline="") as f:
        for r in csv.DictReader(f):
            rows.append(r)

    latest: dict[str, dict] = {}
    for r in rows:
        g = r["group"]
        ts = r["timestamp"]
        if g not in latest or ts > latest[g]["timestamp"]:
            latest[g] = r
    return latest

def pick_candidate(signals: Signals, latest: dict[str, dict], model_bundle=None) -> tuple[str, str, dict]:
    """
    Cost-based KEM selection with ML prediction and security floor enforcement.

    Strategy:
      1. Determine allowed KEMs from security floor (hard constraint)
      2. Use ML to predict cost for each allowed KEM
      3. Pick lowest-cost KEM that passes runtime constraints
      4. Fall back to rule-based ladder if ML unavailable

    Returns: (chosen_group, reason_string, ml_details_dict)
    """
    allowed_kems = get_allowed_kems(signals.security_mode)
    ml_details = {}

    # -----------------------------
    # 1) Try ML-based cost prediction
    # -----------------------------
    if model_bundle is not None:
        best_kem, ml_details = select_best_kem_ml(model_bundle, signals, allowed_kems)
        
        if best_kem:
            chosen_group = kem_to_group(best_kem, signals.policy)
            
            # Verify KEM is in allowed set (should always be true, but defensive)
            if best_kem in allowed_kems:
                reason = (f"ML cost prediction: {best_kem} has lowest score "
                         f"({ml_details.get('best_score', 'N/A'):.2f}) among allowed KEMs "
                         f"{allowed_kems}; security_floor={signals.security_mode}")
                return chosen_group, reason, ml_details

    # -----------------------------
    # 2) Fallback: rule-based ladder within allowed KEMs
    # -----------------------------
    # Preference order (higher security first)
    kem_preference = ["mlkem1024", "mlkem768", "mlkem512", "x25519"]
    
    for kem in kem_preference:
        if kem in allowed_kems:
            chosen_group = kem_to_group(kem, signals.policy)
            reason = (f"Rule-based fallback: {kem} (first in preference order "
                     f"within allowed KEMs {allowed_kems}); ML unavailable or no prediction")
            return chosen_group, reason, ml_details

    # -----------------------------
    # 3) Last resort (should never reach here)
    # -----------------------------
    reason = f"Emergency fallback to highest allowed KEM; floor={signals.security_mode}"
    return kem_to_group(allowed_kems[0], signals.policy), reason, ml_details

def run_handshake(chosen_group: str, mode: str, port: int, do_capture: bool) -> int:
    """
    Runs one 100-trial measurement using your existing scripts.
    If do_capture=True, uses capture_pcap_wrap.sh else measure_latency_100.sh
    """
    scripts_dir = HOME / "pqc_bench" / "scripts"
    if do_capture:
        cmd = ["bash", str(scripts_dir / "capture_pcap_wrap.sh"), chosen_group, mode]
        env = os.environ.copy()
        env["PORT"] = str(port)
        p = subprocess.run(cmd, env=env)
        return p.returncode
    else:
        cmd = ["bash", str(scripts_dir / "measure_latency_100.sh"), chosen_group, mode]
        p = subprocess.run(cmd)
        return p.returncode

def infer_mode_from_group(group: str) -> str:
    if group == "x25519":
        return "classical"
    if group.startswith("mlkem"):
        return "pqc"
    return "hybrid"

def main():
    ap = argparse.ArgumentParser(
        description="Adaptive TLS KEM selector with ML-based cost prediction"
    )
    ap.add_argument("--policy", choices=["latency", "balanced", "security"], default="balanced",
                    help="Optimization policy: latency minimizes delay, security prefers PQC overhead")
    ap.add_argument("--security-mode", choices=["l1", "l3", "l5"], default="l3",
                    help="Security floor: l1=any, l3=mlkem768+, l5=mlkem1024 only")
    ap.add_argument("--ping-host", default="1.1.1.1",
                    help="Host to ping for RTT/jitter measurement")
    ap.add_argument("--port", type=int, default=4433)
    ap.add_argument("--run", action="store_true", 
                    help="Run a 100-trial handshake using chosen group")
    ap.add_argument("--capture", action="store_true", 
                    help="When --run, also capture PCAP")
    ap.add_argument("--no-ml", action="store_true", 
                    help="Disable ML prediction, use rule-based only")
    ap.add_argument("--json", action="store_true",
                    help="Output decision as JSON (for scripting)")
    args = ap.parse_args()

    # Gather runtime signals
    load1 = read_load1()
    rtt, jitter = ping_rtt_jitter(args.ping_host, count=5)
    net_class = classify_network(rtt, jitter)

    # Load master runs for fallback validation (optional)
    try:
        latest = latest_rows_by_group(MASTER)
    except FileNotFoundError:
        latest = {}

    # Load ML cost models
    model_bundle = None if args.no_ml else load_cost_models()

    signals = Signals(
        load1=load1,
        rtt_ms=rtt,
        jitter_ms=jitter,
        bytes_budget=None,
        latency_budget_ms=None,
        security_mode=args.security_mode,
        policy=args.policy,
        net_class=net_class,
    )

    # Make selection
    chosen, reason, ml_details = pick_candidate(signals, latest, model_bundle)
    mode = infer_mode_from_group(chosen)
    allowed_kems = get_allowed_kems(args.security_mode)

    if args.json:
        # JSON output for scripting/logging
        output = {
            "chosen_group": chosen,
            "mode": mode,
            "policy": signals.policy,
            "security_mode": signals.security_mode,
            "allowed_kems": allowed_kems,
            "load1": signals.load1,
            "rtt_ms": signals.rtt_ms,
            "jitter_ms": signals.jitter_ms,
            "net_class": signals.net_class,
            "ml_enabled": model_bundle is not None,
            "ml_details": ml_details,
            "reason": reason,
        }
        print(json.dumps(output, indent=2, default=str))
    else:
        # Human-readable output
        print("=" * 60)
        print("ADAPTIVE KEM SELECTION (Cost-Based ML)")
        print("=" * 60)
        print(f"  Policy          : {signals.policy}")
        print(f"  Security Floor  : {signals.security_mode} -> allowed KEMs: {allowed_kems}")
        print(f"  Load (1min avg) : {signals.load1:.2f}")
        print(f"  RTT             : {f'{signals.rtt_ms:.1f} ms' if signals.rtt_ms else 'N/A'}")
        print(f"  Jitter          : {f'{signals.jitter_ms:.1f} ms' if signals.jitter_ms else 'N/A'}")
        print(f"  Net Class       : {signals.net_class}")
        print(f"  ML Enabled      : {model_bundle is not None}")
        print("-" * 60)
        print(f"  CHOSEN GROUP    : {chosen}")
        print(f"  Mode            : {mode}")
        print("-" * 60)
        
        if ml_details.get("predictions"):
            print("  ML Cost Predictions & Scoring (lower score = better):")
            print()
            breakdown = ml_details.get("breakdown", {})
            for kem, pred in ml_details["predictions"].items():
                score = ml_details["scores"].get(kem, 0)
                bd = breakdown.get(kem, {})
                marker = " <-- BEST" if kem == ml_details.get("best_kem") else ""
                print(f"    {kem}:")
                print(f"      Predicted: duration={bd.get('duration_ms', pred['duration_ms']):.2f}ms, "
                      f"bytes={bd.get('bytes', pred['bytes']):.0f}")
                if bd:
                    print(f"      Score components:")
                    print(f"        duration_cost  = {bd.get('duration_cost', 0):.4f} (w={bd.get('weights', '').split(',')[0].split('=')[1] if bd.get('weights') else '?'})")
                    print(f"        bytes_cost     = {bd.get('bytes_cost', 0):.4f}")
                    print(f"        security_pen   = {bd.get('security_penalty', 0):.4f} (level={bd.get('security_level', '?')})")
                    print(f"        TOTAL SCORE    = {score:.4f}{marker}")
                print()
        else:
            print(f"  Reason: {reason}")
        print("=" * 60)

    if args.run:
        rc = run_handshake(chosen, mode, args.port, args.capture)
        sys.exit(rc)

if __name__ == "__main__":
    main()
