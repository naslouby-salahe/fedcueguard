# FedCueGuard development audit

**17 December 2026 | Decision for the next independent study**

Retain the three-cycle reference. For a smaller delivery budget, advance **two cycles with smoothing 0.001**. This reduced median delivery by 748 bytes (33.0%) and mean histogram upload by 8,695 bytes (32.8%). The matched coverage difference was −0.049 percentage points, with a conditional 95% interval of −0.264 to +0.058. No equivalence margin was specified. The data support an engineering trade-off. They cannot establish equivalent detection or superior generalization.

**Reviewer assessment — major revision before a high-impact journal submission.** The strongest result is a precise training decision under partial disclosure of quantized summaries, combined with a small network-only model whose objective distinguishes window coverage from run exposure. The certificate belongs to the reference protocol. The compact experiments used full donor moments. The evidence for needing other sites is concentrated in particular training compositions, and the evidence for deployment remains thin.

[Replay instructions](AUDIT_REPLAY.md) · [Research design](FINAL_RESEARCH_DESIGN.md) · [Profile comparisons](../results/profile_comparisons.csv) · [Paired intervals](../results/compact_intervals.csv) · [Individual rotations](../results/compact_sensitivity.csv)

## 1. Reference and verification

The clean starting point was commit `0cc5aa8c194c0699d3237661a3121aaf1567e23b`. The original result tables are available at that commit. A local copy of the original reports, cache, releases and results was preserved before running the new code. The revised implementation regenerated the production rotation, means, contrasts and uncertainty tables byte for byte. The original cost measurements remain historical. Timing varies between runs.

The development input consisted of two precomputed NPZ tables. The pipeline checked source and prepared digests, finite features, ownership, the retained lengths and sorted arrays. All 205,020 retained windows were finite. Across 12,816 programs the original component construction recovered 2,429 components. All 20 manifest digests matched. A separate pass checked that no selected component appeared twice within a rotation, including across roles. Neither the pairing upstream of those two tables nor the original packet-to-window extraction can be independently verified from the supplied summaries. No sealed file was opened.

The review covered the production modules, tests, configuration, architecture and pipeline checks, the study specification and the local exploratory evidence. The file inventory and parsing pass covered the source and historical artifacts. Scientific checks concentrated on executable paths and result-bearing comparisons. The earlier exploratory pilots were not all reimplemented or independently rerun.

The [historical file](../results/development_comparisons.csv) has 4,645 rows. Mapping method names, recipient, seed, support and within-rotation counts yields 2,315 direct counterparts in the [production table](../results/rotation_metrics.csv). All eight printed metrics match in 2,307 rows. The other eight differ only in the final AUC decimal, six on seed 42 MIPS and two on seed 45 ARM. Unrounded values are within 0.000000500001 points of the saved rounded values. The remaining 45 production rows apply the later majority heuristic to the initial mixes. They have no matching historical method row. Historical scarcity and challenger results remain exploratory. The forests study does reproduce bridge.

## 2. What changed and why

