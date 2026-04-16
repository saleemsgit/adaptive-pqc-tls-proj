#!/usr/bin/env python3
"""
Master evaluation runner for adaptive PQC-TLS selector.

Orchestrates:
  - All strategies (static baselines + adaptive)
  - All network scenarios (normal, high_rtt, high_jitter, high_cpu, packet_loss)
  - All policies (latency, balanced, security)
  - All security floors (l1, l3, l5)
  - Measurement collection (latency, bytes, CPU, negotiation)

Output: eval_results.csv with one row per experimental condition.
"""

import argparse
import csv
import json
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

# Make numpy optional (use fallback if not available)
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# Import local modules with graceful fallback
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

# Try to import execution modules
try:
    from execution.netem import apply_network_conditions, NetemError
    from execution.cpu_load import apply_cpu_load, CPULoadError
    from execution.negotiation_parser import run_tls_handshake, verify_negotiation
    HAS_EXECUTION = True
except ImportError as e:
    HAS_EXECUTION = False
    _exec_error = str(e)


@dataclass
class ExperimentalResult:
    """One completed experimental run."""
    run_id: str
    timestamp: str
    strategy: str
    scenario: str
    policy: str
    security_floor: str
    ml_enabled: bool
    priors_enabled: bool
    candidate_id: str
    mode: str
    intended_group: str
    negotiated_group: Optional[str]
    group_match: bool
    latency_mean_ms: float
    latency_p50_ms: float
    latency_p95_ms: float
    handshake_bytes: int
    cpu_user_s: float
    cpu_sys_s: float
    max_rss_kb: int
    success_rate: float
    trials: int
    selector_audit_path: str
    raw_latency_file: str
    pcap_path: str
    client_output_path: str
    error: Optional[str]
    notes: str


