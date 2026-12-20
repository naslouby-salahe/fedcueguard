# Why disagreement weighting can help or fail

20 December 2026 · [Transfer tests](TRANSFER_AUDIT.md) · [Implementation](../src/fedcueguard/learning/residual.py)

The source partitions paired programs into two proxy groups. A traffic model trained on other folds estimates how easy it is to reproduce that partition. Increasing the weight of disagreement gives more influence to examples the traffic model would otherwise overlook. A wrong group assignment can also be hard to predict. The rule has no way to identify the cause of the error from its magnitude alone.

## Weight and influence

Let g be a binary proxy, p the held-out traffic score in [0,1], and w = f + (g − p)². The source fits balanced logistic regression to means of signed log traffic and positive-feature indicators using four stratified folds and training-fold normalization. If either group is too small, it uses the site's group fraction. This fallback uses all group memberships and has no fold independence.

For positive f, f ≤ w ≤ 1 + f. Within a class of n programs the largest possible normalized coefficient is (1 + f)/(1 + nf). This follows by putting every other weight at f. The effective sample size (Σw)²/Σw² is at least nf/(1 + f), since Σw² ≤ (1 + f)Σw. This is a bound on concentration, not on the number of statistically independent executions. The released f = 0.1 bounds the ratio of two raw weights at 11. A 0.25 cap lowers this to 2.5.

For intuition only, suppose p actually equals Pr(g = 1 | traffic). The conditional expected weight is f + p(1 − p). The positive share after weighting is

    q = p[f + (1 − p)²] / [f + p(1 − p)]
    q − p = p(1 − p)(1 − 2p) / [f + p(1 − p)]

This follows by summing the two possible weighted masses. At f = 0 and 0 < p < 1, q = 1 − p. Even a positive floor can reverse the majority when p(1 − p) > f. This calculation concerns weighted examples before separate class normalization. The balanced classifier is not necessarily a calibrated posterior. The released histogram is not an estimator of q. No monotonic coverage improvement follows.

## Pooling and communication

For each shared cell, a positive program contributes the fraction of its windows in that cell. A negative program contributes an indicator of ever visiting it. The [local calculation](../src/fedcueguard/learning/adaptive_ferns.py) divides each weighted sum by the corresponding class mass. If site s has class mass Mₛ and local mean Hₛ, the server computes Σ MₛHₛ / Σ Mₛ. Substitution cancels each nonzero local denominator. This equals the pooled weighted mean for fixed local assignments, features and layout before wire rounding, provided positive denominators exceed numerical floors. Zero mass contributes nothing. Equal site averaging generally differs.

For smoothed evidence log((A + λ)/(B + λ)) with λ > 0 and nonnegative entries, changing A and B changes the evidence by at most (|ΔA| + |ΔB|)/λ by the mean-value theorem. This covers fixed cells and fixed smoothing. It says nothing about retraining, layout changes, threshold movement or flags close to a threshold.

For S sites and C shared cells there are two local arrays per site plus two mass scalars. Dense communication grows as O(SC), independent of execution count for a fixed layout and fixed precision. The [wire implementation](../src/fedcueguard/protocol/weighted.py) adds the mass pair to the encoded summary. Actual bytes vary with occupancy and encoding. Counting only the summary omits masks and donor exchange. Local histogram accumulation takes one cell update per window per fern plus normalization. Cross-fitting adds the cost of four local logistic fits when supported. The recipient carries a running score sum and count alongside the detector. Aggregates and masses may reveal group information. There is no formal privacy guarantee.

## Floor and power checks

[2,820 fits](../results/followup/weight_study.json) cover 47 settings across 15 rotations and layouts 5, 10, 15 and 20. This is a sensitivity study on reused programs. ESS is the mean within-source fraction over all programs, before separate class normalization. All 30 released-rule payload hashes for layouts 5 and 10 matched the earlier mechanism records.

| Rule | Coverage % | Mean FPR % | Worst FPR % | ESS % |
|---|---:|---:|---:|---:|
| Uniform donor | 94.48 | 1.15 | 3.94 | 100.00 |
| Squared, no floor | 42.42 | 0.09 | 0.82 | 5.32 |
| Squared, 0.01 | 79.60 | 0.11 | 1.69 | 13.60 |
| Squared, 0.05 | 95.03 | 0.52 | 1.72 | 46.02 |
| Squared, 0.10 | 95.095 | 0.915 | 3.13 | 66.97 |
| Linear, 0.10 | 95.18 | 0.90 | 2.56 | 63.42 |
| Squared, 0.30 | 94.84 | 0.99 | 3.91 | 89.80 |

