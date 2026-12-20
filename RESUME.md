# FedCueGuard research handoff

Start with the [final transfer study](docs/FINAL_TRANSFER.md), [replay audit](results/transfer/transfer_audit.json) and [matched neural results](results/transfer/matched.csv). The historical release study describes the default before the sparse-source correction. New program releases use `guarded-residual`. The [earlier review](docs/FINAL_PHASE.md) records the prior opt-in decision and remains the nested study reference.

20 December 2026

## Submission status

Read the [novelty review](docs/NOVELTY.md) and [submission evidence](docs/SUBMISSION.md) first. Focus the manuscript on disagreement weighting and compact inference for paired program executions. The independent Feng study failed on eight devices. The true source-label residual control reached 95.13% versus 95.12% for proxy supervision. The older `oracle_size` arm uses counts, not malware labels.

The [recovery filter](docs/SUBMISSION.md#alert-recovery) offers a lower-alert mode and an explicit fast path. The fast setting detected 317/320 initial short bursts and 152/224 on later slices. Report both. Cortex-M0 and Cortex-M4 predictions matched under emulation. The [paired recovery study](docs/TRANSFER_AUDIT.md#continuous-recovery) retained 317/320 and reached 154/224 with fewer post-attack alerts. Keep the duration trade-off visible.

The [new comparisons](docs/TRANSFER_AUDIT.md) favor a compactness claim. The larger forest led coverage. [Residual stress tests](docs/WEIGHTING.md) show clean proxy dependence. Treat the cap, guard and paired reset as exploratory options. Keep Feng as a negative study. No additional traffic-only benchmark is needed.

## What to use

Start with the [README](README.md#quick-start) for release and prediction commands. Use `--profile cyclic-int8-v1` for the original per-window default. Keep each detector with its matching manifest and configuration.

- For complete programs, `residual` reached 95.12% coverage at 0.93% benign-run alerts. One detector averaged 2,244 bytes and trailed five by 0.05 percentage points. It uses host supervision only during training.
- The traffic-only student `traffic-soft` reached 94.02% at 0.88%. Teacher distribution makes training more expensive. The paired loader still requires host tables.
- When boundaries are unreliable, `residual-window` and `traffic-soft-window` use separately calibrated raw scores. Coverage was 86.21% and 80.29% on layout 5. Neither requires accumulated state.
- For synthetic DIAD ARP streams, restart-aware calibration cut mean background alert starts from 7.70 to 0.63 per hour. It caught 295/320 short attacks and 320/320 at each longer horizon. Most suffixes still had alerts. On direct UNSW counters, instantaneous imbalance remained preferable.

## What the evidence supports

The [paired comparison](docs/CONSISTENCY.md#prefix-detectors) repeats layouts on 15 supported development splits. ARM lacks support. The [CLI report](results/followup/prefix_report.json) uses layout 5. The [full study](results/followup/residual_host.json) includes a second block, controls, costs and seeded noise simulations. The [C99 replay](results/followup/deployment.json) measures a host CPU. [Earlier sealed findings](docs/FOLLOWUP.md) remain separate.

The [scorecard](results/scorecard.html) and [CSV](results/scorecard.csv) include related settings and reused data. Inspect worst false alerts and minimum coverage. Mean only indicates missing worst-case evidence. DIAD timing is estimated and attacks were inserted synthetically. The CICIoMT experiment refits on the target dataset and reuses test files. Neither establishes independent transfer.

## Next evaluation

1. Freeze the selected models and thresholds before testing a new paired per-program malware corpus with unseen programs, devices and variable run lengths.
2. Measure alert duration, recovery and new onsets on independently timestamped mixed traffic. Count background starts separately from episodes with any alert.
3. Validate the fallback on independently collected labels and compare an author-verified IDS implementation before claiming superiority to that system.

Use the [reproduction steps](docs/CONSISTENCY.md#reproduction), then run `make check` and `make build`. Never mix archived thresholds with the new profiles.