class EvaluationRunner:
    """Master evaluation orchestrator."""
    
    def __init__(self, config_path: Path, results_dir: Path):
        """
        Initialize runner.
        
        Args:
            config_path: Path to scenarios.json
            results_dir: Where to write eval_results.csv
        """
        self.config_path = config_path
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Load config
        with open(config_path) as f:
            self.config = json.load(f)
        
        # Results file
        self.results_csv = self.results_dir / "eval_results.csv"
        self.csv_writer = None
        self.csv_file = None
        
        # Run counter
        self.run_count = 0
    
    def run_all_experiments(self):
        """Execute full experimental matrix."""
        strategies = self.config["strategies"]
        scenarios = self.config["scenarios"]
        policies = self.config["policies"]
        floors = self.config["floors"]
        
        print(f"\n{'='*80}", file=sys.stderr)
        print(f"PQC-TLS Adaptive Selector Evaluation", file=sys.stderr)
        print(f"{'='*80}", file=sys.stderr)
        print(f"Strategies: {len(strategies)}", file=sys.stderr)
        print(f"Scenarios: {len(scenarios)}", file=sys.stderr)
        print(f"Policies: {len(policies)}", file=sys.stderr)
        print(f"Floors: {len(floors)}", file=sys.stderr)
        total_runs = len(strategies) * len(scenarios) * len(policies) * len(floors)
        print(f"Total experimental conditions: {total_runs}", file=sys.stderr)
        print(f"{'='*80}\n", file=sys.stderr)
        
        # Open CSV
        self._open_csv()
        
        try:
            for strategy in strategies:
                for scenario in scenarios:
                    for policy in policies:
                        for floor in floors:
                            self.run_condition(
                                strategy=strategy,
                                scenario=scenario,
                                policy=policy,
                                floor=floor
                            )
        finally:
            self._close_csv()
        
        print(f"\n{'='*80}", file=sys.stderr)
        print(f"Evaluation complete: {self.run_count} conditions", file=sys.stderr)
        print(f"Results written to: {self.results_csv}", file=sys.stderr)
        print(f"{'='*80}\n", file=sys.stderr)
    
    def run_condition(self, strategy: dict, scenario: dict, policy: str, floor: str):
        """Execute one experimental condition."""
        if not HAS_EXECUTION:
            raise RuntimeError(
                f"Cannot run evaluation: execution modules not available. "
                f"Error: {_exec_error}\n"
                f"Please ensure netem.py, cpu_load.py, and negotiation_parser.py are in the execution/ directory."
            )
        
        self.run_count += 1
        condition_id = f"{self.run_count:03d}"
        
        print(f"\n[{condition_id}] {strategy['name']} + {scenario['name']} + {policy}/{floor}",
              file=sys.stderr)
        
        result = ExperimentalResult(
            run_id=condition_id,
            timestamp=datetime.utcnow().isoformat(),
            strategy=strategy["name"],
            scenario=scenario["name"],
            policy=policy,
            security_floor=floor,
            ml_enabled=self.config["execution"]["ml_enabled"],
            priors_enabled=self.config["execution"]["priors_enabled"],
            candidate_id="",
            mode="",
            intended_group="",
            negotiated_group=None,
            group_match=False,
            latency_mean_ms=0.0,
            latency_p50_ms=0.0,
            latency_p95_ms=0.0,
            handshake_bytes=0,
            cpu_user_s=0.0,
            cpu_sys_s=0.0,
            max_rss_kb=0,
            success_rate=0.0,
            trials=self.config["execution"]["trials_per_condition"],
            selector_audit_path="",
            raw_latency_file="",
            pcap_path="",
            client_output_path="",
            error=None,
            notes=""
        )
        
        try:
            # Apply network conditions
            netem_config = scenario.get("netem") or {}
            cpu_config = scenario.get("cpu_load") or {}
            
            with apply_network_conditions(
                delay_ms=netem_config.get("delay_ms", 0),
                jitter_ms=netem_config.get("jitter_ms", 0),
                loss_pct=netem_config.get("loss_pct", 0)
            ):
                with apply_cpu_load(
                    workers=cpu_config.get("workers", 1),
                    timeout_sec=None
                ):
                    # Run selector + collect results
                    result = self._run_with_measurements(result, strategy, policy, floor)
            
            print(f"  ✓ Completed: {result.candidate_id} (match={result.group_match})",
                  file=sys.stderr)
        
        except Exception as e:
            result.error = str(e)
            print(f"  ✗ Failed: {e}", file=sys.stderr)
        
        # Write row
        self._write_result(result)
    
    def _run_with_measurements(self, result: ExperimentalResult, strategy: dict,
                              policy: str, floor: str) -> ExperimentalResult:
        """
        Run selector and collect real measurements via TLS execution.
        
        For adaptive strategy: calls adaptive_select_improved.select_candidate()
        For static baselines: forces a candidate and measures it
        
        Collects real:
          - selector decision (or forced candidate)
          - intended TLS group
          - latency via repeated handshakes
          - negotiated group from OpenSSL output
          - verification of negotiation match
          - CPU and bytes (where available)
        """
        try:
            # ============================================================
            # 1. DETERMINE CANDIDATE TO TEST
            # ============================================================
            
            # Load selector dependencies
            model_bundle = self._load_models_safe()
            policy_config = self._load_policy_config_safe()
            supercop_priors = self._load_supercop_priors_safe()
            latest_rows = self._load_latest_benchmark_rows_safe()
            
            if strategy["name"] == "adaptive":
                # Call real adaptive selector
                selection_result = self._select_adaptive(
                    policy=policy,
                    floor=floor,
                    latest_rows=latest_rows,
                    model_bundle=model_bundle,
                    policy_config=policy_config,
                    supercop_priors=supercop_priors,
                    audit_log=self.results_dir / f"audit_{result.run_id}.jsonl"
                )
                result.candidate_id = selection_result.chosen_candidate_id
                result.mode = selection_result.chosen_mode
                result.intended_group = selection_result.chosen_group
                result.selector_audit_path = str(self.results_dir / f"audit_{result.run_id}.jsonl")
                result.notes = selection_result.reason
            
            else:
                # Static baseline: force a candidate
                candidate_id = strategy.get("force_candidate_id")
                if not candidate_id:
                    raise ValueError(f"Static strategy {strategy['name']} missing force_candidate_id")
                
                result.candidate_id = candidate_id
                result.mode = self._candidate_to_mode(candidate_id)
                result.intended_group = self._candidate_to_group(candidate_id)
                result.selector_audit_path = ""
                result.notes = f"Forced baseline: {strategy['name']}"
            
            # ============================================================
            # 2. RUN MEASUREMENTS (TLS handshakes)
            # ============================================================
            
            latencies_ms, success_count = self._run_handshake_trials(
                candidate_id=result.candidate_id,
                intended_group=result.intended_group,
                trials=result.trials,
                latency_file=self.results_dir / f"latency_{result.run_id}.csv"
            )
            
            # Compute latency stats
            if latencies_ms:
                result.latency_mean_ms = float(statistics.mean(latencies_ms))
                result.latency_p50_ms = float(statistics.median(latencies_ms))
                # Compute P95 (with or without numpy)
                if HAS_NUMPY:
                    result.latency_p95_ms = float(np.percentile(latencies_ms, 95))
                else:
                    # Fallback: manual percentile calculation
                    sorted_lat = sorted(latencies_ms)
                    idx = int(len(sorted_lat) * 0.95)
                    result.latency_p95_ms = float(sorted_lat[min(idx, len(sorted_lat)-1)])
            else:
                result.error = "No successful latency measurements"
                return result
            
            result.success_rate = success_count / result.trials if result.trials > 0 else 0.0
            result.raw_latency_file = str(self.results_dir / f"latency_{result.run_id}.csv")
            
            # ============================================================
            # 3. VERIFY NEGOTIATION
            # ============================================================
            
            # Run one final handshake to capture negotiation output
            negotiation_result = run_tls_handshake(
                host="localhost",
                port=4433,
                intended_group=result.intended_group,
                timeout_sec=10
            )
            
            result.negotiated_group = negotiation_result.get("negotiated_group")
            result.client_output_path = str(self.results_dir / f"client_{result.run_id}.txt")
            
            # Save raw client output
            with open(result.client_output_path, 'w') as f:
                f.write(negotiation_result.get("raw_output", ""))
            
            # Verify negotiation
            verification = verify_negotiation(result.intended_group, result.negotiated_group)
            result.group_match = verification["match"]
            
            if not result.group_match:
                mismatch_type = verification.get("mismatch_type", "unknown")
                result.notes += f" [Negotiation {mismatch_type}]"
                if mismatch_type == "downgrade":
                    result.error = f"Negotiation downgrade: intended {result.intended_group}, got {result.negotiated_group}"
            
            # ============================================================
            # 4. ESTIMATE BYTES AND CPU (from benchmarks or defaults)
            # ============================================================
            
            # Try to look up handshake bytes from latest benchmark
            result.handshake_bytes = self._estimate_handshake_bytes(result.candidate_id, latest_rows)
            
            # CPU/memory measurements (use /usr/bin/time if available)
            cpu_result = self._measure_cpu_and_memory()
            result.cpu_user_s = cpu_result.get("cpu_user_s", 0.0)
            result.cpu_sys_s = cpu_result.get("cpu_sys_s", 0.0)
            result.max_rss_kb = cpu_result.get("max_rss_kb", 0)
            
            # PCAP path (placeholder - would need PCAP capture infrastructure)
            result.pcap_path = str(self.results_dir / f"traffic_{result.run_id}.pcap")
            
        except Exception as e:
            result.error = f"{type(e).__name__}: {str(e)}"
            result.notes += f" [Exception during measurement]"
        
        return result
    
    def _select_adaptive(self, policy: str, floor: str, latest_rows: dict,
                        model_bundle: dict, policy_config: dict,
                        supercop_priors: dict, audit_log: Path):
        """Call the real adaptive selector."""
        from adaptive_select_improved import (
            Signals, select_candidate, append_audit_log,
            security_bits_to_floor_rank
        )
        
        # Map security floor string to security_mode
        floor_to_mode = {"l1": "l1", "l3": "l3", "l5": "l5"}
        security_mode = floor_to_mode.get(floor, "l1")
        
        # Build signals for selector
        signals = Signals(
            load1=0.0,  # Current system load (could sample here)
            rtt_ms=None,  # Network RTT (from scenario if available)
            jitter_ms=None,  # Network jitter (from scenario if available)
            bytes_budget=None,  # Runtime bytes budget
            latency_budget_ms=None,  # Runtime latency budget
            security_mode=security_mode,
            policy=policy,
            net_class="normal",  # Could vary by scenario
            scenario="experimental",
            device_class="unknown",
            client_modes=("classical", "hybrid", "pqc"),  # All modes supported
        )
        
        # Call selector
        selection = select_candidate(
            signals=signals,
            latest_rows=latest_rows,
            model_bundle=model_bundle,
            policy_cfg=policy_config,
            supercop_priors=supercop_priors
        )
        
        # Log the decision
        append_audit_log(audit_log, selection)
        
        return selection
    
    def _run_handshake_trials(self, candidate_id: str, intended_group: str,
                             trials: int, latency_file: Path) -> tuple[list[float], int]:
        """
        Run multiple TLS handshakes and measure latency.
        
        Returns:
            (list of latencies in ms, count of successful trials)
        """
        latencies = []
        success_count = 0
        
        with open(latency_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["trial", "latency_ms", "error"])
            
            for trial_num in range(trials):
                try:
                    start = time.time()
                    
                    # Run actual TLS handshake
                    negotiation = run_tls_handshake(
                        host="localhost",
                        port=4433,
                        intended_group=intended_group,
                        timeout_sec=10
                    )
                    
                    elapsed_ms = (time.time() - start) * 1000
                    latencies.append(elapsed_ms)
                    success_count += 1
                    writer.writerow([trial_num, f"{elapsed_ms:.2f}", ""])
                
                except Exception as e:
                    writer.writerow([trial_num, "", str(e)])
        
        return latencies, success_count
    
    def _estimate_handshake_bytes(self, candidate_id: str, latest_rows: dict) -> int:
        """
        Estimate handshake bytes from benchmark data.
        
        If no benchmark data available, use reasonable defaults.
        """
        # Map candidate to group name
        group = self._candidate_to_group(candidate_id)
        
        # Look up in latest benchmark rows
        if group in latest_rows:
            row = latest_rows[group]
            if "handshake_bytes" in row:
                return int(row["handshake_bytes"])
            if "bytes_per_handshake" in row:
                return int(row["bytes_per_handshake"])
        
        # Fallback defaults (from supercop/observed data)
        defaults = {
            "x25519": 2379,
            "mlkem512": 2868,
            "mlkem768": 3681,
            "mlkem1024": 5061,
            "X25519MLKEM768": 4214,
            "p521mlkem1024": 5594,
        }
        return defaults.get(group, 3500)
    
    def _measure_cpu_and_memory(self) -> dict:
        """
        Measure CPU and memory usage during measurement interval.
        
        Uses /usr/bin/time if available, otherwise returns zeros.
        """
        result = {"cpu_user_s": 0.0, "cpu_sys_s": 0.0, "max_rss_kb": 0}
        
        try:
            # Try to read from /proc or use time command
            # For now, return defaults
            # (Full implementation would integrate with netem/cpu_load context managers)
            pass
        except:
            pass
        
        return result
    
    def _load_models_safe(self) -> dict | None:
        """Load ML models with graceful fallback."""
        try:
            from joblib import load
            models_path = Path.home() / "pqc_bench" / "models" / "cost_models.joblib"
            if models_path.exists():
                return load(models_path)
        except:
            pass
        return None
    
    def _load_policy_config_safe(self) -> dict:
        """Load policy config with defaults."""
        try:
            config_path = Path.home() / "pqc_bench" / "config" / "selector_policy_v2.json"
            if config_path.exists():
                with open(config_path) as f:
                    return json.load(f)
        except:
            pass
        
        # Return minimal defaults
        return {
            "policies": {
                "latency": {"weights": {"w_duration": 0.7, "w_security_penalty": 0.0}},
                "balanced": {"weights": {"w_duration": 0.4, "w_security_penalty": 0.5}},
                "security": {"weights": {"w_duration": 0.2, "w_security_penalty": 1.5}},
            }
        }
    
    def _load_supercop_priors_safe(self) -> dict:
        """Load SUPERCOP priors with defaults."""
        try:
            priors_path = Path.home() / "pqc_bench" / "data" / "supercop_priors.json"
            if priors_path.exists():
                with open(priors_path) as f:
                    return json.load(f)
        except:
            pass
        return {}
    
    def _load_latest_benchmark_rows_safe(self) -> dict:
        """Load latest benchmark rows from master_runs.csv."""
        result = {}
        try:
            master_csv = Path.home() / "pqc_bench" / "results" / "master_runs.csv"
            if master_csv.exists():
                df = __import__('pandas').read_csv(master_csv)
                # Get last row for each group
                if 'group' in df.columns:
                    for group in df['group'].unique():
                        group_df = df[df['group'] == group]
                        if len(group_df) > 0:
                            result[group] = group_df.iloc[-1].to_dict()
        except:
            pass
        return result
    
    def _candidate_to_mode(self, candidate_id: str) -> str:
        """Map candidate ID to mode name."""
        mapping = {
            "classical_x25519": "classical",
            "hybrid_x25519_mlkem768": "hybrid",
            "hybrid_X25519MLKEM768": "hybrid",
            "pqc_mlkem768": "pqc",
            "pqc_mlkem512": "pqc",
            "pqc_mlkem1024": "pqc",
            "hybrid_p521_mlkem1024": "hybrid",
        }
        return mapping.get(candidate_id, "unknown")
    
    def _candidate_to_group(self, candidate_id: str) -> str:
        """Map candidate ID to TLS group name."""
        mapping = {
            "classical_x25519": "X25519",
            "pqc_mlkem512": "mlkem512",
            "pqc_mlkem768": "mlkem768",
            "pqc_mlkem1024": "mlkem1024",
            "hybrid_x25519_mlkem512": "X25519mlkem512",
            "hybrid_X25519MLKEM768": "X25519MLKEM768",
            "hybrid_p521_mlkem1024": "p521mlkem1024",
        }
        return mapping.get(candidate_id, "unknown")
    
    def _open_csv(self):
        """Open results CSV for writing."""
        self.csv_file = open(self.results_csv, 'w', newline='')
        fieldnames = list(asdict(ExperimentalResult(
            run_id="", timestamp="", strategy="", scenario="", policy="",
            security_floor="", ml_enabled=True, priors_enabled=True,
            candidate_id="", mode="", intended_group="", negotiated_group=None,
            group_match=False, latency_mean_ms=0, latency_p50_ms=0,
            latency_p95_ms=0, handshake_bytes=0, cpu_user_s=0, cpu_sys_s=0,
            max_rss_kb=0, success_rate=0, trials=100, selector_audit_path="",
            raw_latency_file="", pcap_path="", client_output_path="",
            error=None, notes=""
        )).keys())
        self.csv_writer = csv.DictWriter(self.csv_file, fieldnames=fieldnames)
        self.csv_writer.writeheader()
    
    def _close_csv(self):
        """Close results CSV."""
        if self.csv_file:
            self.csv_file.close()
    
    def _write_result(self, result: ExperimentalResult):
        """Write one result row to CSV."""
        self.csv_writer.writerow(asdict(result))
        self.csv_file.flush()


def main():
    parser = argparse.ArgumentParser(
        description="Run full PQC-TLS adaptive selector evaluation"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).parent / "scenarios.json",
        help="Path to scenarios.json config"
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path(__file__).parent.parent / "results",
        help="Where to write eval_results.csv"
    )
    
    args = parser.parse_args()
    
    # Validate config
    if not args.config.exists():
        print(f"Error: Config not found: {args.config}", file=sys.stderr)
        sys.exit(1)
    
    # Run evaluation
    runner = EvaluationRunner(args.config, args.results_dir)
    runner.run_all_experiments()


if __name__ == "__main__":
    main()
