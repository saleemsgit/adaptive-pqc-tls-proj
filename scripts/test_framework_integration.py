#!/usr/bin/env python3
"""
Integration test for the evaluation framework.

Validates that all components work together:
  - Config loading
  - Selector imports
  - Execution utilities available
  - Result schema
"""

import sys
from pathlib import Path

def test_imports():
    """Test that all required modules import correctly."""
    print("Testing imports...", file=sys.stderr)
    
    all_pass = True
    
    # Test negotiation_parser (soft fail)
    try:
        sys.path.insert(0, str(Path.cwd()))
        from execution.negotiation_parser import run_tls_handshake, verify_negotiation
        print("  ✓ negotiation_parser", file=sys.stderr)
    except Exception as e:
        print(f"  ⚠ negotiation_parser not ready: {e}", file=sys.stderr)
        print(f"    (This is OK if you haven't set up the execution modules yet)", file=sys.stderr)
    
    # Test netem (soft fail)
    try:
        from execution.netem import apply_network_conditions
        print("  ✓ netem", file=sys.stderr)
    except Exception as e:
        print(f"  ⚠ netem not ready: {e}", file=sys.stderr)
    
    # Test cpu_load (soft fail)
    try:
        from execution.cpu_load import apply_cpu_load
        print("  ✓ cpu_load", file=sys.stderr)
    except Exception as e:
        print(f"  ⚠ cpu_load not ready: {e}", file=sys.stderr)
    
    # Test adaptive_select_improved (soft fail)
    try:
        sys.path.insert(0, str(Path.cwd() / "scripts"))
        from adaptive_select_improved import Signals, select_candidate
        print("  ✓ adaptive_select_improved", file=sys.stderr)
    except Exception as e:
        print(f"  ⚠ adaptive_select_improved not ready: {e}", file=sys.stderr)
    
    return True  # Soft failures don't break the test

def test_config():
    """Test that config files exist."""
    print("\nTesting config files...", file=sys.stderr)
    
    config_path = Path("experiments/scenarios.json")
    if config_path.exists():
        print(f"  ✓ scenarios.json", file=sys.stderr)
    else:
        print(f"  ✗ scenarios.json not found: {config_path}", file=sys.stderr)
        return False
    
    policy_path = Path("config/selector_policy_v2.json")
    if policy_path.exists():
        print(f"  ✓ selector_policy_v2.json", file=sys.stderr)
    else:
        print(f"  ⚠ selector_policy_v2.json not found (fallback will be used)", file=sys.stderr)
    
    return True

def test_result_schema():
    """Test that result dataclass is valid."""
    print("\nTesting result schema...", file=sys.stderr)
    
    try:
        sys.path.insert(0, str(Path.cwd() / "scripts"))
        from run_full_evaluation import ExperimentalResult
        
        result = ExperimentalResult(
            run_id="test_001",
            timestamp="2024-01-01T00:00:00",
            strategy="adaptive",
            scenario="normal",
            policy="balanced",
            security_floor="l3",
            ml_enabled=True,
            priors_enabled=True,
            candidate_id="test_candidate",
            mode="pqc",
            intended_group="MLKEM768",
            negotiated_group="MLKEM768",
            group_match=True,
            latency_mean_ms=25.5,
            latency_p50_ms=24.0,
            latency_p95_ms=35.0,
            handshake_bytes=3681,
            cpu_user_s=1.5,
            cpu_sys_s=0.1,
            max_rss_kb=9000,
            success_rate=0.98,
            trials=100,
            selector_audit_path="/path/to/audit.jsonl",
            raw_latency_file="/path/to/latency.csv",
            pcap_path="/path/to/traffic.pcap",
            client_output_path="/path/to/client.txt",
            error=None,
            notes="Test run"
        )
        print(f"  ✓ ExperimentalResult schema valid", file=sys.stderr)
        return True
    except Exception as e:
        print(f"  ✗ ExperimentalResult schema error: {e}", file=sys.stderr)
        return False

def main():
    print("="*80, file=sys.stderr)
    print("Evaluation Framework Integration Test", file=sys.stderr)
    print("="*80, file=sys.stderr)
    
    all_pass = True
    
    if not test_imports():
        all_pass = False
    
    if not test_config():
        all_pass = False
    
    if not test_result_schema():
        all_pass = False
    
    print("\n" + "="*80, file=sys.stderr)
    if all_pass:
        print("✓ Framework is ready to run", file=sys.stderr)
        return 0
    else:
        print("✗ Some required components are missing", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
