# FedCueGuard — Pre-Registered Confirmation Protocol (Phase 6)

**Status:** Frozen prior to any inspection or execution on `data/raw/cic_ynu_iotmal_2026/sealed_per_binary.npz` and `sealed_windows16.npz` (`cdef` holdout).
**Date:** 17 December 2026

This document locks every scientific choice, model specification, baseline, and endpoint before executing the single confirmatory evaluation on the sealed `cdef` split of CIC-YNU-IoTMal 2026. No hyperparameters, smoothing values, cycle counts, feature definitions, or operating policies may be modified after opening the sealed tables.

---

## 1. Frozen Model Specifications

| Role | Specification |
|---|---|
| **Reference compact detector** | `cycles: 3`, `cell_bits: 6`, `smoothing: 0.001`, `level_bits: 8`, `upload_precision: float32`, `rule: donor`, `accounting: exposure`, `donors: 1`, `layouts: 5` (`first_layout: 5`) |
| **Unified low-bandwidth candidate** | `cycles: 2`, `smoothing: 0.001`, `upload_precision: uint8` (plus `3c + uint16` and `3c + uint8` ablations), wired with progressive 24-bit donor exchange |
| **Unsupervised regime-adaptive rule** | `GroupRule.ADAPTIVE_DONOR` (`ext_high_share > 0.50`, `donors: 1`; zero training labels) |
| **Locked comparators** | `local_host_exposure_0`, `two_means_exposure_0`, `donor_window_1`, direct 39-bit pattern lookup (`lookup_39bit`), equal-size 10-leaf shared forest (`pair_10`), 17-leaf shared forest (`pair_17`), unrestricted 16-tree shared forest (`donor_None`) |

---

## 2. Two Confirmatory Evaluation Arms on Sealed `cdef`

1. **Arm A — Prospective Dev → Sealed Generalization:**
   - Freeze the detectors trained strictly on the development corpus (`dev_per_binary.npz` / `dev_windows16.npz`, 15 supported rotations × 5 layouts).
   - Score the sealed `cdef` runs per recipient architecture (MIPS, MIPSel, x86; plus ARM reported descriptively).
   - Report both: (i) zero-recalibration transfer using the frozen development threshold, and (ii) local benign recalibration using held-out sealed benign calibration runs (splitting sealed benign runs 50/50 chronologically/by hash into calibration vs. test; zero attack labels).
2. **Arm B — Independent Sealed-Only Multi-Site Protocol:**
   - Apply the exact §2.1–2.2 preparation, connected-component grouping, and 20-rotation leave-one-architecture-out split strictly within `cdef` (component-disjoint from dev).
   - Enforce `support_minimum = 20` per class/calibration partition; report exact support counts and abstentions without altering the cutoff.

---

## 3. Pre-Declared Endpoints & Hypotheses

- **Co-Primary Endpoint 1 (Operational Strict-Tail Coverage):** Mean positive-run window coverage $C(\tau_{\text{tail}})$ under the Neyman–Pearson order-statistic rule ($\Pr\{\operatorname{Binomial}(n_0, 0.95) \ge k\} \le 0.05$), alongside realized benign-run false-alert rate $F(\tau_{\text{tail}})$ and fraction of fits exceeding $5\%$.
- **Co-Primary Endpoint 2 (Matched Ranking Coverage):** Mean positive-run window coverage $C(\tau_{0.05})$ at interpolated $5\%$ benign-run alert rate $F = 0.05$.
- **Secondary Endpoints:** Any-hit recall ($A$), marginal coverage & FPR, ROC-AUC, total training wire bytes (progressive donor + quantized histogram upload + 45 B active masks), delivered detector bytes, and progressive certificate exactness (`%`).

### Pre-Registered Hypotheses (Reported Unconditionally)
1. **H1 (Tail Supremacy at Tiny Footprint):** Compact Exposure (`3c` and `2c`) equals or exceeds the 104 KB unrestricted 16-tree forest and outperforms the equal-size 10-leaf forest on Co-Primary 1 (`strict_tail_cov`) while keeping realized benign alerts $\le 5\%$.
2. **H2 (Exposure vs. Window Objective):** Exposure accounting (`donor_exposure_1`) outperforms window accounting (`donor_window_1`) on both Co-Primary 1 and Co-Primary 2.
3. **H3 (Quantized Upload Fidelity):** `upload_precision: uint8` reduces histogram upload traffic by $\ge 60\%$ while remaining within $0.25$ percentage points of `float32` on Co-Primary 1 and Co-Primary 2.
4. **H4 (Certificate Exactness):** Progressive 24-bit donor exchange reproduces $100\%$ of exact fixed-point groupings across all supported donor links.
5. **H5 (Fault & Byzantine Protection):** Under 100% host-linkage shuffle and Byzantine sign-flip (`-moment`) attacks, the two-layer guard recovers toward the local traffic fallback while unguarded transfer collapses.

---

## 4. Execution & Stratification Addendum (Frozen Prior to Sealed Access)

The following execution details are locked prior to opening `sealed_per_binary.npz` or `sealed_windows16.npz`:

- **Arm A benign calibration/test split:** Sort sealed benign program hashes deterministically by `sha256(f"sealed_cal:{name}")` (UTF-8), assign the first `len // 2` per recipient architecture as benign calibration runs, and evaluate on the remaining sealed benign runs plus all sealed positive runs in that architecture.
- **Arm A near-duplicate stratification:** Evaluate every frozen development detector on both (a) `all_sealed` (all qualifying sealed runs in the recipient architecture) and (b) `dev_disjoint_sealed` (sealed programs whose §2.2 damped unit profile has maximum cosine similarity `< 0.99` to all development programs).
- **Arm B rotation & inference grids:** Execute `build_components` and 20-rotation `split_programs` over `seeds = 41..45` × recipients `{arm, mips, mipsel, x86}` (exact `configs/study.yaml` grid) strictly within the sealed corpus, enforcing `support_minimum = 20` per partition with zero changes to the cutoff. Compute 400 exponential component-weight bootstrap draws (`seed = 9317`, matching `exp_2b_strict_tail_bootstrap.py`). Evaluate H5 over `stream = 661`, `repetitions = 3` for 1-site and 2-site 100% host-linkage shuffle and 1-site and 2-site Byzantine sign-flip (`-moment`) under both unguarded transfer and the two-layer guard (matching `exp_3b_realistic_faults.py`).
- **One-shot rule:** `outputs/strengthen/exp_6_sealed_confirmation.py` is written and syntax-checked (`py_compile`) before reading `sealed_*`, and executed once with zero post-hoc tuning.
