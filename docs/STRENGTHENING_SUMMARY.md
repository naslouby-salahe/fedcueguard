# FedCueGuard — Research Strengthening Summary (Phases 1–6)

This document consolidates the verified engineering improvements, development experiments, external multi-dataset validations, and pre-registered sealed `cdef` confirmation conducted on FedCueGuard while leaving all original baseline artifacts in `results/` invariant.

---

## 1. Implementation Hardening & Promoted Capabilities

| Deliverable | Change | Verification |
|---|---|---|
| **Protocol schema guard** (`src/fedcueguard/protocol/detector.py`) | Enforced column index upper bound (`< len(network_columns)`) in `_layout()` so forged/malformed detector payloads cannot reference non-existent schema columns. | Regression test in `tests/protocol/test_detector.py` |
| **Explicit release binding** (`src/fedcueguard/protocol/release.py`) | Introduced explicit `ReleaseContext` construction in `_context(manifest)` and passed it directly into `_binding()`. | `tests/protocol/test_release.py` |
| **Timing attribution** (`docs/DEVELOPMENT_AUDIT.md`) | Disambiguated the 3-way batch inference timing split (`1.68 µs` pre-optimization 3-cycle -> `~0.45–0.47 µs` post-vectorization 3-cycle -> `~0.30 µs` post-vectorization 2-cycle). | Reconciled against `results/profile_comparisons.csv` |
| **Quantized histogram uploads** (`UploadPrecision`) | Added `UploadPrecision` (`float32`, `uint16`, `uint8`) in `src/fedcueguard/types.py`, `config.py`, and `protocol/detector.py`, preserving `upload_precision: float32` as the default in `configs/study.yaml`. | TDD tests in `tests/protocol/test_detector.py`; **670 passing** |
| **Unsupervised regime-adaptive rule** (`GroupRule.ADAPTIVE_DONOR`) | Promoted `GroupRule.ADAPTIVE_DONOR` in `types.py`, `protocol/donor.py`, and `experiment/compact.py` (`ext_high_share > 0.50` selects donor vs. guarded local host partition using zero training labels). | TDD test in `tests/protocol/test_donor.py`; `make check` green |

All baseline production artifacts (`results/rotation_metrics.csv`, `variant_means.csv`, `contrasts.csv`, `uncertainty_intervals.csv`, `costs.csv`) remain unchanged (`git diff --stat results/` empty).

---

## 2. Development Evidence Summary (`outputs/strengthen/`)

