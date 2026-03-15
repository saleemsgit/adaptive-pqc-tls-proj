#!/usr/bin/env python3
from joblib import load
from pathlib import Path

bundle = load(Path.home() / "pqc_bench" / "models" / "cost_models.joblib")
print("Bundle keys:", list(bundle.keys()))
print("Models available:", list(bundle["models"].keys()))
print("Feature columns:", bundle["feature_columns"])

# Test prediction
import numpy as np
features = bundle["feature_columns"]
x = {c: 0 for c in features}
x["e6b_flow_duration_ms"] = 100
x["e8_proto_context_TLSv1.3"] = 1
X = np.array([[x.get(c, 0) for c in features]])
print("\nTest feature vector shape:", X.shape)

for kem in ["x25519", "mlkem768", "mlkem1024"]:
    if kem in bundle["models"]:
        model = bundle["models"][kem]["duration"]
        if model:
            pred = model.predict(X)
            print(f"  {kem} duration prediction: {pred[0]:.2f} ms")
