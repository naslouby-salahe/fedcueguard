# FedCueGuard — Sealed `cdef` Confirmation Results (Phase 6)

**Execution date:** 17 December 2026
**Pre-registered protocol:** [CONFIRMATION_PROTOCOL.md](CONFIRMATION_PROTOCOL.md)
**Runner script:** `outputs/strengthen/exp_6_sealed_confirmation.py` (single pass, zero post-hoc tuning)

---

## 1. Provenance, Corpus & Structural Summary

| Item | Value |
|---|---|
| `docs/CONFIRMATION_PROTOCOL.md` SHA-256 | `c96dfbfde986fea1cee08a147034989c5829fd2abf6dd094dc1cfae62c8986ad` |
| `sealed_per_binary.npz` SHA-256 | `06db3cf5b011a5dc58109276e2c1525d755ec1017ab2927eb2c01e2d0eb9e1a8` |
| `sealed_windows16.npz` SHA-256 | `9d98d5e22352cbec75eb4c0b79af328aa1d80a7d1d825f138599dce655db8329` |
| Sealed corpus programs | **4,207** total (**2,325** Benign, **1,882** positive) |
| Architecture distribution | `arm`: 1,187 · `mips`: 997 · `mipsel`: 961 · `x86`: 1,062 |
| Family distribution | Benign 2,325 · Mirai 1,808 · DarkNexus 47 · Gafgyt 13 · Generic 10 · Agent 2 · Tsunami 1 · Rudedevil 1 |
| Dev-disjoint sealed (`max_cos_to_dev < 0.99`) | **596 / 4,207 (14.17%)** |
| Arm B sealed components & support | **1,301** components; **13 / 20** rotations supported (`support_minimum = 20`: `mips` 5/5, `x86` 5/5, `mipsel` 3/5, `arm` 0/5); **0 / 20** `unused`-component rotations supported |

**Structural calibration note in Arm B:** Because the sealed `cdef` split contains ~1/3 as many programs as the development split (`4,207` vs. `12,816`), the 13 supported Arm B rotations contain **`38` to `56` calibration benign runs** (`< 59`). Under the Neyman–Pearson Binomial order-statistic bound ($\Pr\{\operatorname{Binomial}(n_0, 0.95) \ge k\} \le 0.05$, requiring $n_0 \ge 59$ since $0.95^{58} = 0.0510 > 0.05$ and $0.95^{59} = 0.0485 \le 0.05$), Co-Primary 1 (`POPULATION_TAIL`) is structurally undefined (`None`) across all Arm B rotations, while `RANKING` (`matched`, `any_hit`, `roc_auc`) and `MARGINAL` thresholds are well defined (`marg_fpr = 2.71%–2.93%` for compact variants). In Arm A, large per-architecture benign calibration pools (`cal_benign = 250–316`) support both endpoints.

### Arm A Partition Sizes per Recipient Architecture

| Architecture | `cal_benign` | `test_benign` | `test_positive` | `disjoint_test_benign` | `disjoint_test_positive` |
|---|---:|---:|---:|---:|---:|
| `arm` *(dev-unsupported)* | 250 | 251 | 686 | 8 | 81 |
| `mips` | 285 | 286 | 426 | 33 | 37 |
| `mipsel` | 310 | 311 | 340 | 51 | 24 |
| `x86` | 316 | 316 | 430 | 89 | 42 |

---

## 2. Arm A — Prospective Development → Sealed Generalization (15 Supported Dev Rotations)

### 2A. Frozen Development Thresholds (`frozen_dev_thr`, mean over 15 rotations × 5 compact layouts or 15 forests)