| Study | Key Verified Findings | Script & Output |
|---|---|---|
| **2A: Unified Low-Bandwidth Protocol** | **45/45 (100%)** exact progressive-certificate agreement (`312.6 B`, `2.91` rounds). Quantized uploads (`float32` -> `uint16` -> `uint8`): for **3-cycle**, upload `26,470 -> 15,270 -> 8,815 B` (`26,828 -> 15,628 -> 9,172 B` total train), matched `90.31% -> 90.31% -> 90.29%`, strict-tail `86.44% -> 86.44% -> 86.40%`, detector `2,267 -> 2,267 -> 2,019 B`; for **2-cycle**, upload `17,775 -> 10,244 -> 5,900 B` (`6,257.5 B` total train at `uint8`), matched `90.26% -> 90.26% -> 90.25%`, strict-tail `86.05% -> 86.05% -> 86.00%`, detector `1,519 -> 1,519 -> 1,368 B`. Zero scarce-negative (`p=45`) collapse. | `exp_2a_unified_upload.py`, `exp_2a_unified_upload.csv` |
| **2B: Strict Population-Tail Bootstrap** | Under 400 exponential component-weight draws (`seed=9317`, `0/75` >5% FPR violations): `compact_3c_exp` (`86.44%`) beats 104 KB `forest_16_donor` (`84.11%`) by **+2.33 pp [+1.45, +3.33]** (`+2.12 pp [+0.79, +3.61]` on `unused`), `forest_17_pair` **+4.97 pp**, `forest_10_pair` **+12.92 pp**, `fedavg_peer` **+3.91 pp**, `ridge_private_peer` **+1.60 pp** (`4/45` FPR violations), `compact_3c_win` **+2.19 pp**, and `compact_3c_local` **+1.62 pp**. `compact_2c_exp` (`86.05%`) beats `forest_16_donor` by **+1.94 pp [+1.05, +2.98]** (`+1.63 pp [+0.35, +3.14]` `unused`). | `exp_2b_strict_tail_bootstrap.py`, `exp_2b_strict_tail_intervals.csv` |
| **2C: Binary-Indicator Quantile Ablation** | Adding quantile thresholds (`pos_q50`, `pos_q50_q75`) lowered cell collision (`98.96% -> 93.88% -> 89.83%`) and improved AUC (`94.97% -> 96.10%`), but reduced matched coverage (`90.31% -> 87.32% -> 85.15%`) and strict-tail coverage (`86.44% -> 82.47% -> 74.58%`) and inflated detector size (`2.27 -> 5.31 -> 7.47 KB`). `x > 0` indicator thresholds are retained. | `exp_2c_quantile_features.py`, `exp_2c_quantile_features.csv` |
| **2D: Unsupervised `ADAPTIVE_DONOR` Rule** | `ext_high_share > 0.50` selects external transfer on **15/15 ARM** fits and **0/30 non-ARM** fits (0 labels), achieving `90.30%` matched / `86.42%` strict-tail on full rotations and Pareto-best performance across all 6 enrichment mixes (`p=5`: `89.03%/88.94%`, `p=25`: `87.91%/89.15%`, `p=45`: `77.15% (+5.69 pp) / 81.58% (+4.41 pp)`). | `exp_2d_unsupervised_trigger.py`, `exp_2d_full_rotations.csv`, `exp_2d_enrichment.csv` |
| **3A: Unseen-Family & Cluster Generalization** | LOFO (Mirai -> DarkNexus + Gafgyt): `compact_3c_exp` `93.58%` matched / `89.26%` tail vs. `lookup_39bit` `91.90% / 82.85%` vs. `forest_10_pair` `89.86% / 83.78%`. 5-fold unseen behavioral cluster holdout (56 slices): `compact_3c_exp` achieves **84.60%** strict-tail vs. **82.21%** (`forest_16_donor`), **77.83%** (`lookup_39bit`), and **73.79%** (`forest_10_pair`). | `exp_3a_unseen_generalization.py`, `exp_3a_unseen_generalization.csv` |
| **3B: Partial Mispairing, Missingness & Byzantine Faults** | Partial mispairing degrades gracefully (`89.87%` at 10%, `89.30%` at 50% 1-site) and recovers at 100% (`59.52% -> 88.54%` 1-site, `25.97% -> 87.44%` 2-site). Missing syscalls up to 60% retain `89.70%` matched coverage. Byzantine `-moment` sign-flip bypasses the unsigned sender screen (`100%` pass) and collapses unguarded training (`52.27%` / `22.25%`), caught by the receiver permutation guard (`88.99%` / `88.07%`). | `exp_3b_realistic_faults.py`, `exp_3b_realistic_faults.csv` |
| **3C: Standalone C99 Edge Benchmark** | Exact floating-point parity (`0.000e+00` max error, `100%` alert agreement) with Python `detector_scores()`. Under `taskset -c 0`: `compact_2c` executes in **94.4–115.0 ns** median (`14.7–15.2 KB` RAM, `1.41–1.55 KB` wire); `compact_3c` in **142.1–160.3 ns** (`22.1–22.8 KB` RAM) vs. `forest_16` (`127.5–147.4 ns`, `217–254 KB` RAM, `90.4–105.8 KB` wire); `gcc -Os` `.text` size = `5,093 B`. | `outputs/strengthen/c_bench/`, `exp_3c_c_edge_bench.csv` |

---

## 3. Independent Multi-Dataset External Validation (`data/shared`)

