# SUPERCOP-tuned selector (compute prior)

This repo now supports a lightweight SUPERCOP-based compute prior in the adaptive selector.

## What changed

- `scripts/adaptive_select.py`
  - keeps security floor (`l1/l3/l5`) as a **hard filter** before ranking.
  - adds a compute-cost score term from SUPERCOP priors (`cycles_multiplier_q50`).
  - scales compute weight with CPU load (`load1`) so compute matters more under high load.
  - reads y weights from `config/selector_y.json`.
  - supports CLI toggles:
    - `--use-supercop-priors` / `--no-supercop-priors`
    - optional weight overrides: `--w-duration`, `--w-bytes`, `--w-compute`, `--w-security`
  - includes `--self-test` sanity checks.

- `scripts/build_supercop_priors.py`
  - builds `data/supercop_priors.json` from SUPERCOP merged CSV.
  - computes, per KEM, median across devices of:
    - `encaps_q50 + decaps_q50`
  - normalizes to `mlkem768 = 1.0`.

- `scripts/run_eval.py`
  - added `--use-supercop-priors` toggle for adaptive ML runs.
  - logs strategy in output CSV (`selector_strategy` = `ml_only` or `ml_plus_supercop`).

## 1) Build priors

Use auto-discovery of merged SUPERCOP CSV:

```bash
python scripts/build_supercop_priors.py
```

Or specify input explicitly:

```bash
python scripts/build_supercop_priors.py \
  --in ~/pqc_bench/results/supercop_kem_cycles_wide_with_sizes.csv \
  --out ~/pqc_bench/data/supercop_priors.json
```

## 2) Run selector (before/after)

ML-only baseline:

```bash
python scripts/adaptive_select.py --y balanced --security-mode l3 --no-supercop-priors --json
```

ML + SUPERCOP compute prior:

```bash
python scripts/adaptive_select.py --y balanced --security-mode l3 --use-supercop-priors --json
```

Human-readable breakdown includes:
- duration cost
- bytes cost
- compute cost (multiplier + effective weight + load factor)
- security penalty
- total score

## 3) Compare in evaluation

### A) ML-only

```bash
python scripts/run_eval.py --methods M5_adaptive_ml --dry-run
```

### B) ML + SUPERCOP

```bash
python scripts/run_eval.py --methods M5_adaptive_ml --use-supercop-priors --dry-run
```

Compare output CSVs using:
- `selector_strategy`
- selection distribution (`chosen_group`)
- latency and bytes columns (`latency_p95_ms`, `bytes_estimate`)

## 4) Sanity check

```bash
python scripts/adaptive_select.py --self-test
```

Checks:
- floor=`l3`, high load, balanced y tends to prefer `mlkem768` over higher-compute `mlkem1024`.
- security y still prefers stronger security (`mlkem1024`) while respecting floor.