| Stratum | Model | Det Bytes | Matched (%) | Any-Hit (%) | AUC (%) | Tail Cov (%) | Tail FPR (%) | Tail >5% Viols |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `all_sealed` | `compact_3c_f32` | 2,263.7 | 91.18 | 98.62 | 95.46 | **87.26** | 0.54 | **0/75** |
| `all_sealed` | `compact_3c_u16` | 2,263.7 | 91.18 | 98.62 | 95.46 | **87.26** | 0.54 | **0/75** |
| `all_sealed` | `compact_3c_u8` | 2,029.8 | 91.17 | 98.62 | 95.46 | **87.21** | 0.54 | **0/75** |
| `all_sealed` | `compact_2c_f32` | 1,521.7 | 91.17 | 98.64 | 95.53 | **86.92** | 0.54 | **0/75** |
| `all_sealed` | **`compact_2c_u8`** | **1,365.5** | **91.16** | **98.65** | 95.53 | **86.88** | **0.54** | **0/75** |
| `all_sealed` | `compact_3c_adaptive` | 2,263.8 | 91.18 | 98.62 | 95.46 | 87.24 | 0.54 | 0/75 |
| `all_sealed` | `compact_3c_win` | 2,253.2 | 90.71 | 98.46 | 96.33 | 85.31 | 0.47 | 0/75 |
| `all_sealed` | `compact_3c_local` | 2,263.5 | 90.79 | 98.26 | 95.43 | 85.96 | 0.59 | 0/75 |
| `all_sealed` | `compact_3c_2means` | 2,260.5 | 89.02 | 97.46 | 95.07 | 82.50 | 0.62 | 0/75 |
| `all_sealed` | `lookup_39bit` | 2,598.8 | 90.35 | 99.03 | 97.15 | 79.05 | 0.44 | 0/15 |
| `all_sealed` | `forest_10_pair` | 1,520.0 | 88.29 | 97.96 | 95.49 | 75.60 | 0.55 | 0/15 |
| `all_sealed` | `forest_17_pair` | 2,640.0 | 90.02 | 98.40 | 95.82 | 82.86 | 0.45 | 0/15 |
| `all_sealed` | `forest_16_donor` | 101,952.7 | 91.38 | 98.65 | 97.63 | 84.80 | 0.46 | 0/15 |
| `dev_disjoint_sealed` | `compact_3c_f32` | 2,263.7 | **85.18** | **99.93** | 93.03 | **81.19** | 1.51 | **0/75** |
| `dev_disjoint_sealed` | `compact_3c_u16` | 2,263.7 | 85.18 | 99.93 | 93.03 | 81.19 | 1.54 | 0/75 |
| `dev_disjoint_sealed` | `compact_3c_u8` | 2,029.8 | 85.18 | 99.93 | 93.05 | 81.12 | 1.51 | 0/75 |
| `dev_disjoint_sealed` | `compact_2c_f32` | 1,521.7 | 84.92 | 99.82 | 93.09 | 80.79 | 1.57 | 2/75 |
| `dev_disjoint_sealed` | **`compact_2c_u8`** | **1,365.5** | **84.90** | **99.79** | 93.12 | **80.74** | **1.57** | 2/75 |
| `dev_disjoint_sealed` | `compact_3c_adaptive` | 2,263.8 | 85.18 | 99.93 | 93.03 | 81.16 | 1.51 | 0/75 |
| `dev_disjoint_sealed` | `compact_3c_win` | 2,253.2 | 83.74 | 99.04 | 94.32 | 77.88 | 0.89 | 1/75 |
| `dev_disjoint_sealed` | `compact_3c_local` | 2,263.5 | 84.28 | 98.69 | 93.03 | 79.80 | 1.50 | 3/75 |
| `dev_disjoint_sealed` | `compact_3c_2means` | 2,260.5 | 81.59 | 97.97 | 92.58 | 75.59 | 1.03 | 5/75 |
| `dev_disjoint_sealed` | `lookup_39bit` | 2,598.8 | 83.74 | 100.00 | 95.32 | 73.03 | 1.42 | 0/15 |
| `dev_disjoint_sealed` | `forest_10_pair` | 1,520.0 | 78.00 | 97.23 | 93.23 | 66.03 | 1.38 | 1/15 |
| `dev_disjoint_sealed` | `forest_17_pair` | 2,640.0 | 82.38 | 98.55 | 93.67 | 74.70 | 0.84 | 0/15 |
| `dev_disjoint_sealed` | `forest_16_donor` | 101,952.7 | 86.16 | 99.84 | 96.30 | 77.73 | 1.21 | 0/15 |

### 2B. Sealed Benign Recalibration & Descriptive `arm` (`dev_supported = 0`)

- Under `sealed_benign_recal` (`all_sealed`, 15 supported rotations), `compact_3c_f32` reached `91.23%` tail coverage at `4.67%` mean tail FPR (`44/75` >5% viols), `compact_2c_u8` reached `91.21%` at `4.52%` FPR (`39/75`), and `forest_16_donor` reached `91.25%` at `4.22%` FPR (`5/15`). Under `dev_disjoint_sealed`, calibrating on `all_sealed` benign runs and testing strictly on the 14.17% dissimilar benign subset caused tail FPR shift across **all** models (`compact_3c_f32`: `8.48%` tail FPR, `51/75`; `compact_2c_u8`: `8.04%`, `50/75`; `forest_16_donor`: `6.14%`, `10/15`; `forest_10_pair`: `10.21%`, `14/15`).
- Descriptive `arm` slice (5 `dev`-unsupported rotations where `arm` had `250` cal benign + `937` test runs in `cdef`): compact variants reached `50.81%` matched on `all_sealed` (`70.18%` matched on `dev_disjoint_sealed`), matching `forest_16_donor` (`50.96%` / `71.00%`).