| Severity | Root cause and consequence | Repair and evidence |
|---|---|---|
| High | Code hashing was off. Partial keys missed calibration settings, evaluation code and nested study files. A successful cached run could silently report old science. | Enable hashing by default. Use one source snapshot per CLI invocation, including NumPy and scikit-learn versions. Include study settings in downstream record keys. Tests changed the calibration rate and a nested file and verified recomputation. Cold runs used empty cache directories. |
| High | Release construction evaluated recipient test rows and truth as a side effect of the shared evaluation path. No evidence showed those labels changed the model. | Fit from source panels and calibrate using only the calibration partition. A regression test removes the test role entirely. An independent replay of 300 releases recovered all model sizes, thresholds and metrics. |
| High | The two-site ablation rebuilt its eligibility set from every retained source, overriding sender failures. The fault study and serialization check depended on variant order. | Intersect retained sites with screened sites and use the configured release variant. Synthetic failed-sender and reordered-variant tests reproduced both defects. All 60 clean screenings passed, explaining unchanged clean numbers. |
| High | Invalid rates, empty studies, reversed partitions, host-dependent adaptation and unsupported quantizer widths could fail late or misrepresent the intended estimator. | Reject 14 infeasible configurations in regression tests. In particular, signed storage accepts 2–8 bits and adaptation requires fitted traffic targets. |
| Medium | A marked upload could contain invalid probabilities. A malformed layout could silently reconstruct a different scoring rule. The old manifest did not bind the study settings or context to the model. | Validate marked frequencies and cyclic permutations. Check format, release context, detector and configuration together. Tests reject changed layout metadata and smoothing. Reissue legacy manifests with `release`. A digest detects inconsistency. It supplies no authentication against an actor who can replace the entire release. |
| Medium | Dense run-by-cell arrays included unreachable cells. Projection allocated a three-dimensional integer tensor. | Store only occupied columns at each site and restore the full order before encoding. Shift and accumulate one bit plane at a time. The reference binary for seed 41 MIPS was unchanged. |
| High for inference | Repeated programs made rotation-level significance tests misleading. Adaptation in one seed can overlap evaluation in another. | Added paired component weighting and a second evaluation panel excluding every component ever assigned to adaptation. Results and counts are retained even for unsupported rotations. |

The full configuration binding requires the matching study YAML for prediction. The source fingerprint is fixed for the lifetime of a CLI command. Run distinct studies in separate processes and directories. The cache assumes trusted local storage. Its validity checks do not defend against deliberate substitution of a well-formed cached result.

## 3. What the performance numbers measure

Each matched figure is the mean fraction of malicious windows flagged per malicious run at an interpolated 5% benign-run alert rate. Any flagged window alerts a benign run. This ranking measure uses evaluation labels retrospectively. Marginal columns use a strict threshold set on separate benign calibration runs. Averages give each supported rotation the same weight after averaging layouts. There are five seeds, three supported recipients per seed and five layouts per compact method. ARM as recipient had 9–13 calibration runs. The benchmark retains its rows and abstains where calibration is unavailable.

| Method | Matched % | Marginal coverage % | Benign alerts % | ROC AUC % | Median detector bytes |
|---|---:|---:|---:|---:|---:|
| Reference, three cycles, 0.001 | 90.31 | 89.73 | 4.34 | 94.97 | 2,267 |
| Two cycles, 0.001 | 90.26 | 89.69 | 4.50 | 95.03 | 1,519 |
| Three cycles, 0.000001 | 90.52 | 90.06 | 4.28 | 94.96 | 2,263 |
| Two cycles, 0.000001 | 90.52 | 90.07 | 4.44 | 95.01 | 1,513 |
| Shared forest, 10 leaves, hard donor groups | 84.41 | 84.75 | 5.04 | 95.65 | 1,530 |
| Unrestricted shared forest, 16 trees, one donor | 90.74 | 90.42 | 4.14 | 97.60 | 104,030 |
| Shared forest, 48 trees, two peers | 90.96 | 90.51 | 3.64 | 97.89 | Unmeasured |

The 10-leaf budget follows from 16 trees, five bytes per node and a ten-byte header. All five capped targets were run. The hard donor target led this group. At 17 leaves the strongest small forest scored 88.32% at 2,650 bytes. The two-cycle detector ranged from 1,380 to 1,685 bytes, so the 1,530-byte comparison matches typical size and does not impose a hard cap. FedAvg with peer targets reached 88.34%, shared exact ridge 89.68% and personalized ridge 89.83%. These are controlled feature-map comparisons. They do not exhaust multimodal FL. The unrestricted forests still lead on broad ranking quality. See [all means](../results/variant_means.csv).

### Provider and recipient heterogeneity

