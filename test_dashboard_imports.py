#!/usr/bin/env python3
"""
Test dashboard imports and basic functionality.
Run from: cd /home/saleem/pqc_bench && python3 test_dashboard_imports.py
"""
import sys
from pathlib import Path

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent / "scripts"))

try:
    print("✓ Testing basic imports...")
    import pandas as pd
    print("  ✓ pandas")
    import streamlit as st
    print("  ✓ streamlit")
    import json
    print("  ✓ json")
    import numpy as np
    print("  ✓ numpy")
    from joblib import load
    print("  ✓ joblib")
    
    print("\n✓ All imports successful!")
    
    # Test path detection
    print("\n✓ Testing path detection...")
    import platform
    IS_WINDOWS = platform.system() == "Windows"
    print(f"  Running on: {platform.system()}")
    print(f"  Is Windows: {IS_WINDOWS}")
    
    if IS_WINDOWS:
        RESULTS = Path(r"\\wsl.localhost\Ubuntu\home\saleem\pqc_bench\results")
    else:
        RESULTS = Path.home() / "pqc_bench" / "results"
    
    print(f"  Results path: {RESULTS}")
    print(f"  Results exists: {RESULTS.exists()}")
    
    if RESULTS.exists():
        master_runs = RESULTS / "master_runs.csv"
        print(f"  master_runs.csv exists: {master_runs.exists()}")
        if master_runs.exists():
            df = pd.read_csv(master_runs)
            print(f"  ✓ Loaded master_runs.csv: {len(df)} rows")
    
    print("\n✓ Dashboard should load successfully!")
    
except Exception as e:
    print(f"\n✗ Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