Full rows: `outputs/strengthen/results/exp_6_sealed_arm_a.csv` and `exp_6_sealed_arm_a_summary.csv`.

---

## 3. Arm B — Independent Sealed-Only Multi-Site Protocol (13 Supported Rotations)

### 3A. Model Summary (`exp_6_sealed_arm_b_summary.csv`)

| Model | Donor (B) | Upload (B) | Total Train (B) | Det Bytes | Matched (%) | Any-Hit (%) | AUC (%) | Marg Cov (%) | Marg FPR (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `compact_3c_f32` | 278.9 | 24,811.6 | 25,135.5 | 2,170.7 | 87.22 | 99.09 | 94.62 | 87.14 | 2.91 |
| `compact_3c_u16` | 278.9 | 14,272.2 | 14,596.2 | 2,170.8 | 87.23 | 99.09 | 94.62 | 87.14 | 2.91 |
| `compact_3c_u8` | 278.9 | 8,473.6 | 8,797.6 | 2,022.0 | 87.18 | 99.09 | 94.64 | 87.16 | 2.93 |
| `compact_2c_f32` | 278.9 | 16,620.7 | 16,944.6 | 1,457.4 | 86.92 | 99.17 | 94.70 | 86.75 | 2.71 |
| **`compact_2c_u8`** | **278.9** | **5,665.1** | **5,989.0** | **1,356.5** | **86.95** | **99.17** | **94.70** | **86.81** | **2.71** |
| `compact_3c_adaptive` | 278.9 | 24,811.6 | 25,135.5 | 2,170.7 | 87.22 | 99.09 | 94.62 | 87.14 | 2.91 |
| `compact_3c_win` | 278.9 | 24,811.6 | 25,135.5 | 2,168.0 | 84.01 | 98.41 | 95.68 | 81.71 | 2.88 |
| `compact_3c_local` | 0.0 | 25,530.0 | 25,530.0 | 2,170.9 | 85.96 | 98.69 | 94.73 | 86.27 | 3.41 |
| `compact_3c_2means` | 0.0 | 26,371.0 | 26,371.0 | 2,168.7 | 84.17 | 98.07 | 94.06 | 83.24 | 2.27 |
| `lookup_39bit` | 278.9 | 0.0 | 278.9 | 1,946.6 | 82.73 | 99.55 | 96.82 | 82.63 | 2.25 |
| `forest_10_pair` | 0.0 | 1,520.0 | 1,520.0 | 1,520.0 | 84.68 | 98.32 | 94.86 | 81.65 | 3.62 |
| `forest_17_pair` | 0.0 | 2,640.0 | 2,640.0 | 2,640.0 | 87.51 | 98.90 | 95.09 | 86.68 | 4.40 |
| `forest_16_donor` | 278.9 | 61,799.2 | 62,078.2 | 61,799.2 | 88.50 | 99.18 | 96.51 | 87.28 | 3.72 |

### 3B. Paired Component-Weighted Bootstrap CIs (`matched`, 400 exponential draws, `seed = 9317`)

| Anchor − Comparator | Mean Diff (pp) | 95% CI (pp) | W / T / L |
|---|---:|---|---:|
| `compact_3c_f32` − `compact_3c_u8` | +0.04 | [−0.03, +0.11] | 6 / 4 / 3 |
| `compact_3c_f32` − `compact_2c_u8` | +0.27 | [−0.10, +0.45] | 7 / 2 / 4 |
| `compact_3c_f32` − `compact_3c_win` | **+3.21** | **[+1.79, +4.95]** | 12 / 0 / 1 |
| `compact_3c_f32` − `compact_3c_local` | **+1.26** | **[+0.39, +1.62]** | 11 / 0 / 2 |
| `compact_3c_f32` − `compact_3c_2means` | **+3.06** | **[+2.02, +4.25]** | 13 / 0 / 0 |
| `compact_3c_f32` − `lookup_39bit` | **+4.49** | **[+1.37, +7.21]** | 11 / 0 / 2 |
| `compact_3c_f32` − `forest_10_pair` | **+2.54** | **[+0.85, +5.44]** | 10 / 0 / 3 |
| `compact_3c_f32` − `forest_17_pair` | −0.29 | [−1.01, +2.21] | 7 / 0 / 6 |
| `compact_3c_f32` − `forest_16_donor` | −1.27 | [−1.99, +0.77] | 3 / 0 / 10 |
| `compact_2c_u8` − `compact_3c_win` | **+2.94** | **[+1.69, +4.71]** | 11 / 0 / 2 |
| `compact_2c_u8` − `compact_3c_local` | **+0.99** | **[+0.35, +1.33]** | 11 / 0 / 2 |
| `compact_2c_u8` − `forest_10_pair` | **+2.28** | **[+0.59, +5.39]** | 9 / 0 / 4 |
| `compact_2c_u8` − `forest_16_donor` | −1.54 | [−2.34, +0.77] | 3 / 0 / 10 |

### 3C. Certificate Exactness (H4) & Fault Protection (H5) on Arm B

- **H4 Progressive Exchange (`exp_6_sealed_exchange.csv`):** **`39 / 39` (100%)** exact fixed-point grouping agreements across all supported donor links (`13` rotations × `3` sites; mean donor traffic `278.9 B` per rotation, `1–6` rounds per site).
- **H5 Fault & Byzantine Suite (`exp_6_sealed_faults.csv`):**

| Fault | Sites | Unguarded Matched (%) | Guarded Matched (%) | Fallback Rate |
|---|---:|---:|---:|---:|
| `shuffle_100` | 1 | 52.07 | **84.68** | 33.05% |
| `shuffle_100` | 2 | 21.93 | **83.57** | 97.15% |
| `byzantine_sign_flip` (`-moment`) | 1 | 49.92 | **85.47** | 33.33% |
| `byzantine_sign_flip` (`-moment`) | 2 | 21.05 | **84.38** | 66.67% |

---

## 4. Unconditional Verdict Table (Pre-Registered Hypotheses H1–H5)

| Hypothesis | Verdict | Evidence & Nuances |
|---|---|---|
| **H1 (Tail Supremacy at Tiny Footprint)** | **Confirmed in Arm A (`frozen_dev_thr`); Mixed in Arm B & `dev_disjoint` Recal** | On Arm A `frozen_dev_thr`, both `3c` (`87.26%` all / `81.19%` disjoint) and `2c_u8` (`86.88%` / `80.74%`, `1,365.5 B`) beat 102 KB `forest_16_donor` (`84.80%` / `77.73%`) and 1.5 KB `forest_10_pair` (`75.60%` / `66.03%`) with `0.54%–1.57%` FPR. In Arm B, `POPULATION_TAIL` is undefined (`cal_runs = 38–56 < 59`), while compact models beat `forest_10_pair` (`+2.54 pp` / `+2.28 pp`) and trail `forest_16_donor` slightly (`-1.27 pp` / `-1.54 pp`) at **2.2–1.4 KB** vs **61.8 KB**. Under `sealed_benign_recal`, `dev_disjoint` exhibits `6.14%–10.21%` tail FPR across all learners due to benign shift from the 85.83% `dev`-similar calibration pool. |
| **H2 (Exposure vs. Window)** | **Confirmed** | Exposure outperforms Window on Arm A `all_sealed` (`91.18%`/`87.26%` vs `90.71%`/`85.31%`), Arm A `dev_disjoint` (`85.18%`/`81.19%` vs `83.74%`/`77.88%`), and Arm B (`87.22%` vs `84.01%`, **`+3.21 pp [+1.79, +4.95]`**, 12W/1L). |
| **H3 (Quantized Upload Fidelity)** | **Confirmed** | `compact_3c_u8` cuts upload bytes by **65.8%** (`8,473.6 B` vs `24,811.6 B`) within **−0.04 pp** (`matched`) and **−0.05 pp** (`tail_cov`). Unified `compact_2c_u8` cuts uploads by **77.2%** (`5,665.1 B`, `5,989.0 B` total train, `1,356.5 B` detector) within **−0.27 pp** on Arm B and **−0.02 pp / −0.38 pp** on Arm A. |
| **H4 (Certificate Exactness)** | **Confirmed** | **`39 / 39` (100%)** exact agreement between progressive 24-bit bit-plane exchange and fixed-point donor partitions. |
| **H5 (Fault & Byzantine Protection)** | **Confirmed** | Two-layer guard rescues `100%` shuffle (`52.07% -> 84.68%`, `21.93% -> 83.57%`) and Byzantine `-moment` sign-flip (`49.92% -> 85.47%`, `21.05% -> 84.38%`). |