For the original single-provider forest, the matched mean was 88.51% versus 86.77% for local host grouping, 86.23% for traffic ranks, 88.20% for the largest peer and 84.53% for traffic summaries. The local-host difference was +1.74 points, conditional interval +0.98 to +2.09, median zero. The incremental gain over the largest peer was +0.31 [−0.07, +0.49]. ARM as provider was selected for inspection after observing performance.

| Provider | Reference % | Local host % | Difference in points |
|---|---:|---:|---:|
| ARM | 84.02 | 79.05 | +4.97 |
| MIPS | 90.06 | 90.21 | −0.14 |
| MIPSel | 89.74 | 89.10 | +0.63 |
| x86 | 92.48 | 92.59 | −0.11 |

For the compact method, removing ARM leaves 90.362% with local groups and 90.368% with two-site exchange. The corresponding two-cycle results are 90.270% and 90.274%. Pooling, model architecture and cross-site supervision must therefore be credited separately.

| Compact recipient | Three cycles % | Two cycles % | Two-cycle marginal alerts % |
|---|---:|---:|---:|
| MIPS | 92.52 | 92.54 | 5.09 |
| MIPSel | 93.16 | 93.11 | 4.40 |
| x86 | 85.24 | 85.12 | 4.01 |

The two-cycle means by seed 41–45 were 90.41, 90.80, 88.30, 91.38 and 90.39%. x86 remains the weakest supported recipient. Marginal alerts exceeded 5% in 29 of 75 reference layouts and 30 of 75 two-cycle layouts, reaching 12.0% and 10.4%. The stricter tail rule reduced both counts to zero on these panels, while coverage fell to 86.44% and 86.05%. A mean below 5% cannot serve as a per-site guarantee.

## 4. Development experiments and failed hypotheses

The initial hypothesis was that a mixture of window frequency and distinct-run exposure could improve ranking without losing matched coverage. The 50/50 mixture scored 89.32% on the adaptation panels, against 89.41% for exposure alone. Window frequency alone improved AUC but lowered matched coverage to 88.62%. This is consistent with different losses for an average window and an alert on any window.

The second experiment varied smoothing over orders of magnitude and removed complete balanced cycles. Dropping one cycle preserves equal feature participation and lowers the number of lookups and histogram cells by a third. Smaller smoothing increases the absolute log ratio when one class has no observations in a cell. It also increases sensitivity to sparse class counts. The [adaptation grid](../results/adaptation_grid.csv) includes all 16 settings. Two cycles and 0.000001 reached 89.66% against 89.41% for the reference, winning 12 of 15 rotations after the configured tie tolerance. Three cycles with that smoothing reached 89.78%. The smaller combination was selected for its size before comparing development evaluation panels. Adaptation labels were used only for offline selection. This is another reason the experiment cannot establish prospective accuracy.

The low-smoothing candidate beat the reference by 0.220 points [0.030, 0.436] on all supported rotations. The one-factor controls show that nearly all the gain came from smoothing. Removing all components previously seen in adaptation reduced the difference to +0.116 [−0.146, +0.487]. Of 1,329 distinct evaluation components across supported rotations, 679 occurred in an adaptation role. Seed 45 MIPSel retained only 19 positives and fell below the unchanged support minimum. The other 14 comparisons remain in the filtered estimate.

For two cycles with 0.001 smoothing, external versus local grouping gained +0.644 [0.433, 1.244] overall and +0.566 [0.369, 1.443] on the filtered panel. Exposure versus window accounting gained +0.936 [0.575, 1.676] and +0.537 [0.382, 1.454], respectively. With very low smoothing the filtered exposure contrast shrank to +0.104 [−0.077, 0.598]. These intervals reuse 400 shared exponential component-weight draws. They condition on training and model selection. They omit variation due to new labs, refitting and multiplicity.

### Small training pools and linkage faults

Matched coverage with 45 positives among 50 source programs illustrates the cost of a small prior. The enrichment study samples by truth offline, keeps original donor pools and evaluates individual non-ARM sources. Its gate checks donor eligibility and receiver alignment. This diagnostic differs from screening the full three-site learner.

