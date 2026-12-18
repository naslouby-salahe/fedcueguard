# FedCueGuard research handoff

Updated 18 December 2026. Start with [the latest methods and evidence](docs/CONSISTENCY.md), the [complete table](results/scorecard.csv) and [per-fit records](results/followup/).

## Assignment for the next agent

Investigate and improve all four weaknesses below. Be creative. Try competing explanations, build an inexpensive way to falsify each one and carry the best candidates into a fresh evaluation. Aim for a repeatable advantage over strong traffic-only controls and high DIAD ARP coverage on every recipient. Rerun affected experiments, report failures alongside gains, update the documentation and verify reproducibility before promoting a detector.

## Findings to carry forward

- In the compact development protocol, averaging five detector scores and accumulating within each program reached **94.05% and 94.03%** coverage across two layout blocks. Worst benign FPR was 4.69% and 3.91%. The host method led on MIPS, MIPSel and x86. Both blocks reuse the same 15 split and recipient pairs.
- Against traffic ranked to the donor's positive count, strict coverage improved by 0.77 and 0.74 percentage points. The paired records were 14 wins, one tie, zero losses and 13 wins, one tie, one loss. Mean FPR increased slightly. Ranking at matched FPR also improved. The count itself carries host information.
- On the original DIAD recipients, the five-model supervised consensus achieved **91.02% ARP coverage**, minimum 80.25%, and 87.79% overall coverage. Worst FPR was 4.76%. The model failed catastrophically on the file endings with 100% benign FPR. Preserve this result.
- All six checked DIAD flow files contain backward timestamp jumps and every row says `NeedManualLabel`. Treat file categories as recording labels. Sorting by timestamp and holding complete files out of fitting yielded **92.07% ARP coverage**, minimum 89.44%, worst FPR 3.84% at 128 flows. At 16 flows coverage was 75.23% and worst FPR 6.64%.
- The five-detector replay matched all 3,650,520 decisions across 870 bundles. The donor bundle averages about 11.3 kB. This is an offline prototype. The production defaults and original sealed evidence remain unchanged.
- [Earlier studies](docs/FRONTIER.md) cover early-only TON resets, noisy aggregation, GOTHAM and UNSW. At TON delay 25, host coverage was 82.37% versus 82.32% for matched traffic and 82.38% for shuffled supervision. Guarded host groups also trailed traffic in the high-noise study. Preserve these counterexamples.

## Four open problems

### 1. Host contribution beyond traffic

Investigate the MIPSel seed 42 loss and the role of class proportions. Train a traffic prediction of host novelty on source folds and let the host teacher vote only on the residual. Try a second approach that exchanges disagreements between independent host views. Compare against above-mean, two-means, fixed quantiles, count-matched, shuffled and equally resourced traffic ensembles. Give all methods identical inference information. Report paired differences, wins, ties, losses, alert costs and architecture-level uncertainty. Cluster repeated layouts by the underlying split. Recheck TON and noisy controls before claiming broad superiority.

### 2. DIAD robustness on brief and mixed attacks

Try a fast and slow evidence accumulator that can reset on a network-only change point. Compare with fixed horizons of 16, 64 and 128 flows at equal elapsed time and equal benign exposure. Test completion-time order after verifying duration units. Measure time to first alert and false alerts per hour. Score attack onset inside mixed streams and identify synthetic mixtures explicitly. Separate recon and other attacks still deserve attention. Check whether paired packet captures can support independently verified ARP intervals before using them as ground truth.

### 3. Independent confirmation

The same two ARP recordings recur across eight pairings. These studies have now been examined. Freeze the next model, selection rule, thresholds, data manifests and metrics before scoring a genuinely new capture or site. Keep a record of exclusions and data overlap. The [UNSW counters](docs/FRONTIER.md) are a useful alternate sensor with different features and endpoints. Seek fresh paired host and traffic data for the host claim. The original sealed generator remains unavailable. Keep the existing [sealed replay](docs/FOLLOWUP.md) distinct.

### 4. Deployment parity and cost

Try distilling the five models into one quantized student using only source predictions. Compare against a budget-matched single traffic model. Replay actual encoded bytes on the target device and measure memory, latency, energy, training uploads, resets and missing-window behavior. Test constant-memory streaming across packet boundaries. For DIAD, compare a compact source summary against the pooled boosted teacher. Preserve the extra source label and data access assumptions in every comparison.

## Working procedure

Use the [reproduction commands](docs/CONSISTENCY.md#reproduction). Local raw data are linked under `data/shared`. Keep raw files, cached predictions and fitted artifacts out of Git. Use `outputs/` for reruns and compare them with the published records before replacing evidence. Regenerate the HTML and CSV from published JSON. Run `make check` and `make build`, inspect the staged diff, and commit and push verified changes when authorized.

The scorecard's strong rating requires mean coverage of at least 80% and mean and reported worst benign FPR at most 5%. Also show minimum coverage and every recipient separately. Publish the cost of longer observation windows and any change in supervision. A new model should pass a predeclared test on untouched data before a confirmation claim.
