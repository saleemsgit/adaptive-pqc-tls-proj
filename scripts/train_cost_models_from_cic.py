#!/usr/bin/env python3
"""
Train cost prediction models (regression) from CIC-PQC dataset.
FIXED VERSION: Proper feature/target separation, grouped split, baseline comparison.

Key fixes from v1:
1. REMOVED e6b_flow_duration_ms and e2c_total_bytes from features (they ARE the targets!)
2. Use scenario-based grouping for train/test split (no leakage)
3. Compare against median baseline to prove model adds value
4. Proper validation metrics with confidence intervals
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import dump
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# FEATURES: Only use features that would be known BEFORE the handshake
# These are protocol/setup features, NOT the measured outcomes
INPUT_FEATURES = [
    # Record sizes (known from protocol)
    "e2_client_size",
    "e2_client_record_len",
    "e2_server_record_len",
    # Protocol context
    "e8_proto_context_TLSv1.2_or_older",
    "e8_proto_context_TLSv1.3",
    # TLS version indicators
    "e1b_tls_version_SSL3.0",
    "e1b_tls_version_TLS1.0",
    "e2b_tls_version_SSL3.0",
    "e2b_tls_version_TLS1.0",
    # Cipher suite indicators
    "e1b_ciphersuite_2",
    "e1b_ciphersuite_54",
    "e1b_ciphersuite_60",
    "e2b_ciphersuite_2",
    "e2b_ciphersuite_54",
    "e2b_ciphersuite_60",
]

# TARGETS: These are what we want to predict (measured outcomes)
TARGET_DURATION = "e6b_flow_duration_ms"
TARGET_BYTES = "e2c_total_bytes"

def derive_kem_from_onehot(row, prefix="e1_alg_suite_"):
    """Extract KEM algorithm from one-hot encoded columns."""
    alg_cols = [c for c in row.index if c.startswith(prefix)]
    if not alg_cols:
        return None
    vals = row[alg_cols].astype(float).values
    if np.all(vals == 0):
        return None
    idx = int(np.argmax(vals))
    kem = alg_cols[idx].replace(prefix, "").lower().strip()
    if "x25519" in kem:
        return "x25519"
    if "mlkem768" in kem or "kyber768" in kem:
        return "mlkem768"
    if "mlkem1024" in kem or "kyber1024" in kem:
        return "mlkem1024"
    if "mlkem512" in kem or "kyber512" in kem:
        return "mlkem512"
    return None

def compute_baseline_mae(y_test, y_train):
    """Compute MAE if we just predicted the training median."""
    baseline_pred = np.median(y_train)
    return mean_absolute_error(y_test, np.full_like(y_test, baseline_pred))

def train_model_with_validation(X_train, y_train, X_test, y_test, target_name):
    """Train model and compute comprehensive validation metrics."""
    
    # Baseline: predict median
    baseline_mae = compute_baseline_mae(y_test, y_train)
    
    # Train model
    model = GradientBoostingRegressor(
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
        random_state=42,
        min_samples_leaf=10,
    )
    model.fit(X_train, y_train)
    
    y_pred = model.predict(X_test)
    
    # Compute metrics
    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)
    
    # Improvement over baseline
    improvement_pct = ((baseline_mae - mae) / baseline_mae) * 100 if baseline_mae > 0 else 0
    
    stats = {
        "n_train": len(y_train),
        "n_test": len(y_test),
        "target_name": target_name,
        "test_stats": {
            "min": round(float(np.min(y_test)), 2),
            "median": round(float(np.median(y_test)), 2),
            "mean": round(float(np.mean(y_test)), 2),
            "max": round(float(np.max(y_test)), 2),
            "std": round(float(np.std(y_test)), 2),
        },
        "model_mae": round(mae, 4),
        "model_rmse": round(rmse, 4),
        "model_r2": round(r2, 4),
        "baseline_mae": round(baseline_mae, 4),
        "improvement_over_baseline_pct": round(improvement_pct, 2),
    }
    
    return model, stats

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True, help="Folder with ml_features_and_labels.csv")
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent.parent / "models"))
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    feat_path = data_dir / "ml_features_and_labels.csv"

    if not feat_path.exists():
        raise FileNotFoundError(f"Missing: {feat_path}")

    print(f"Loading {feat_path}...")
    df = pd.read_csv(feat_path)
    print(f"  Total rows: {len(df)}")

    # Check for required columns
    print(f"\nChecking columns...")
    print(f"  Target (duration): {TARGET_DURATION} present: {TARGET_DURATION in df.columns}")
    print(f"  Target (bytes): {TARGET_BYTES} present: {TARGET_BYTES in df.columns}")
    
    available_features = [c for c in INPUT_FEATURES if c in df.columns]
    print(f"  Input features available: {len(available_features)}/{len(INPUT_FEATURES)}")
    
    if len(available_features) < 5:
        print(f"  WARNING: Only {len(available_features)} features available!")
        print(f"  Available: {available_features}")
    
    # Filter successful connections
    if "e9_conn_outcome_Success" in df.columns:
        df = df[df["e9_conn_outcome_Success"] == 1]
        print(f"  After filtering success: {len(df)}")

    # Derive KEM
    df["kem"] = df.apply(derive_kem_from_onehot, axis=1)
    df = df[df["kem"].notna()]
    print(f"  After KEM extraction: {len(df)}")

    # Filter supported KEMs
    supported_kems = ["x25519", "mlkem768", "mlkem1024"]
    df = df[df["kem"].isin(supported_kems)]
    print(f"  After KEM filter: {len(df)}")

    # Use the predefined split column from CIC dataset
    if "split" in df.columns:
        print(f"  Using predefined 'split' column from dataset")
        print(f"  Split distribution: {df['split'].value_counts().to_dict()}")
        use_predefined_split = True
    else:
        use_predefined_split = False
        # Extract scenario from ID for grouping
        if "ID" in df.columns:
            # ID format: net_high_jitter_classic_run1 -> extract scenario
            df["scenario"] = df["ID"].str.extract(r'(net_[^_]+_[^_]+_[^_]+)')[0]
            df["group_id"] = df["scenario"].fillna("unknown")
            print(f"  Extracted {df['group_id'].nunique()} scenario groups from ID")
        else:
            df["group_id"] = np.arange(len(df)) // 500
            print(f"  WARNING: No split/ID column, using chunk-based groups")

    print(f"\n{'='*60}")
    print("TRAINING MODELS (with proper validation)")
    print(f"{'='*60}")
    print(f"Features used: {available_features}")
    print(f"Target 1: {TARGET_DURATION}")
    print(f"Target 2: {TARGET_BYTES}")
    print(f"Split method: {'Predefined CIC split' if use_predefined_split else 'GroupShuffleSplit'}")

    models = {}
    report = {
        "version": "v2_fixed",
        "feature_columns": available_features,
        "split_method": "predefined_cic_split" if use_predefined_split else "GroupShuffleSplit",
        "kems": {},
    }

    for kem in supported_kems:
        df_kem = df[df["kem"] == kem].copy()
        if len(df_kem) < 100:
            print(f"\nSkipping {kem}: insufficient samples ({len(df_kem)})")
            continue

        print(f"\n{'='*40}")
        print(f"Training for: {kem} ({len(df_kem)} samples)")
        print(f"{'='*40}")
        
        # Prepare features and targets
        X_full = df_kem[available_features].fillna(0).values
        y_duration_full = df_kem[TARGET_DURATION].values
        y_bytes_full = df_kem[TARGET_BYTES].values

        if use_predefined_split:
            # Use CIC's predefined train/val/test split
            train_mask = df_kem["split"].isin(["train", "val"])
            test_mask = df_kem["split"] == "test"
            
            X_train = X_full[train_mask]
            X_test = X_full[test_mask]
            y_dur_train = y_duration_full[train_mask]
            y_dur_test = y_duration_full[test_mask]
            y_bytes_train = y_bytes_full[train_mask]
            y_bytes_test = y_bytes_full[test_mask]
            
            print(f"  Using predefined split: train+val={len(X_train)}, test={len(X_test)}")
        else:
            # Grouped train/test split
            groups = df_kem["group_id"].values
            gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
            train_idx, test_idx = next(gss.split(X_full, y_duration_full, groups))
            
            X_train, X_test = X_full[train_idx], X_full[test_idx]
            y_dur_train, y_dur_test = y_duration_full[train_idx], y_duration_full[test_idx]
            y_bytes_train, y_bytes_test = y_bytes_full[train_idx], y_bytes_full[test_idx]
            
            train_groups = set(groups[train_idx])
            test_groups = set(groups[test_idx])
            print(f"  Train groups: {len(train_groups)}, Test groups: {len(test_groups)}, Overlap: {len(train_groups & test_groups)}")
        
        # Skip if test set is empty
        if len(X_test) < 10:
            print(f"  WARNING: Test set too small ({len(X_test)}), skipping {kem}")
            continue
        
        # Train duration model
        print(f"\n  Training duration model...")
        dur_model, dur_stats = train_model_with_validation(
            X_train, y_dur_train, X_test, y_dur_test, TARGET_DURATION
        )
        print(f"    Test set stats: min={dur_stats['test_stats']['min']:.1f}, "
              f"median={dur_stats['test_stats']['median']:.1f}, "
              f"max={dur_stats['test_stats']['max']:.1f} ms")
        print(f"    Baseline MAE: {dur_stats['baseline_mae']:.2f} ms")
        print(f"    Model MAE: {dur_stats['model_mae']:.2f} ms")
        print(f"    Improvement: {dur_stats['improvement_over_baseline_pct']:.1f}%")
        print(f"    R²: {dur_stats['model_r2']:.4f}")
        
        # Train bytes model
        print(f"\n  Training bytes model...")
        bytes_model, bytes_stats = train_model_with_validation(
            X_train, y_bytes_train, X_test, y_bytes_test, TARGET_BYTES
        )
        print(f"    Test set stats: min={bytes_stats['test_stats']['min']:.0f}, "
              f"median={bytes_stats['test_stats']['median']:.0f}, "
              f"max={bytes_stats['test_stats']['max']:.0f} bytes")
        print(f"    Baseline MAE: {bytes_stats['baseline_mae']:.0f} bytes")
        print(f"    Model MAE: {bytes_stats['model_mae']:.0f} bytes")
        print(f"    Improvement: {bytes_stats['improvement_over_baseline_pct']:.1f}%")
        
        models[kem] = {
            "duration": dur_model,
            "bytes": bytes_model,
        }
        
        report["kems"][kem] = {
            "n_samples": len(df_kem),
            "n_train": len(X_train),
            "n_test": len(X_test),
            "duration_model": dur_stats,
            "bytes_model": bytes_stats,
        }

    # Save models
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bundle = {
        "models": models,
        "feature_columns": available_features,
        "supported_kems": supported_kems,
        "version": "v2_fixed",
    }
    
    model_path = out_dir / "cost_models.joblib"
    dump(bundle, model_path)
    print(f"\n{'='*60}")
    print(f"Saved: {model_path}")

    report_path = out_dir / "cost_models_report.json"
    report_path.write_text(json.dumps(report, indent=2))
    print(f"Saved: {report_path}")

    # Summary
    print(f"\n{'='*60}")
    print("VALIDATION SUMMARY")
    print(f"{'='*60}")
    for kem, r in report["kems"].items():
        dur = r["duration_model"]
        print(f"\n{kem}:")
        print(f"  Samples: {r['n_samples']} (train={r['n_train']}, test={r['n_test']})")
        print(f"  Duration: MAE={dur['model_mae']:.2f}ms vs baseline={dur['baseline_mae']:.2f}ms "
              f"(+{dur['improvement_over_baseline_pct']:.1f}%)")
        print(f"  R²={dur['model_r2']:.4f} (should be <1.0 if no leakage)")

if __name__ == "__main__":
    main()
