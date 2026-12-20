# Final phase at 6ce18a5

> The [final transfer study](FINAL_TRANSFER.md) updates the guarded fallback, Mirai comparisons, external evidence and reviewer assessment. The results below describe the earlier implementation.

**Historical decision at 4648e32.** The [expanded study](DEFAULT.md) promotes guarded scoring to the CLI default. Use the earlier commit to verify its original implementation checksums. The result files remain unchanged.

## Design recorded before fitting

Three passes only. Preserve the historical release and results. Budget up to 60 CPU minutes for candidate experiments, at most four simultaneous CPU jobs, plus one CUDA comparison capped at 20 GPU minutes. Limit to existing development programs and one exploratory Feng campaign. No physical device study. Run verification separately.

1. Audit and repair. Hosted run 50620846930 stopped at 618 passes after the session timer expired. Local baseline passed 830 in 42.55 s. Allow 240 s per session under the existing 15 minute job limit and retain 20 s per test. Check equal component ownership, sender isolation, class mass normalization and calibration support.
2. Compare layout 5 at fixed population-tail calibration. Within each supported outer split, rotate validation over other architectures with at least 59 benign calibration and remaining test support. Fit again without that source. Rank candidates by worst validation coverage minus benign alert rate across domains and clean and 10% random proxy flips. Break ties in favor of earlier, simpler methods. Inner validation requires source labels. Compare all fixed controls on the outer rotations separately. Check clustered flips, scarce positives, Mirai exclusion and reduced calibration. Promote a general replacement only for consistent domain gains without a worse alert trade-off or a larger inference model. Keep the current default on ambiguous evidence. Compare FedAvg and FedProx at near-matched release size. Try reference-relative multiscale ranks on Feng, with equal source and class contributions.
3. Review evidence, rerun checks and freeze. No tuning on outer results. All data previously explored.

## Decision after review

Release **guarded-residual** as an opt-in prefix profile. Keep the established CLI default and archived residual profile. The gain is preserving the clean residual fit and automatically recovering plain weighting when the proxy becomes unreliable. It costs a coordination step. This rule emerged during review of the source failure mechanism and is **exploratory**. It was outside the original eight-way inner search. It needs independent paired data before any confirmation claim.

The [full table](../results/final/final_table.csv) reports proportions, costs, paired differences from residual, and architecture means. The [fold records](../results/final/nested.json) retain all inner scores, outer results, thresholds and calibrated binary hashes. The [production report](../results/final/prefix_report.json) covers 45 clean fits. Both historical profiles match the earlier 30 fits exactly.

### Before and after

All percentages use layout 5 and full supported calibration. Coverage is the mean fraction of windows in alarm per malicious execution. FPR counts benign executions ever in alarm. Worst values are over individual outer runs. The 95% ranges are paired architecture bootstrap percentiles for the change in coverage in percentage points.

| Population | Old coverage / FPR | Guarded coverage / FPR | Guarded min coverage / max FPR | Change range |
|---|---:|---:|---:|---:|
| Original | 95.10 / 0.93 | 95.10 / 0.93 | 88.21 / 3.125 | 0 to 0 |
| Random 10% | 27.96 / 0.09 | 94.04 / 1.02 | 86.32 / 3.125 | 63.96 to 68.52 |
| Random 20% | 0.03 / 0.16 | 93.94 / 1.00 | 85.83 / 3.39 | 91.31 to 96.42 |
| Clustered 10% | 64.01 / 0.35 | 93.98 / 1.09 | 84.67 / 3.28 | 19.35 to 38.61 |
| Clustered 20% | 39.86 / 0.24 | 92.63 / 0.90 | 78.77 / 3.94 | 45.66 to 58.59 |
| Mirai excluded | 65.32 / 0.55 | 88.03 / 1.50 | 46.52 / 5.00 | 16.42 to 29.78 |
| Matched scarce support | 65.72 / 0.05 | 88.63 / 1.35 | 66.08 / 7.00 | 18.90 to 28.45 |

The two-layout historical 95.12% is a separate estimate. The guard matched all 15 clean single-layout residual binaries. All 180 corrupted fits and 40 low-support fits switched to plain weighting. The FPR increase under corruption matters. A detector close to silence can achieve very low FPR. The clean plain model reached 94.38 / 1.19, the earlier site guard 94.36 / 1.24. No advantage over plain weighting follows on rows that use it.

The 59-run sensitivity reached 95.08 / 1.09 clean, 86.95 / 1.05 without Mirai and 88.08 / 1.15 for scarce support. Below 59 runs the configured binomial rule cannot certify a threshold. Keep abstention. ARM lacks standard support and enters only the separate family protocol, with 10 benign tests per split. One such alert changes its split rate by ten points. The [prior 15 and 30 run controls](TRANSFER_AUDIT.md) remain in force.