| External guidance | Initial % | Repeat % |
|---|---:|---:|
| Three cycles, 0.001 | 77.15 | 81.58 |
| Two cycles, 0.001 | 78.15 | 80.54 |
| Two cycles, 0.000001 | 66.64 | 69.91 |

The original gains over matched local grouping were +5.69 and +4.41 points in this setting. At 5 and 25 positives, gains ranged from −0.47 to +0.23. Five negative programs give weak evidence about rare benign exposures. The observed instability is consistent with that mechanism, although it does not isolate all sources of error. The post hoc majority rule is retained as a diagnostic. There is no validated trigger for selecting a model by presumed prevalence.

On the first layout, shuffling host linkage at one, two and all three sites reduced unguarded two-cycle coverage to 58.80%, 26.74% and 1.67%. Screening and fallback recovered 88.64%, 87.13% and 87.14%. All-three failure is close to the two-means traffic control at 87.47% averaged across layouts. For the reference forest, both-peer corruption went from 66.00% to 86.19% with 133 fallbacks in 135 fits. Provider corruption went from 81.33% to 85.90% with 126 fallbacks. Local ranks alone reached 86.23%. Random mispairing is a linkage stress test. It supplies no guarantee against malicious clients or distribution shift.

## 5. Leakage, family support and practical costs

No exact 39-value evaluation window matched a training window in the supported splits using bytewise equality after conversion to float64. In contrast, 98.73% of evaluation windows on average had a previously observed 39-bit positive-indicator pattern. A direct training-pattern lookup using identical proxy groups and exposure counting reached 88.41% matched coverage and 86.84% calibrated coverage with 3.01% alerts. This diagnostic suggests that pattern reuse explains much of the achievable performance. The projected groups improve on this particular lookup. Behavior on genuinely unfamiliar traffic remains unknown.

