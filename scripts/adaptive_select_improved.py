
#!/usr/bin/env python3
"""
Adaptive TLS mode selector for Post-Quantum TLS experimentation.

This is a replacement for the original selector prototype. It fixes the major
research and engineering gaps identified in the review:

1. Selects among FINAL HANDSHAKE MODES, not just KEM labels.
2. Enforces runtime latency and byte budgets before ranking candidates.
3. Uses explicit candidate metadata instead of brittle string inference.
4. Supports scenario/device-class aware policies.
5. Uses historical benchmark rows as calibration/fallback priors.
6. Produces structured audit logs and JSON-friendly reasoning.
7. Performs safer ML prediction with schema handling and graceful fallback.
8. Preserves policy intent even when ML models are unavailable.
9. Improves test coverage and removes dead pathways.

The selector is still a controller/wrapper around TLS execution scripts, but it
now operates on explicit final TLS mode candidates and enforces policy floors
at the final mode/group level.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import statistics
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from joblib import load

HOME = Path.home()
MASTER = HOME / "pqc_bench" / "results" / "master_runs.csv"
COST_MODELS_PATH = HOME / "pqc_bench" / "models" / "cost_models.joblib"
DEFAULT_POLICY_CONFIG_PATH = HOME / "pqc_bench" / "config" / "selector_policy_v2.json"
DEFAULT_SUPERCOP_PRIORS_PATH = HOME / "pqc_bench" / "data" / "supercop_priors.json"
DEFAULT_AUDIT_LOG = HOME / "pqc_bench" / "results" / "selector_audit.jsonl"

# Explicit mode-level candidate generation.
# Core model requested by examiners: classical / hybrid / pqc around ML-KEM-768.
CANDIDATES: list[dict[str, Any]] = [
    {
        "name": "classical_x25519",
        "mode": "classical",
        "group": "x25519",
        "kem": "x25519",
        "security_bits": 128,
        "description": "Classical TLS 1.3 using X25519",
    },
    {
        "name": "hybrid_x25519_mlkem768",
        "mode": "hybrid",
        "group": "X25519MLKEM768",
        "kem": "mlkem768",
        "security_bits": 192,
        "description": "Hybrid TLS using X25519 + ML-KEM-768",
    },
    {
        "name": "pqc_mlkem768",
        "mode": "pqc",
        "group": "MLKEM768",
        "kem": "mlkem768",
        "security_bits": 192,
        "description": "PQC-only TLS using ML-KEM-768",
    },
    # Optional extensions to keep existing l5 experiments functional.
    {
        "name": "pqc_mlkem1024",
        "mode": "pqc",
        "group": "MLKEM1024",
        "kem": "mlkem1024",
        "security_bits": 256,
        "description": "PQC-only TLS using ML-KEM-1024",
    },
    {
        "name": "hybrid_p521_mlkem1024",
        "mode": "hybrid",
        "group": "p521_mlkem1024",
        "kem": "mlkem1024",
        "security_bits": 256,
        "description": "Hybrid TLS using P-521 + ML-KEM-1024",
    },
]


def security_bits_to_floor_rank(bits: int) -> tuple[str, int]:
    if bits >= 256:
        return "l5", 4
    if bits >= 192:
        return "l3", 3
    return "l1", 1


def build_tls_candidates() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for c in CANDIDATES:
        floor, rank = security_bits_to_floor_rank(int(c["security_bits"]))
        out[c["name"]] = {
            "mode": c["mode"],
            "group": c["group"],
            "kem": c.get("kem", "x25519"),
            "security_bits": int(c["security_bits"]),
            "security_floor": floor,
            "security_rank": rank,
            "hybrid_rank_bonus": 0.5 if c["mode"] == "hybrid" else 0.0,
            "description": c.get("description", c["name"]),
        }
    return out


TLS_CANDIDATES: dict[str, dict[str, Any]] = build_tls_candidates()

# Group aliases keep display names separate from OpenSSL runtime names.
GROUP_RUNTIME_ALIASES = {
    "MLKEM512": "mlkem512",
    "MLKEM768": "mlkem768",
    "MLKEM1024": "mlkem1024",
}

SECURITY_ORDER = {"l1": 1, "l3": 3, "l5": 5}
POLICY_ORDER = ("latency", "balanced", "security")

DEFAULT_POLICY_CONFIG: dict[str, Any] = {
    "policies": {
        "latency": {
            "weights": {
                "w_duration": 0.50,
                "w_bytes": 0.30,
                "w_compute": 0.20,
                "w_security_penalty": 0.00,
                "w_hybrid_bonus": 0.00,
                "w_confidence_penalty": 0.15,
            },
            "allowed_modes": ["classical", "pqc", "hybrid"],
            "prefer_order": ["classical", "hybrid", "pqc"],
            "allow_classical": True,
            "require_hybrid_or_pqc_if_client_supports": False,
        },
        "balanced": {
            "weights": {
                "w_duration": 0.32,
                "w_bytes": 0.18,
                "w_compute": 0.22,
                "w_security_penalty": 0.90,
                "w_hybrid_bonus": 0.20,
                "w_confidence_penalty": 0.20,
            },
            "allowed_modes": ["classical", "pqc", "hybrid"],
            "prefer_order": ["hybrid", "pqc", "classical"],
            "allow_classical": True,
            "require_hybrid_or_pqc_if_client_supports": False,
        },
        "security": {
            "weights": {
                "w_duration": 0.14,
                "w_bytes": 0.08,
                "w_compute": 0.12,
                "w_security_penalty": 1.80,
                "w_hybrid_bonus": 0.45,
                "w_confidence_penalty": 0.10,
            },
            "allowed_modes": ["pqc", "hybrid"],
            "prefer_order": ["hybrid", "pqc"],
            "allow_classical": False,
            "require_hybrid_or_pqc_if_client_supports": True,
        },
    },
    "scaling": {
        "duration_ms_ref": 25.0,
        "bytes_ref": 12000.0,
        "compute_ref": 1.0,
        "confidence_ref": 0.25,
    },
    "compute": {
        "default_multiplier": 1.0,
        "load_scale": 0.20,
        "load_cap": 8.0,
    },
    "constraints": {
        "default_latency_budget_ms": None,
        "default_bytes_budget": None,
        "strict_budget_enforcement": True,
    },
    "benchmark": {
        "use_latest_rows_as_fallback": True,
        "history_duration_field_candidates": ["median_latency_ms", "avg_latency_ms", "latency_ms", "duration_ms"],
        "history_bytes_field_candidates": ["handshake_bytes", "bytes_total", "total_bytes", "bytes"],
        "history_group_field": "group",
        "history_timestamp_field": "timestamp",
    },
}


@dataclass(frozen=True)
class Signals:
    load1: float
    rtt_ms: float | None
    jitter_ms: float | None
    bytes_budget: float | None
    latency_budget_ms: float | None
    security_mode: str
    policy: str
    net_class: str
    scenario: str
    device_class: str
    client_modes: tuple[str, ...]


@dataclass
class CandidateEstimate:
    candidate_id: str
    mode: str
    group: str
    kem: str
    security_rank: int
    hybrid_rank_bonus: float
    predicted_duration_ms: float
    predicted_bytes: float
    compute_multiplier: float
    confidence_penalty: float
    source_duration: str
    source_bytes: str
    passed_constraints: bool = True
    rejected_reasons: list[str] | None = None

    def __post_init__(self) -> None:
        if self.rejected_reasons is None:
            self.rejected_reasons = []


@dataclass
class SelectionResult:
    chosen_group: str
    chosen_mode: str
    chosen_candidate_id: str
    reason: str
    policy: str
    security_mode: str
    audit: dict[str, Any]


@dataclass
class TLSExecutionResult:
    timestamp: str
    mode: str
    group: str
    trials: int
    latency_mean_ms: float
    latency_p50_ms: float
    latency_p95_ms: float
    success_rate: float
    raw_file: str
    summary_file: str


class TLSExecutionEngine:
    """Runs real TLS handshakes through OpenSSL + oqsprovider."""

    def __init__(
        self,
        openssl_bin: str,
        host: str,
        port: int,
        cert_path: Path,
        key_path: Path,
        trials: int,
        timeout_s: float,
    ) -> None:
        self.openssl_bin = openssl_bin
        self.host = host
        self.port = int(port)
        self.cert_path = cert_path.expanduser()
        self.key_path = key_path.expanduser()
        self.trials = int(trials)
        self.timeout_s = float(timeout_s)

    def _providers(self) -> list[str]:
        return ["-provider", "default", "-provider", "oqsprovider"]

    def _server_cmd(self, group: str) -> list[str]:
        return [
            self.openssl_bin,
            "s_server",
            "-cert",
            str(self.cert_path),
            "-key",
            str(self.key_path),
            "-tls1_3",
            "-accept",
            str(self.port),
            *self._providers(),
            "-groups",
            group,
            "-no_ticket",
            "-quiet",
        ]

    def _client_cmd(self, group: str) -> list[str]:
        return [
            self.openssl_bin,
            "s_client",
            "-connect",
            f"{self.host}:{self.port}",
            "-tls1_3",
            *self._providers(),
            "-groups",
            group,
            "-CAfile",
            str(self.cert_path),
            "-no_ticket",
            "-brief",
        ]

    def run(self, group: str, mode: str) -> TLSExecutionResult:
        if not self.cert_path.exists() or not self.key_path.exists():
            raise FileNotFoundError(
                f"Missing cert/key for TLS execution: cert={self.cert_path}, key={self.key_path}"
            )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        raw_dir = HOME / "pqc_bench" / "data" / "raw_latency"
        raw_dir.mkdir(parents=True, exist_ok=True)
        raw_file = raw_dir / f"{mode}_{group}_{ts}.csv"
        summary_file = HOME / "pqc_bench" / "results" / "raw_runs.csv"

        server_log = Path("/tmp") / f"pqc_s_server_{group}_{ts}.log"
        log_handle = server_log.open("w", encoding="utf-8")
        server_proc = subprocess.Popen(
            self._server_cmd(group),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            text=True,
        )

        latencies: list[float] = []
        ok = 0

        try:
            time.sleep(0.4)

            with raw_file.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["trial", "latency_ms", "exit_code"])

                for i in range(1, self.trials + 1):
                    t0 = time.perf_counter_ns()
                    p = subprocess.run(
                        self._client_cmd(group),
                        input="",
                        text=True,
                        capture_output=True,
                        check=False,
                        timeout=self.timeout_s,
                    )
                    t1 = time.perf_counter_ns()
                    dur_ms = (t1 - t0) / 1_000_000.0
                    writer.writerow([i, round(dur_ms, 3), p.returncode])
                    latencies.append(dur_ms)
                    if p.returncode == 0:
                        ok += 1
        finally:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                server_proc.kill()
            log_handle.close()

        if not latencies:
            latencies = [0.0]

        s = sorted(latencies)
        n = len(s)
        p50 = s[min(max(int(math.ceil(0.50 * n)) - 1, 0), n - 1)]
        p95 = s[min(max(int(math.ceil(0.95 * n)) - 1, 0), n - 1)]
        mean = float(sum(s) / n)
        success_rate = float(ok / max(self.trials, 1))

        summary_file.parent.mkdir(parents=True, exist_ok=True)
        write_header = not summary_file.exists()
        with summary_file.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if write_header:
                writer.writerow(
                    [
                        "timestamp",
                        "mode",
                        "group",
                        "trials",
                        "latency_mean_ms",
                        "latency_p50_ms",
                        "latency_p95_ms",
                        "success_rate",
                        "raw_file",
                    ]
                )
            writer.writerow(
                [
                    ts,
                    mode,
                    group,
                    self.trials,
                    round(mean, 3),
                    round(p50, 3),
                    round(p95, 3),
                    round(success_rate, 4),
                    str(raw_file),
                ]
            )

        return TLSExecutionResult(
            timestamp=ts,
            mode=mode,
            group=group,
            trials=self.trials,
            latency_mean_ms=round(mean, 3),
            latency_p50_ms=round(p50, 3),
            latency_p95_ms=round(p95, 3),
            success_rate=round(success_rate, 4),
            raw_file=str(raw_file),
            summary_file=str(summary_file),
        )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def deep_merge_dict(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge_dict(out[k], v)
        else:
            out[k] = v
    return out


@lru_cache(maxsize=4)
def load_policy_config(path_str: str) -> dict:
    cfg = dict(DEFAULT_POLICY_CONFIG)
    path = Path(path_str).expanduser()
    if not path.exists():
        return cfg
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("policy config root must be a JSON object")
        return deep_merge_dict(cfg, raw)
    except Exception as exc:
        print(f"Warning: failed to load policy config {path}: {exc}", file=sys.stderr)
        return cfg


@lru_cache(maxsize=4)
def load_supercop_priors(path_str: str) -> dict:
    path = Path(path_str).expanduser()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception as exc:
        print(f"Warning: failed to load SUPERCOP priors {path}: {exc}", file=sys.stderr)
        return {}


@lru_cache(maxsize=2)
def load_cost_models(path_str: str) -> dict | None:
    path = Path(path_str).expanduser()
    if not path.exists():
        return None
    try:
        bundle = load(path)
        return bundle if isinstance(bundle, dict) else None
    except Exception as exc:
        print(f"Warning: failed to load cost models {path}: {exc}", file=sys.stderr)
        return None


def read_load1() -> float:
    try:
        with open("/proc/loadavg", "r", encoding="utf-8") as f:
            return float(f.read().split()[0])
    except Exception:
        return 0.0


def ping_rtt_jitter(host: str, count: int = 5, timeout_s: int = 2) -> tuple[float | None, float | None]:
    try:
        cmd = ["ping", "-c", str(count), "-W", str(timeout_s), host]
        out = subprocess.run(cmd, capture_output=True, text=True, check=False).stdout
        for line in out.splitlines():
            if "min/avg/max/mdev" in line:
                parts = line.split("=")[1].strip().split("/")
                return float(parts[1]), float(parts[3].split()[0])
    except Exception:
        pass
    return None, None


def classify_network(rtt_ms: float | None, jitter_ms: float | None) -> str:
    if rtt_ms is None and jitter_ms is None:
        return "unknown"
    if jitter_ms is not None and jitter_ms > 50:
        return "high_jitter"
    if rtt_ms is not None and rtt_ms > 150:
        return "high_rtt"
    if rtt_ms is not None and rtt_ms > 70:
        return "moderate_rtt"
    return "normal"


def floor_allows(candidate_floor: str, required_floor: str) -> bool:
    return SECURITY_ORDER[candidate_floor] >= SECURITY_ORDER[required_floor]


def get_policy_block(policy_cfg: dict, policy_name: str) -> dict[str, Any]:
    policies = policy_cfg.get("policies", {}) if isinstance(policy_cfg, dict) else {}
    block = policies.get(policy_name)
    if not isinstance(block, dict):
        raise ValueError(f"Unknown policy: {policy_name}")
    return block


def list_candidates(signals: Signals, policy_cfg: dict) -> list[dict[str, Any]]:
    policy_block = get_policy_block(policy_cfg, signals.policy)
    allowed_modes = set(policy_block.get("allowed_modes", []))
    allow_classical = bool(policy_block.get("allow_classical", True))
    require_hybrid_or_pqc = bool(policy_block.get("require_hybrid_or_pqc_if_client_supports", False))
    client_modes = set(signals.client_modes)

    out: list[dict[str, Any]] = []
    for candidate_id, meta in TLS_CANDIDATES.items():
        if meta["mode"] not in allowed_modes:
            continue
        if meta["mode"] == "classical" and not allow_classical:
            continue
        if not floor_allows(meta["security_floor"], signals.security_mode):
            continue
        if client_modes and meta["mode"] not in client_modes:
            continue
        if require_hybrid_or_pqc and client_modes.intersection({"hybrid", "pqc"}) and meta["mode"] == "classical":
            continue
        out.append({"candidate_id": candidate_id, **meta})
    return out


def parse_number(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (ValueError, TypeError):
        return None


def runtime_group_name(group: str) -> str:
    return GROUP_RUNTIME_ALIASES.get(group, group)


def history_group_keys(group: str) -> list[str]:
    keys = [group]
    runtime = runtime_group_name(group)
    if runtime not in keys:
        keys.append(runtime)
    lg = group.lower()
    if lg not in keys:
        keys.append(lg)
    return keys


def latest_rows_by_group(master_path: Path, cfg: dict) -> dict[str, dict[str, Any]]:
    if not master_path.exists():
        return {}
    bench_cfg = cfg.get("benchmark", {})
    group_field = bench_cfg.get("history_group_field", "group")
    ts_field = bench_cfg.get("history_timestamp_field", "timestamp")
    latest: dict[str, dict[str, Any]] = {}

    with master_path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            group = row.get(group_field)
            if not group:
                continue
            ts = row.get(ts_field, "")
            if group not in latest or ts > latest[group].get(ts_field, ""):
                latest[group] = row
    return latest


def history_value_for_group(
    latest_rows: dict[str, dict[str, Any]],
    groups: Iterable[str],
    field_candidates: Iterable[str],
) -> float | None:
    for g in groups:
        row = latest_rows.get(g)
        if not row:
            continue
        for field in field_candidates:
            if field in row:
                num = parse_number(row[field])
                if num is not None:
                    return num
    return None


def build_runtime_features(signals: Signals, candidate: dict[str, Any]) -> dict[str, float]:
    # Use observable runtime inputs only. Do not feed target-like placeholders such as total bytes.
    rtt = signals.rtt_ms or 40.0
    jitter = signals.jitter_ms or 5.0
    load1 = max(0.0, signals.load1)

    mode_vec = {"mode_classical": 0.0, "mode_pqc": 0.0, "mode_hybrid": 0.0}
    mode_vec[f"mode_{candidate['mode']}"] = 1.0

    kem_rank = float(candidate["security_rank"])
    net_class_map = {
        "unknown": 0.0,
        "normal": 1.0,
        "moderate_rtt": 2.0,
        "high_rtt": 3.0,
        "high_jitter": 4.0,
    }

    return {
        "obs_rtt_ms": rtt,
        "obs_jitter_ms": jitter,
        "obs_load1": load1,
        "obs_security_rank": kem_rank,
        "obs_is_hybrid": 1.0 if candidate["mode"] == "hybrid" else 0.0,
        "obs_is_pqc": 1.0 if candidate["mode"] == "pqc" else 0.0,
        "obs_is_classical": 1.0 if candidate["mode"] == "classical" else 0.0,
        "obs_network_class": net_class_map.get(signals.net_class, 0.0),
        "obs_device_mobile": 1.0 if signals.device_class == "mobile" else 0.0,
        "obs_device_edge": 1.0 if signals.device_class == "edge" else 0.0,
        "obs_device_server": 1.0 if signals.device_class == "server" else 0.0,
        "obs_scenario_latency": 1.0 if signals.scenario == "latency_sensitive" else 0.0,
        "obs_scenario_balanced": 1.0 if signals.scenario == "balanced_default" else 0.0,
        "obs_scenario_archive": 1.0 if signals.scenario == "long_term_confidentiality" else 0.0,
        **mode_vec,
    }


def safe_predict(model: Any, feature_names: list[str], feature_map: dict[str, float]) -> tuple[float | None, float]:
    """
    Returns (prediction, confidence_penalty).
    Confidence penalty is 0 when feature coverage is perfect and increases when
    runtime feature coverage is poor.
    """
    if model is None:
        return None, 1.0
    if not feature_names:
        return None, 1.0

    supplied = 0
    values: list[float] = []
    for name in feature_names:
        if name in feature_map:
            supplied += 1
            values.append(float(feature_map[name]))
        else:
            values.append(0.0)

    coverage = supplied / max(1, len(feature_names))
    confidence_penalty = max(0.0, 1.0 - coverage)
    try:
        X = np.array([values], dtype=float)
        pred = float(model.predict(X)[0])
        return pred, confidence_penalty
    except Exception:
        return None, 1.0


def estimate_candidate_costs(
    candidates: list[dict[str, Any]],
    signals: Signals,
    latest_rows: dict[str, dict[str, Any]],
    model_bundle: dict | None,
    policy_cfg: dict,
    supercop_priors: dict,
) -> list[CandidateEstimate]:
    bench_cfg = policy_cfg.get("benchmark", {})
    duration_fields = bench_cfg.get("history_duration_field_candidates", [])
    bytes_fields = bench_cfg.get("history_bytes_field_candidates", [])

    models = model_bundle.get("models", {}) if isinstance(model_bundle, dict) else {}
    global_features = model_bundle.get("feature_columns", []) if isinstance(model_bundle, dict) else []
    priors = supercop_priors.get("kems", {}) if isinstance(supercop_priors, dict) else {}
    compute_cfg = policy_cfg.get("compute", {})
    default_multiplier = float(compute_cfg.get("default_multiplier", 1.0))

    estimates: list[CandidateEstimate] = []
    for cand in candidates:
        feature_map = build_runtime_features(signals, cand)
        group = cand["group"]
        kem = cand["kem"]
        group_keys = history_group_keys(group)

        history_duration = history_value_for_group(latest_rows, group_keys, duration_fields)
        history_bytes = history_value_for_group(latest_rows, group_keys, bytes_fields)

        pred_duration = None
        pred_bytes = None
        conf_penalty = 1.0
        source_duration = "history"
        source_bytes = "history"

        kem_models = models.get(kem, {}) if isinstance(models, dict) else {}
        duration_model = kem_models.get("duration")
        bytes_model = kem_models.get("bytes")
        duration_features = kem_models.get("duration_features") or global_features
        bytes_features = kem_models.get("bytes_features") or global_features

        if duration_model is not None:
            pred_duration, conf_d = safe_predict(duration_model, duration_features, feature_map)
            if pred_duration is not None:
                source_duration = "ml"
                conf_penalty = min(conf_penalty, conf_d)

        if bytes_model is not None:
            pred_bytes, conf_b = safe_predict(bytes_model, bytes_features, feature_map)
            if pred_bytes is not None:
                source_bytes = "ml"
                conf_penalty = min(conf_penalty, conf_b)

        # Blend with historical priors when available.
        if history_duration is not None and pred_duration is not None:
            pred_duration = 0.7 * pred_duration + 0.3 * history_duration
            source_duration = "ml+history"
        elif pred_duration is None and history_duration is not None:
            pred_duration = history_duration
            source_duration = "history"
        elif pred_duration is None:
            pred_duration = (signals.rtt_ms or 20.0) * (2.8 if cand["mode"] == "hybrid" else 2.2)
            source_duration = "heuristic"

        if history_bytes is not None and pred_bytes is not None:
            pred_bytes = 0.7 * pred_bytes + 0.3 * history_bytes
            source_bytes = "ml+history"
        elif pred_bytes is None and history_bytes is not None:
            pred_bytes = history_bytes
            source_bytes = "history"
        elif pred_bytes is None:
            default_bytes = {
                "classical": 4200.0,
                "pqc": 11500.0,
                "hybrid": 13800.0,
            }
            pred_bytes = default_bytes[cand["mode"]]
            source_bytes = "heuristic"

        pred_duration = max(0.1, float(pred_duration))
        pred_bytes = max(100.0, float(pred_bytes))

        prior = priors.get(kem, {}) if isinstance(priors, dict) else {}
        compute_multiplier = float(prior.get("cycles_multiplier_q50", default_multiplier))
        if cand["mode"] == "hybrid":
            compute_multiplier *= 1.10

        estimates.append(
            CandidateEstimate(
                candidate_id=cand["candidate_id"],
                mode=cand["mode"],
                group=group,
                kem=kem,
                security_rank=int(cand["security_rank"]),
                hybrid_rank_bonus=float(cand.get("hybrid_rank_bonus", 0.0)),
                predicted_duration_ms=pred_duration,
                predicted_bytes=pred_bytes,
                compute_multiplier=compute_multiplier,
                confidence_penalty=conf_penalty,
                source_duration=source_duration,
                source_bytes=source_bytes,
            )
        )
    return estimates


def enforce_constraints(estimates: list[CandidateEstimate], signals: Signals) -> None:
    for est in estimates:
        if signals.latency_budget_ms is not None and est.predicted_duration_ms > signals.latency_budget_ms:
            est.passed_constraints = False
            est.rejected_reasons.append(
                f"predicted_duration_ms {est.predicted_duration_ms:.2f} exceeds budget {signals.latency_budget_ms:.2f}"
            )
        if signals.bytes_budget is not None and est.predicted_bytes > signals.bytes_budget:
            est.passed_constraints = False
            est.rejected_reasons.append(
                f"predicted_bytes {est.predicted_bytes:.0f} exceeds budget {signals.bytes_budget:.0f}"
            )


def candidate_security_penalty(security_rank: int, policy: str, hybrid_bonus: float) -> float:
    target = {"latency": 1, "balanced": 3, "security": 4}[policy]
    raw = max(0.0, float(target - security_rank))
    return max(0.0, raw - hybrid_bonus)


def score_estimates(estimates: list[CandidateEstimate], signals: Signals, policy_cfg: dict) -> dict[str, dict[str, Any]]:
    policy_block = get_policy_block(policy_cfg, signals.policy)
    weights = policy_block.get("weights", {})
    scaling = policy_cfg.get("scaling", {})
    compute_cfg = policy_cfg.get("compute", {})

    duration_ref = float(scaling.get("duration_ms_ref", 25.0))
    bytes_ref = float(scaling.get("bytes_ref", 12000.0))
    compute_ref = float(scaling.get("compute_ref", 1.0))
    conf_ref = float(scaling.get("confidence_ref", 0.25))

    load_scale = float(compute_cfg.get("load_scale", 0.20))
    load_cap = float(compute_cfg.get("load_cap", 8.0))
    load_factor = 1.0 + load_scale * min(max(signals.load1, 0.0), load_cap)

    scored: dict[str, dict[str, Any]] = {}
    for est in estimates:
        duration_cost = est.predicted_duration_ms / duration_ref
        bytes_cost = est.predicted_bytes / bytes_ref
        compute_cost = (est.compute_multiplier / compute_ref) * load_factor
        security_penalty = candidate_security_penalty(est.security_rank, signals.policy, est.hybrid_rank_bonus)
        confidence_penalty = est.confidence_penalty / max(conf_ref, 1e-6)

        total = (
            float(weights.get("w_duration", 0.0)) * duration_cost
            + float(weights.get("w_bytes", 0.0)) * bytes_cost
            + float(weights.get("w_compute", 0.0)) * compute_cost
            + float(weights.get("w_security_penalty", 0.0)) * security_penalty
            + float(weights.get("w_confidence_penalty", 0.0)) * confidence_penalty
            - float(weights.get("w_hybrid_bonus", 0.0)) * est.hybrid_rank_bonus
        )

        scored[est.candidate_id] = {
            "total_score": round(total, 6),
            "passed_constraints": est.passed_constraints,
            "rejected_reasons": list(est.rejected_reasons),
            "candidate": asdict(est),
            "components": {
                "duration_cost": round(duration_cost, 6),
                "bytes_cost": round(bytes_cost, 6),
                "compute_cost": round(compute_cost, 6),
                "security_penalty": round(security_penalty, 6),
                "confidence_penalty": round(confidence_penalty, 6),
                "load_factor": round(load_factor, 6),
            },
            "weights": weights,
        }
    return scored


def rank_candidates(scored: dict[str, dict[str, Any]], policy_cfg: dict, policy_name: str) -> list[dict[str, Any]]:
    policy_block = get_policy_block(policy_cfg, policy_name)
    prefer_order = policy_block.get("prefer_order", [])
    prefer_rank = {mode: idx for idx, mode in enumerate(prefer_order)}

    items = []
    for cid, record in scored.items():
        mode = record["candidate"]["mode"]
        items.append(
            {
                "candidate_id": cid,
                **record,
                "_prefer_rank": prefer_rank.get(mode, 999),
            }
        )

    items.sort(
        key=lambda x: (
            not x["passed_constraints"],
            x["total_score"],
            x["_prefer_rank"],
            -x["candidate"]["security_rank"],
            x["candidate"]["predicted_duration_ms"],
            x["candidate"]["predicted_bytes"],
        )
    )
    return items


def select_candidate(
    signals: Signals,
    latest_rows: dict[str, dict[str, Any]],
    model_bundle: dict | None,
    policy_cfg: dict,
    supercop_priors: dict,
) -> SelectionResult:
    candidates = list_candidates(signals, policy_cfg)
    if not candidates:
        raise RuntimeError("No TLS candidates available after policy/client/security filtering")

    estimates = estimate_candidate_costs(
        candidates=candidates,
        signals=signals,
        latest_rows=latest_rows,
        model_bundle=model_bundle,
        policy_cfg=policy_cfg,
        supercop_priors=supercop_priors,
    )
    enforce_constraints(estimates, signals)
    scored = score_estimates(estimates, signals, policy_cfg)
    ranked = rank_candidates(scored, policy_cfg, signals.policy)

    strict = bool(policy_cfg.get("constraints", {}).get("strict_budget_enforcement", True))
    has_runtime_budgets = signals.latency_budget_ms is not None or signals.bytes_budget is not None
    passed = [r for r in ranked if r["passed_constraints"]]

    if strict and has_runtime_budgets and not passed:
        top_rejects: list[str] = []
        for r in ranked[:3]:
            cand = r["candidate"]
            top_rejects.append(
                f"{cand['candidate_id']}(dur={cand['predicted_duration_ms']:.2f}ms, bytes={cand['predicted_bytes']:.0f})"
            )
        raise RuntimeError(
            "Hard runtime constraints violated: no candidate satisfies configured budgets. "
            f"latency_budget_ms={signals.latency_budget_ms}, bytes_budget={signals.bytes_budget}. "
            f"Top rejected candidates: {', '.join(top_rejects)}"
        )

    chosen_record = passed[0] if passed else ranked[0]

    chosen = chosen_record["candidate"]
    if passed:
        reason = (
            f"Selected {chosen['candidate_id']} as the lowest scored candidate that satisfied all hard constraints "
            f"under policy={signals.policy} and security_floor={signals.security_mode}."
        )
    else:
        reason = (
            f"No candidate satisfied all hard constraints; selected {chosen['candidate_id']} by global ranking fallback."
        )

    audit = {
        "timestamp_utc": utc_now_iso(),
        "signals": asdict(signals),
        "ranked_candidates": ranked,
        "passed_candidates": [r["candidate_id"] for r in passed],
        "strict_budget_enforcement": strict,
        "model_loaded": model_bundle is not None,
    }
    return SelectionResult(
        chosen_group=chosen["group"],
        chosen_mode=chosen["mode"],
        chosen_candidate_id=chosen["candidate_id"],
        reason=reason,
        policy=signals.policy,
        security_mode=signals.security_mode,
        audit=audit,
    )


def append_audit_log(path: Path, result: SelectionResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "chosen_group": result.chosen_group,
                    "chosen_mode": result.chosen_mode,
                    "chosen_candidate_id": result.chosen_candidate_id,
                    "reason": result.reason,
                    "policy": result.policy,
                    "security_mode": result.security_mode,
                    "audit": result.audit,
                },
                default=str,
            )
            + "\n"
        )


def run_handshake(
    chosen_group: str,
    mode: str,
    port: int,
    do_capture: bool,
    execution_engine: str,
    openssl_bin: str,
    host: str,
    cert_path: Path,
    key_path: Path,
    trials: int,
    timeout_s: float,
) -> int:
    runtime_group = runtime_group_name(chosen_group)

    if execution_engine == "native":
        try:
            cert_use = cert_path.expanduser()
            key_use = key_path.expanduser()
            repo_cert = HOME / "pqc_bench" / "server.crt"
            repo_key = HOME / "pqc_bench" / "server.key"
            if not cert_use.exists() and repo_cert.exists():
                cert_use = repo_cert
            if not key_use.exists() and repo_key.exists():
                key_use = repo_key

            engine = TLSExecutionEngine(
                openssl_bin=openssl_bin,
                host=host,
                port=port,
                cert_path=cert_use,
                key_path=key_use,
                trials=trials,
                timeout_s=timeout_s,
            )
            result = engine.run(runtime_group, mode)
            print("TLS execution finished (native OpenSSL engine):")
            print(json.dumps(asdict(result), indent=2))
            return 0
        except Exception as exc:
            print(f"Native TLS execution failed: {exc}", file=sys.stderr)
            return 2

    scripts_dir = HOME / "pqc_bench" / "scripts"
    script = "capture_pcap_wrap.sh" if do_capture else "measure_latency_100.sh"
    cmd = ["bash", str(scripts_dir / script), runtime_group, mode]
    env = os.environ.copy()
    env["PORT"] = str(port)
    proc = subprocess.run(cmd, env=env)
    return int(proc.returncode)


def summarize_ranked_candidates(ranked: list[dict[str, Any]]) -> str:
    lines = []
    for item in ranked:
        cand = item["candidate"]
        prefix = "PASS" if item["passed_constraints"] else "FAIL"
        reject = f" reasons={cand['rejected_reasons']}" if cand["rejected_reasons"] else ""
        lines.append(
            f"[{prefix}] {item['candidate_id']}: score={item['total_score']:.4f}, mode={cand['mode']}, "
            f"group={cand['group']}, dur={cand['predicted_duration_ms']:.2f}ms, bytes={cand['predicted_bytes']:.0f}{reject}"
        )
    return "\n".join(lines)


def run_self_test() -> int:
    cfg = DEFAULT_POLICY_CONFIG
    latest_rows = {
        "x25519": {"group": "x25519", "median_latency_ms": "4.0", "handshake_bytes": "4200", "timestamp": "2026-01-01T00:00:00Z"},
        "X25519MLKEM768": {"group": "X25519MLKEM768", "median_latency_ms": "10.0", "handshake_bytes": "13800", "timestamp": "2026-01-01T00:00:00Z"},
        "mlkem768": {"group": "mlkem768", "median_latency_ms": "8.0", "handshake_bytes": "11500", "timestamp": "2026-01-01T00:00:00Z"},
        "mlkem1024": {"group": "mlkem1024", "median_latency_ms": "12.0", "handshake_bytes": "15500", "timestamp": "2026-01-01T00:00:00Z"},
        "p521_mlkem1024": {"group": "p521_mlkem1024", "median_latency_ms": "14.0", "handshake_bytes": "17200", "timestamp": "2026-01-01T00:00:00Z"},
    }
    priors = {"kems": {"mlkem768": {"cycles_multiplier_q50": 1.0}, "mlkem1024": {"cycles_multiplier_q50": 1.5}, "x25519": {"cycles_multiplier_q50": 0.4}}}

    # Balanced should often favor hybrid/pqc over classical when l3 floor is required.
    s1 = Signals(
        load1=1.0,
        rtt_ms=25.0,
        jitter_ms=3.0,
        bytes_budget=16000.0,
        latency_budget_ms=12.0,
        security_mode="l3",
        policy="balanced",
        net_class="normal",
        scenario="balanced_default",
        device_class="server",
        client_modes=("classical", "pqc", "hybrid"),
    )
    r1 = select_candidate(s1, latest_rows, None, cfg, priors)
    assert r1.chosen_mode in {"pqc", "hybrid"}
    assert r1.chosen_group in {"X25519MLKEM768", "MLKEM768", "mlkem768"}

    # Security policy should never choose classical if client supports pq/hybrid.
    s2 = Signals(
        load1=0.2,
        rtt_ms=15.0,
        jitter_ms=1.0,
        bytes_budget=None,
        latency_budget_ms=None,
        security_mode="l1",
        policy="security",
        net_class="normal",
        scenario="long_term_confidentiality",
        device_class="server",
        client_modes=("classical", "pqc", "hybrid"),
    )
    r2 = select_candidate(s2, latest_rows, None, cfg, priors)
    assert r2.chosen_mode in {"pqc", "hybrid"}

    # Latency policy with tight budget should reject heavy options.
    s3 = Signals(
        load1=0.3,
        rtt_ms=10.0,
        jitter_ms=1.0,
        bytes_budget=5000.0,
        latency_budget_ms=5.5,
        security_mode="l1",
        policy="latency",
        net_class="normal",
        scenario="latency_sensitive",
        device_class="mobile",
        client_modes=("classical", "pqc", "hybrid"),
    )
    r3 = select_candidate(s3, latest_rows, None, cfg, priors)
    assert r3.chosen_group == "x25519"

    print("Self-test OK")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Adaptive TLS final-mode selector with policy-aware constraints")
    ap.add_argument("--force-candidate-id", choices=list(TLS_CANDIDATES.keys()), default=None)
    ap.add_argument("--policy", choices=POLICY_ORDER, default="balanced")
    ap.add_argument("--security-mode", choices=["l1", "l3", "l5"], default="l3")
    ap.add_argument("--scenario", choices=["latency_sensitive", "balanced_default", "long_term_confidentiality"], default="balanced_default")
    ap.add_argument("--device-class", choices=["mobile", "edge", "server"], default="server")
    ap.add_argument("--client-modes", default="classical,pqc,hybrid", help="Comma-separated supported client modes")
    ap.add_argument("--ping-host", default="1.1.1.1")
    ap.add_argument("--latency-budget-ms", type=float, default=None)
    ap.add_argument("--bytes-budget", type=float, default=None)
    ap.add_argument("--port", type=int, default=4433)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--capture", action="store_true")
    ap.add_argument("--execution-engine", choices=["native", "script"], default="native")
    ap.add_argument("--openssl-bin", default="openssl")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--server-cert", default=str((HOME / "pqc_tls_demo" / "server.crt")))
    ap.add_argument("--server-key", default=str((HOME / "pqc_tls_demo" / "server.key")))
    ap.add_argument("--trials", type=int, default=100)
    ap.add_argument("--client-timeout-s", type=float, default=10.0)
    ap.add_argument("--no-ml", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--audit-log", default=str(DEFAULT_AUDIT_LOG))
    ap.add_argument("--policy-config", default=str(DEFAULT_POLICY_CONFIG_PATH))
    ap.add_argument("--supercop-priors-path", default=str(DEFAULT_SUPERCOP_PRIORS_PATH))
    ap.add_argument("--cost-models-path", default=str(COST_MODELS_PATH))
    ap.add_argument("--self-test", action="store_true")
    return ap


def main() -> int:
    args = build_arg_parser().parse_args()
    if args.self_test:
        return run_self_test()

    policy_cfg = load_policy_config(args.policy_config)
    supercop_priors = load_supercop_priors(args.supercop_priors_path)
    model_bundle = None if args.no_ml else load_cost_models(args.cost_models_path)

    load1 = read_load1()
    rtt, jitter = ping_rtt_jitter(args.ping_host, count=5)
    net_class = classify_network(rtt, jitter)

    default_constraints = policy_cfg.get("constraints", {})
    latency_budget_ms = args.latency_budget_ms
    bytes_budget = args.bytes_budget
    if latency_budget_ms is None:
        latency_budget_ms = default_constraints.get("default_latency_budget_ms")
    if bytes_budget is None:
        bytes_budget = default_constraints.get("default_bytes_budget")

    signals = Signals(
        load1=load1,
        rtt_ms=rtt,
        jitter_ms=jitter,
        bytes_budget=bytes_budget,
        latency_budget_ms=latency_budget_ms,
        security_mode=args.security_mode,
        policy=args.policy,
        net_class=net_class,
        scenario=args.scenario,
        device_class=args.device_class,
        client_modes=tuple(m.strip() for m in args.client_modes.split(",") if m.strip()),
    )

    if args.force_candidate_id:
        forced = TLS_CANDIDATES[args.force_candidate_id]
        result = SelectionResult(
            chosen_group=forced["group"],
            chosen_mode=forced["mode"],
            chosen_candidate_id=args.force_candidate_id,
            reason=f"Forced candidate for fixed-baseline benchmarking: {args.force_candidate_id}",
            policy=args.policy,
            security_mode=args.security_mode,
            audit={
                "timestamp_utc": utc_now_iso(),
                "signals": asdict(signals),
                "forced": True,
                "forced_candidate_id": args.force_candidate_id,
                "forced_candidate": forced,
            },
        )
    else:
        latest_rows = latest_rows_by_group(MASTER, policy_cfg)
        try:
            result = select_candidate(signals, latest_rows, model_bundle, policy_cfg, supercop_priors)
        except RuntimeError as exc:
            if args.json:
                print(
                    json.dumps(
                        {
                            "error": "constraint_violation",
                            "message": str(exc),
                            "policy": signals.policy,
                            "security_mode": signals.security_mode,
                            "latency_budget_ms": signals.latency_budget_ms,
                            "bytes_budget": signals.bytes_budget,
                        },
                        indent=2,
                        default=str,
                    )
                )
            else:
                print("HARD RUNTIME CONSTRAINT ENFORCEMENT: no valid candidate")
                print(str(exc))
            return 3

    append_audit_log(Path(args.audit_log).expanduser(), result)

    if args.json:
        print(
            json.dumps(
                {
                    "chosen_group": result.chosen_group,
                    "chosen_mode": result.chosen_mode,
                    "chosen_candidate_id": result.chosen_candidate_id,
                    "reason": result.reason,
                    "policy": result.policy,
                    "security_mode": result.security_mode,
                    "audit": result.audit,
                },
                indent=2,
                default=str,
            )
        )
    else:
        print("=" * 70)
        print("ADAPTIVE TLS FINAL-MODE SELECTION")
        print("=" * 70)
        print(f"Policy           : {result.policy}")
        print(f"Security floor   : {result.security_mode}")
        print(f"Scenario         : {signals.scenario}")
        print(f"Device class     : {signals.device_class}")
        print(f"Client modes     : {', '.join(signals.client_modes)}")
        print(f"Load1            : {signals.load1:.2f}")
        print(f"RTT/Jitter       : {signals.rtt_ms} / {signals.jitter_ms}")
        print(f"Network class    : {signals.net_class}")
        print(f"Latency budget   : {signals.latency_budget_ms}")
        print(f"Bytes budget     : {signals.bytes_budget}")
        print("-" * 70)
        print(f"Chosen candidate : {result.chosen_candidate_id}")
        print(f"Chosen mode      : {result.chosen_mode}")
        print(f"Chosen group     : {result.chosen_group}")
        print(f"Reason           : {result.reason}")
        print("-" * 70)
        print("Ranked candidates")
        print(summarize_ranked_candidates(result.audit["ranked_candidates"]))
        print("=" * 70)

    if args.run:
        return run_handshake(
            chosen_group=result.chosen_group,
            mode=result.chosen_mode,
            port=args.port,
            do_capture=args.capture,
            execution_engine=args.execution_engine,
            openssl_bin=args.openssl_bin,
            host=args.host,
            cert_path=Path(args.server_cert),
            key_path=Path(args.server_key),
            trials=args.trials,
            timeout_s=args.client_timeout_s,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