### Isolation and statistical interpretation

The existing component construction uses features across the development corpus to define partitions. This is retrospective duplicate control. No fitted coefficient uses the recipient's test data. The study checks unique component ownership across every role. It repeats the original 15 supported rotations and 20 each for withheld Mirai and the class-count control. The latter permits other Mirai components in training. The full family selection procedure uses labels for sampling and exclusion. The held-out family negatives and positives differ from the standard population.

Each inner validation architecture leaves the sender set, donor pool, active-column calculation and fitting panels. Sender screening and private moments are per source. Validation holds out 59 randomly chosen benign components for calibration, testing remaining benign and positive components. Unsupported domains are skipped. The validation objective is the minimum of coverage minus FPR over supported domains and two conditions. The first tied candidate in the recorded arm order wins. The 1,856 validation rows and 5,090 outer rows include repeated measurements. The 59-run rows coincide with full calibration for ARM. Selection needs labeled source validation, unlike the deployed gate. Outer test scores do not choose the per-fold winner.

Nested selection reached 94.10 / 0.98 clean, 90.07 / 1.95 without Mirai and 89.05 / 1.60 with matched low support. Worst FPR reached 10% on the latter two. The clean selector picked plain eight times, repair three, bounded three and traffic once. No global selection advantage was established. The guard and other diagnostics added after that search are reported as fixed exploratory comparisons. Development observations influenced research design across phases.