The [dataset description](https://www.unb.ca/cic/datasets/ynu-iot-2026.html) identifies generated benign programs and controlled malware execution. The supported positive evaluation appearances comprised 646 Mirai, 29 DarkNexus and 13 Gafgyt, representing 461, 25 and seven distinct programs respectively. Marginal coverage averaged over appearances and layouts for the reference was 89.05%, 93.58% and 96.54% respectively. These latter two numbers have very little independent support. No other family had supported evaluation appearances. No claim about previously unseen malware families or real benign background rates follows.

### What has to move

For the original 45 provider fits, progressive decoding agreed with the 24-bit grouping in every case, at 245.73 bytes and 4.20 rounds on average. Fixed eight-bit messages also agreed in all 45, at 258.76 bytes in one round. The certificate guarantees agreement with the finite teacher under its assumptions. The observed 13.02-byte saving alone is unlikely to justify additional round trips in a latency-sensitive setting.

A separate check replayed the compact learner's 45 actual single-donor links through the reference message routines. Each source chose the largest eligible other site. Summing the three links per rotation, including one status byte per link, gave 1,030.8 bytes on average for full planes, 387.6 for eight bits and 312.6 for progressive transmission. All three recovered the same groups in each observed case. The compact fit uses full moments. This replay is a communication estimate, separate from its training path.

Adding the full donor messages to the measured histograms gives mean traffic of 27,501.2 bytes for the reference compact model and 18,805.8 for two cycles. With two packed presence masks per site and three unicast returns of the active mask, add another 45 bytes. The figures exclude eligibility coordination, site-size exchange, transport, authentication and retransmission. A separate model transfer is needed for each recipient. The one-provider and pooled studies solve different sharing problems.

### Runtime and memory

A sequential workstation replay of the starting commit and revised learner used the same prepared tables, one BLAS thread and the configured five timing repetitions. Refactoring window projection from a 3D `int64` tensor reduction to bit-plane shifts lowered median batch scoring on the **same three-cycle reference detector** from 1.684 to about 0.45–0.47 microseconds per window (~3.7×). Dropping from three cycles to two cycles on the same revised code then lowered median batch scoring from ~0.47 to about 0.30 microseconds (~33–36% further reduction). The decoded array estimate fell from 45,074 to 30,052 bytes with two cycles. The starting version's median timed fit section took 5.77 ms, against roughly 3 ms after the implementation changes. This timer starts after layout construction and includes evaluation and encoding. The [current costs table](../results/costs.csv) is a separate replay. None of the timings measures single-request latency on an embedded sensor.

With hashing enabled, the final cold reference evaluation took 7.36 s, the cached evaluation 1.14 s and cached teaching 0.49 s. Timings include process startup. The full comparison suite includes expensive repeated fault fits. The cache avoids many repeated fits while the timing command always runs fresh.

## 6. Novelty and review decision

[Random ferns](https://pubmed.ncbi.nlm.nih.gov/20075471/) already use grouped binary tests and probabilistic scoring. [FedMultimodal](https://mi-zhang.github.io/papers/2023_KDD_FedMultimodal.pdf) places missing modalities within an established federated research area. [Directed linkage](https://proceedings.mlr.press/v32/carlsson14.html) and [distributed classification quantization](https://arxiv.org/abs/1911.00216) also have substantial prior art. Together with the comparisons in §6 of the design, this rules out broad priority claims for binary groups, missing modalities, moment transfer or progressive precision. This is a targeted comparison. It cannot establish worldwide priority.

The narrower contributions worth defending are the directed sufficient condition for an oriented, trimmed grouping under shared coefficient uncertainty, and the empirical proxy-loss upper bound that charges each negative run once per occupied cell. The first has a verifiable exactness target. The second explains why a compact scorer can improve matched coverage while losing AUC. Neither establishes that transfer helps every provider. Without independent data, a reviewer can reasonably attribute an apparent clean advantage to the chosen SYN cue, generated workloads, imbalanced proxy groups or this particular set of architectures.

The practical acceptance criteria are a measured resource advantage, faithful reconstruction, competitive matched coverage relative to a similarly sized model, and transparent accounting of losses under calibration and stress. Two cycles with original smoothing meet those development criteria. A strict false-alarm service objective, a general benefit of cross-site guidance and a universal compression advantage remain unsubstantiated. Stronger evidence needs a prospectively frozen comparison on independent sites with genuine benign workloads, a declared label budget and hardware measurements. Formal privacy and adversarial integrity require separate analysis. Reject a deployment or broad superiority claim on this evidence. Proceed with the narrower methods paper and an independent study under §14.

## 7. Verification record

- The final quality gate ran 666 tests in 27.34 seconds at 98.96% combined coverage. It included architecture and reachability scans, lint, formatting, static types, Semgrep, imports, dead code, dependency checks and complexity. Tests used synthetic tables. A separate concurrent test run emitted scikit-learn warnings about propagation of parallel settings. The standalone run passed without those warnings.
- The dependency scanner reported no known vulnerabilities in the packages it checked. It skipped the local editable package and could not match the CUDA build of PyTorch to PyPI. No complete security assurance follows from this scan.
- All CLI commands were exercised. The final reference comparison suite took 164.88 seconds with fresh study fits after the reference, compact and sensitivity commands, then 5.10 seconds with cached fits. The implementation fingerprint recorded by the final CLI was `a56a225a60ed08b7739f8a9ec8b38ac0fea084840d57952461501b83a8622ad2`.
- Release checks compared 20 rotations × five layouts × three profiles. Each calibration-only fit was serialized, decoded, evaluated separately and compared with the corresponding study metrics. Standalone requests verified both alert decisions and abstention.
- The old source distribution picked up private research files ignored only by local Git settings. The source build now uses an explicit list of public inputs. Keep old archives private. Do not infer the contents of a distribution from Git status alone.
- No independent evaluation, external publication, submission or repository push was performed.