The 0.05 floor merits reporting as a low-alert sensitivity point. Its lower effective sample fraction makes it a poor automatic replacement. Linear weighting led these four layouts, while the [broader layout check](SUBMISSION.md#what-drives-the-gain) found a different FPR ordering. A low FPR alone can indicate an almost silent detector.

## Proxy corruption

The first sweep flips proxy membership after donor selection and refits traffic probabilities. At nominal 10% corruption, 9.87% of memberships disagreed with truth on average and accounted for 31.38% of raw weight. Coverage fell to 32.35%. At 40% flips even uniform weighting fell to 35.74%. Substituting an untouched local host grouping after disagreement can help in this artificial case. It assumes a separate reliable view.

The [replication](../results/followup/proxy_guard.json) uses three new masks per rotation on layout 5. Independent flips use nested random draws. Clustered flips select a contiguous block in circular traffic-cue rank order. There are 15 clean fits per method and 45 per stressed cell. The [guard](validation/proxy_guard.py) uses uniform donor masses at a site when mean squared out-of-fold disagreement exceeds 0.05 or proxy positive share falls below 0.20. Otherwise it uses the released rule. The [cap](validation/weight_study.py) limits each weight to 0.25. Both operate before pooling and require no test labels. Thresholds are exploratory.

| Coverage % | Residual | Cap | Guard | Uniform |
|---|---:|---:|---:|---:|
| Clean | 95.10 | 94.71 | 94.36 | 94.38 |
| Independent 5% | 83.18 | 94.44 | 93.95 | 94.04 |
| Independent 10% | 27.96 | 94.31 | 94.04 | 94.04 |
| Independent 20% | 0.03 | 92.39 | 93.94 | 93.94 |
| Clustered 5% | 82.73 | 94.31 | 93.98 | 94.00 |
| Clustered 10% | 64.01 | 94.16 | 94.11 | 93.98 |
| Clustered 20% | 39.86 | 89.18 | 92.63 | 92.63 |

All rows in this replication stayed below 5% worst benign-run alerts. Clean FPR rose from 0.93% to 1.08% with the cap and 1.24% with the guard. The cap is a useful moderate-noise candidate. Uniform weighting remains a strong fallback under severe uncertainty. The [matched-count experiment](TRANSFER_AUDIT.md#matched-source-counts) also implicates scarce source positives. The guard frequently reproduces that fallback and has no demonstrated independent advantage over it. These experiments model synthetic membership errors, not malicious clients or arbitrary sensor failures.

## Guarded residual voting

The [guarded profile](FINAL_PHASE.md) uses the original cross-fitted probabilities. For each source, compute the positive residual-mass weighted average of p minus its negative residual-mass weighted average. Vote zero for missing mass or a nonpositive gap, two for a gap strictly above one half, and one otherwise. The decision uses a strict majority of twos and no zero. Every site uses the same decision. Otherwise use the original proxy classes. If one site has a positive minority with one to four members and another has a positive majority, cap the positive mass of each source at the fold count as detailed in the [transfer study](FINAL_TRANSFER.md). All remaining cases retain count pooling. An exactly constant probability vector vetoes weighting before subtraction. Unequal sums can otherwise turn the same constant into a tiny positive gap and accidentally allow a majority of other sources to override a missing cross-fit.

Each source can send one vote byte (including two support flags) and receive one decision byte before uploading its usual summary. The simulator accounts for this traffic and computes the vote locally in memory. No individual probabilities need cross the boundary. Votes still reveal information and one faulty voter can force fallback. There is no Byzantine or privacy guarantee.

Writing class mass as w and expectation within class as E, the weighted mean score equals E[p] + Cov(w,p)/E[w]. For binary positives, w decreases with p, making the covariance nonpositive. For negatives it increases, making the covariance nonnegative. This follows by taking half the expected product of the two differences for independent copies. Thus residual weighting can only shrink the within-site score gap on these fixed predictions. A reversal means the weighted classes contradict their traffic ordering. The majority threshold is a design heuristic. A positive gap offers no proof of transfer, correct labels or stable calibration.
