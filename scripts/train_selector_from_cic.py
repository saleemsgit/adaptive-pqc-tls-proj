#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import dump
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split

# ---- Helpers ----

def find_join_key(a_cols, b_cols):
    # Common typical keys
    candidates = ["session_id", "session", "id", "flow_id", "uuid"]
    for c in candidates:
        if c in a_cols and c in b_cols:
            return c
    # fallback: first common column name
    commons = [c for c in a_cols if c in b_cols]
    if not commons:
        raise ValueError("Could not find a join key between features CSV and scenario manifest CSV.")
    return commons[0]

def derive_kem_from_onehot(row, prefix="e1_alg_suite_"):
    alg_cols = [c for c in row.index if c.startswith(prefix)]
    if not alg_cols:
        return None
    vals = row[alg_cols].astype(float).values
    if np.all(vals == 0):
        return None
    return alg_cols[int(np.argmax(vals))].replace(prefix, "").lower().strip()

def scenario_to_netclass(s) -> str:
    if pd.isna(s):
        return "normal"
    s = str(s).lower()
    # You can expand this once you inspect actual scenario names.
    if "high_jitter" in s or "jitter" in s:
        return "high_jitter"
    if "loss" in s:
        return "loss"
    if "delay" in s or "high_rtt" in s or "latency" in s:
        return "high_rtt"
    return "normal"

def allowed_kems_for_floor(security_mode: str):
    # This is KEM-level, not your OpenSSL group string.
    # We keep it aligned with what CIC dataset likely contains (x25519, mlkem768, mlkem1024).
    # If your dataset has mlkem512 too, add it here.
    if security_mode == "l5":
        return ["mlkem1024"]
    if security_mode == "l3":
        return ["mlkem768", "mlkem1024"]
    return ["x25519", "mlkem768", "mlkem1024"]

def score_row(row, policy: str):
    # Targets from dataset:
    # e6b_flow_duration_ms = handshake duration (ms)
    # e2c_total_bytes      = total handshake bytes
    dur = float(row["e6b_flow_duration_ms"])
    byt = float(row["e2c_total_bytes"])

    # Simple, defendable scoring. Tune weights later if you want.
    if policy == "latency":
        return dur
    if policy == "security":
        # still minimize duration, but add mild penalty for bytes
        return dur + 0.02 * byt
    # balanced
    return dur + 0.01 * byt

# ---- Main ----

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True, help="Folder containing ml_features_and_labels.csv and scenario_manifest.csv")
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent.parent / "models"), help="Where to write selector_model.joblib and metadata.json")
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    feat_path = data_dir / "ml_features_and_labels.csv"
    scen_path = data_dir / "scenario_manifest.csv"

    if not feat_path.exists() or not scen_path.exists():
        raise FileNotFoundError("Missing ml_features_and_labels.csv or scenario_manifest.csv in data-dir")

    df_feat = pd.read_csv(feat_path)
    df_scen = pd.read_csv(scen_path)

    join_key = find_join_key(df_feat.columns, df_scen.columns)
    df = df_feat.merge(df_scen, on=join_key, how="left")

    # Find scenario column name (best guess)
    scen_col = None
    for c in df.columns:
        cl = c.lower()
        if "scenario" in cl or "manifest" in cl or "testbed" in cl:
            scen_col = c
            break
    if scen_col is None:
        # fallback: use the last column from manifest
        scen_col = df_scen.columns[-1]

    # Filter successful sessions if outcome exists (page says e9_conn_outcome exists)
    if "e9_conn_outcome" in df.columns:
        df = df[df["e9_conn_outcome"].astype(str).str.lower().isin(["success", "ok", "true", "1"])]

    # Derive KEM from one-hot columns
    df["kem"] = df.apply(derive_kem_from_onehot, axis=1)
    df = df[df["kem"].notna()]

    # Keep only KEMs we care about
    df = df[df["kem"].isin(["x25519", "mlkem768", "mlkem1024"])]

    # Derive net class from scenario string
    df["net_class"] = df[scen_col].astype(str).apply(scenario_to_netclass)

    # Build labels: for each (net_class, policy, security_mode) choose KEM minimizing median score
    policies = ["latency", "balanced", "security"]
    floors = ["l1", "l3", "l5"]

    rows = []
    for net_class in sorted(df["net_class"].unique()):
        df_nc = df[df["net_class"] == net_class]

        for policy in policies:
            df_nc = df_nc.copy()
            df_nc["score"] = df_nc.apply(lambda r: score_row(r, policy), axis=1)

            for floor in floors:
                allowed = allowed_kems_for_floor(floor)
                df_allowed = df_nc[df_nc["kem"].isin(allowed)]
                if df_allowed.empty:
                    continue

                # choose kem with lowest median score
                med = df_allowed.groupby("kem")["score"].median().sort_values()
                best_kem = med.index[0]

                rows.append({
                    "net_class": net_class,
                    "policy": policy,
                    "security_mode": floor,
                    "label_best_kem": best_kem,
                })

    train_df = pd.DataFrame(rows).drop_duplicates()
    if train_df.empty:
        raise RuntimeError("No training rows produced. Check scenario parsing and kem filtering.")

    # One-hot encode inputs
    X = pd.get_dummies(train_df[["net_class", "policy", "security_mode"]], drop_first=False)
    y = train_df["label_best_kem"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y if len(np.unique(y)) > 1 else None
    )

    model = RandomForestClassifier(
        n_estimators=300,
        random_state=42,
        class_weight="balanced_subsample",
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    print(classification_report(y_test, y_pred))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    model_path = out_dir / "selector_model.joblib"
    dump({"model": model, "columns": list(X.columns)}, model_path)

    meta = {
        "join_key": join_key,
        "scenario_column_used": scen_col,
        "net_classes": sorted(train_df["net_class"].unique()),
        "policies": policies,
        "floors": floors,
        "labels": sorted(train_df["label_best_kem"].unique()),
    }
    (out_dir / "selector_model_metadata.json").write_text(json.dumps(meta, indent=2))
    print(f"Saved: {model_path}")
    print(f"Saved: {out_dir / 'selector_model_metadata.json'}")

if __name__ == "__main__":
    main()