| Dataset | Design | Key Verified Findings (Honest Reporting) | Script & Output |
|---|---|---|---|
| **5A: TON-IoT Cross-Modal Disjoint Campaigns** | 7,625 60s episodes (2,579 benign, 5,046 attack) pairing 136 host process bits + 35 Zeek network features across 4 family-disjoint sites (`conn_unestablished` cue). | **12/12 (100%)** progressive 24-bit agreement (`174.9 B`, `6.58` rounds). `compact_3c_adaptive` gained **+11.63 pp** over `compact_3c_f32` (`30.18% -> 41.81%` matched; `30.13% -> 41.74%` tail at `0.79%` FPR) vs. `forest_16_donor` (`40.25%` / `40.37%` at `8.04%` FPR). Faults: 2-site shuffle `36.29% -> 46.15%` guarded (100% fallback); 1-site sign-flip `34.98% -> 32.80%` guarded (66.7% fallback). | `exp_5a_ton_iot.py`, `exp_5a_ton_iot.csv`, `exp_5a_ton_iot_faults.csv` |
| **5A-mixed: TON-IoT Chronological Mixed Workload** | 4 chronological time-disjoint sites with `max(conn_unestablished, http_active)` cue across all attack families. | `compact_3c_adaptive` achieved **72.02%** matched / **87.49%** tail (**98.99%** tail any-hit, **94.42%** AUC) vs. `compact_3c_f32` (`61.39% / 76.48%`), `compact_2c_u8` (`61.34% / 76.45%`), `forest_16_donor` (`48.42% / 50.61%`, `66.36%` AUC), and `forest_10_pair` (`47.17% / 51.21%`) — compact ferns outperform tree ensembles by **+23.6 to +36.9 pp** (`~11–13%` tail FPR across all models due to chronological non-stationarity across benign blocks). | `exp_5a_ton_iot_mixed.py`, `exp_5a_ton_iot_mixed.csv` |
| **5B: CIC-IoT-2023 Zero-Shot Transfer** | Exact 39-feature schema match (`study_config().contract.network_columns`). Frozen `cic_ynu_iotmal_2026` detectors calibrated on 500 CIC-IoT-2023 benign runs (`Merged01..10`) and tested on 500 benign + 1,200 attack runs (`Merged11..25`). | Zero-shot `compact_3c` / `compact_2c` kept strict-tail FPR at **0.04%–0.15%** (`3.09%–3.32%` marginal vs. `3.48%` / `4.92%` for `forest_16_donor`) and detected `SYN_DOS` at **87.7%–88.5%** matched (**100.0%** tail any-hit), while unseen GRE/UDP/ICMP floods did not transfer zero-shot (`0.03%–4.9%`; `forest_16_donor` `0.00%–0.03%`; unseen 39-bit pattern rate: benign `92.80%`, attack `52.38%`). | `exp_5b_cic_iot_2023.py`, `exp_5b_cic_iot_2023.csv`, `exp_5b_cic_iot_2023_by_family.csv` |

---

## 4. Sealed `cdef` Pre-Registered Confirmation (Phase 6)

Full details in [CONFIRMATION_RESULTS.md](CONFIRMATION_RESULTS.md) (`exp_6_sealed_confirmation.py`):

- **Arm A (`frozen_dev_thr`, 15 supported dev rotations):** `compact_3c_f32` reached `91.18%` matched / `87.26%` strict-tail (`0.54%` FPR, `0/75` >5% viols) on `all_sealed` and `85.18%` / `81.19%` (`1.51%` FPR, `0/75`) on `dev_disjoint_sealed` (14.17% dissimilar binaries); `compact_2c_u8` (`1,365.5 B`) reached `91.16%` / `86.88%` (`0/75`) and `84.90%` / `80.74%` (`2/75`) — **both compact models outperform 102 KB `forest_16_donor` (`84.80%` / `77.73%`) and 1.5 KB `forest_10_pair` (`75.60%` / `66.03%`) on strict-tail coverage**.
- **Arm B (13 sealed-only component-disjoint rotations):** `compact_3c_f32` (`87.22%` matched) and `compact_2c_u8` (`86.95%`, `5,989.0 B` total train, `1,356.5 B` detector) outperform `compact_3c_win` (**+3.21 pp** / **+2.94 pp**), `compact_3c_local` (**+1.26 pp** / **+0.99 pp**), `lookup_39bit` (**+4.49 pp** / **+4.22 pp**), and `forest_10_pair` (**+2.54 pp** / **+2.28 pp**), while trailing 61.8 KB `forest_16_donor` (`88.50%`) slightly within CI (`−1.27 pp [−1.99, +0.77]`). `39/39` (100%) progressive donor agreements and full H5 shuffle/Byzantine rescue (`83.57%–85.47%` guarded vs. `21.05%–52.07%` unguarded) confirmed on sealed splits.