[Aggregation](validation/final_table.py) averages perturbations and seeds within each architecture before averaging architectures. Enumerate all 27 or 256 ordered architecture resamples with replacement, keeping methods paired. The intervals describe sensitivity to the observed domains. Three or four architectures with shared sources cannot justify population-level significance. No independent-trial interpretation, multiplicity-adjusted discovery or assurance under arbitrary shift is intended. See the [earlier component analysis](SUBMISSION.md#statistical-interpretation) for a different estimand.

### Ablations and stopping decisions

The [candidate code](validation/reliable.py) clips squared error at 0.25. For a binary class with residual mean m and population standard deviation s, the floor max(0.1, 2s − m) gives ESS/n = (f + m)² / ((f + m)² + s²) ≥ 0.8. This bounds concentration within class only. Bounded weighting reached 94.87 / 1.08 clean and 81.48 / 0.75 without Mirai. It can still amplify systematically wrong examples.

Repair substitutes a local host vote only when the cross-fit traffic vote agrees with it and initial mean squared error exceeds 0.05. It refits once and falls back to uniform masses if error stays high. Adaptive also switches to traffic if either proxy class falls below 20%. Balanced scales each class by inverse square root of site class mass. These methods reached 93.82, 90.92 and 92.14% clean. The two views can share errors. A separate 25% blend of trusted adaptation-role benign exposure into residual's negative histogram reached 95.06 / 0.93 with a 2.54% worst FPR. It needs recipient access to pooled statistics beyond the packed model. No consistent gain justified integration.

Square-root pooling of plain masses alone reached 89.46 / 1.15 without Mirai and 89.64 / 1.25 at low support. Its worst clustered 20% coverage fell to 65.96% versus 78.77% plain. The extra branch using it only when all proxy positive fractions were below 20% reached 87.89 / 1.40 without Mirai. Retain these comparisons in the archive. Keep the simpler fallback in production.

### Communication and neural controls

The guarded clean mean is 26,619 training bytes and 2,234 detector bytes versus 26,613 and 2,234. Count masks, donor traffic, encoded histograms and modeled vote exchange. Noise changes occupancy. The validation harness also runs donor setup for traffic controls, so its reported traffic cost includes avoidable donor bytes. Personalization excludes delivery of pooled statistics. Nested validation costs are additional to the selected final fit. All byte counts exclude transport and cryptographic overhead.

The [CUDA comparison](../results/final/cuda_control.json) uses the same proxies, signed-log inputs, prefix scoring and calibration. The 13-unit ReLU models use inverse-frequency class weights, five full-batch fused Adam steps per round at 0.01, fresh local optimizer state and window-count averaging. The [FedAvg](https://proceedings.mlr.press/v54/mcmahan17a.html) and [FedProx](https://arxiv.org/abs/1812.06127) implementations are controlled adaptations. The proximal term is 0.01 times half the squared distance to the frozen incoming vector. There is no test-based checkpoint choice.

| Rounds | Training bytes including mean donor | FedAvg coverage / FPR % | FedProx coverage / FPR % |
|---:|---:|---:|---:|
| 2 | 26,617 | 20.72 / 0.90 | 22.01 / 0.95 |
| 25 | 329,113 | 78.31 / 1.27 | 77.87 / 1.22 |
| 100 | 1,315,513 | 92.02 / 1.61 | 92.01 / 2.41 |

Both use 2,200 bytes for float32 parameters plus threshold combined. The comparison matches payload approximately, with different compute and protocols. Worst 100-round FPR reached 4.10% and 8.20%. The [larger forest](TRANSFER_AUDIT.md) still leads mean coverage in the earlier comparison. No blanket superiority claim follows.

### Feng campaign

The [device records](../results/final/feng_rank.json) compare two supervised endpoint controls with equal device and class weights. Device-local empirical CDF ranks centered at 0.5 and their magnitudes reduce dependence on raw feature scales. Add trailing means over 4 and 16 contiguous epochs with gap resets. Use 120 trusted benign reference episodes, 120 separate benign calibration episodes and all remaining tests. The fitted coefficient vector solves (mean Gram + 0.01 I)β = mean class difference, with each Gram the sum of two class-average second moments including intercept. The recipient contributes no training statistics. This is simulated sufficient-statistic federation, with 319 coefficients for multiscale prediction. Gram matrices are large and can disclose source information.

Instantaneous ranks reached 17.77% mean hit and 1.04% FPR. Multiscale history improved all eight devices to 50.68% mean hit and 1.10% FPR, with worst FPR 5.00%. Device 4 reached only 11.79%, device 5 reached 97.03%. Previous four-epoch boosting reached 40.47 / 0.78. Adjacent episodes share history. Some attacks precede the normal recording, making this offline reference transfer. These are weak recording labels and endpoint decisions. The [original peer residual failure](SUBMISSION.md#independent-device-study) at 0.09% window coverage stands. Stop here.

## Reviewer verdict

**Major revision for a general IoT detection claim. Ready for a narrowly framed methods submission with explicit exploratory status.** The contribution is a compact paired-source protocol with a testable safeguard against disagreement amplification. It does not identify corrupted labels or guarantee safety. The same observed agreement could arise from shared spurious cues. Synthetic flips leave the underlying sensors intact. The primary data reuse, small number of architectures, weak ARM support, underperforming Feng devices and lack of independent paired confirmation limit generalization. Privacy, malicious senders, field latency and hardware efficiency are unverified. The most defensible headline is clean parity with substantial recovery under defined proxy perturbations at six extra simulated bytes. No new dataset or physical hardware was used.

## Frozen implementation and replay

Reference commit 6ce18a59b811f682962d1a2d0fe6658e8e6cd3c2 remains in history. The [checksum file](../results/final/SHA256SUMS) pins the unchanged study and runtime settings, environment lock, implementation and results. Use layout 5, four folds, floor 0.1 and the [vote rule](WEIGHTING.md#guarded-residual-voting). No recipient label selects the profile. Reset prefix state at program boundaries. The release binding distinguishes the profiles even when raw binaries coincide.

After [development preparation](CONSISTENCY.md#reproduction) and the [Feng caches and bursts](TRANSFER_AUDIT.md#reproduction), run in Linux from the repository root. The CUDA comparison used an RTX 5060 Ti and PyTorch 2.14.1+cu130. The compact study and Feng use CPU. The run stopped after the fixed matrices well within the budget. No further search is scheduled.

```bash
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
sha256sum -c results/final/SHA256SUMS
uv sync --locked
uv run --locked python -m docs.validation.nested
uv run --locked python -m docs.validation.final_table
uv run --locked python -m docs.validation.feng_rank --filtered
uv run --locked python -m docs.validation.cuda_control
uv run --locked fedcueguard residual
uv run --locked fedcueguard release 41 mips --profile guarded-residual
for file in nested.json final_table.csv feng_rank.json cuda_control.json
do
    cmp "outputs/$file" "results/final/$file"
done
cmp outputs/reports/residual.json results/final/prefix_report.json
make check
make build
```

The scripts replace generated outputs and never append to published evidence. The table generator checks 585 calibrated hashes and metric pairs against the original stress grid. All 55 clean outer fits also check production training equivalence before calibration. Seed 41 MIPS release SHA-256 was 819be2d1177e16feb33766cd3630abe8020f40d56cbcf63b73092bab8ccb68d8. Floating-point differences across GPU kernels or libraries require comparing per-fold metrics and decisions. The repository quality job uses synthetic test data and does not repeat the full experiment.

### Final engineering review

Local two-worker verification passed 832 tests in 72.42 seconds at 96.87% branch-inclusive coverage, including profile release, decoding, prediction, fallback and majority boundaries. The original session limit would have interrupted this run. The full quality target, wheel and source distribution passed. Static checks cover production architecture, dependencies, complexity, imports and test integrity. The focused manual audit followed the paired data, component definitions, sender and proxy computations, wire pooling, calibration, replay and comparison paths. Archived studies and ignored local scratch work were not independently rederived. The existing physical-device exclusion remains in force.
