# Replaying the December development audit

Run in the project root under Linux with the locked environment. Only the verified development tables are needed. Keep the reference and each sensitivity profile in separate working directories. These commands use a new directory for the additional profiles and print its location. They never write to the original study configuration.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv sync --locked
bin="$PWD/.venv/bin/fedcueguard"
for command in prepare splits screen teach evaluate exchange results sensitivity; do
    "$bin" "$command"
done
audit=$(mktemp -d "$PWD/outputs/profiles.XXXXXX")
echo "$audit"
for name in lean cycles2 smooth6 size10; do
    dir="$audit/$name"
    mkdir -p "$dir/configs" "$dir/data"
    ln -s "$PWD/data/prepared" "$dir/data/prepared"
    cp configs/*.yaml "$dir/configs/"
    (
        cd "$dir"
        case "$name" in
            lean|cycles2) sed -i 's/^  cycles: 3$/  cycles: 2/' configs/study.yaml ;;
        esac
        case "$name" in
            lean|smooth6) sed -i 's/^  smoothing: 0.001$/  smoothing: 0.000001/' configs/study.yaml ;;
        esac
        case "$name" in
            size10) sed -i 's/^  leaves: 17$/  leaves: 10/' configs/study.yaml
                    "$bin" budget ;;
            smooth6) "$bin" compact ;;
            *) for command in compact sensitivity subsets faults enrichment costs; do
                   "$bin" "$command"
               done ;;
        esac
    )
done
```

The reference profile uses the tracked YAMLs. The candidate in the tables is `lean`. The two single-factor controls are `cycles2` and `smooth6`. The near-size comparator is `size10`. Keep the matching full study configuration for decoding a release. Versioned manifests use a digest of the parsed study settings, release context, format and detector digest. Rebuild older manifests from the corresponding source configuration. The binary assumes the same cycle count, cell width and traffic schema as its producer. Compare the `run_started` fingerprints before combining results. These are source and configuration digests, not signed attestations.

## How to reconstruct the paired comparisons

The `sensitivity` command writes `outputs/reports/sensitivity.json` in each working directory. It refits the selected model and two controls on each layout. For a given rotation each estimate has an unweighted observation and a vector of conditional estimates in the same draw order across configurations. All values in the JSON are fractions. The following computes paired effects in percentage points. Use the same shell as above.

```bash
.venv/bin/python - "$audit" <<'PY'
import json
import sys
from pathlib import Path
import numpy as np

report = Path("outputs/reports/sensitivity.json")
profiles = [Path("."), Path(sys.argv[1]) / "lean", Path(sys.argv[1]) / "cycles2"]
data = [json.loads((root / report).read_text()) for root in profiles]
for panel in ("all", "unused"):
    paired = []
    for rows in zip(*(p[panel] for p in data), strict=True):
        for key in ("rotation", "supported", "benign", "positive"):
            assert all(r[key] == rows[0][key] for r in rows)
        if rows[0]["supported"]:
            paired.append([[e["observed"], *e["draws"]] for r in rows for e in r["estimates"]])
    # Within each profile the order is donor exposure, local exposure, donor window.
    values = 100 * np.asarray(paired)
    for a, b in [(3,0),(0,1),(0,2),(3,4),(3,5),(4,1),(6,0),(6,7),(6,8)]:
        diff = values[:,a] - values[:,b]
        observed = diff[:,0]
        draws = diff[:,1:].mean(axis=0)
        print(panel, a, b, len(diff), observed.mean(), np.median(observed),
              (observed > 1e-9).sum(), (observed < -1e-9).sum(),
              np.quantile(draws, [.025, .975]))
PY
```

The two panels use the same frozen models. The second removes the union of all adaptation components from the evaluation rows, leaves calibration alone, then reapplies the original support criterion. Do not average the two panels together. A missing metric remains unavailable. Average within rotation before averaging rotations. Use strict differences beyond the configured tolerance for win counts.

## Additional diagnostics

The adaptation grid is an offline labeled development analysis. For each manifest use `training_sites`, `screen_senders` and `proxy_groups` with the released rule. Score only `SplitRole.ADAPT` and require at least 20 runs of each class. Use all five original layouts. For each prefix of one, two or three whole cycles retain its columns and corresponding contiguous blocks of 64 cells. Decode the per-site float32 histograms, average by site, and replace the negative mass by the indicated convex combination of exposure and negative window frequency. Compute the log ratio after adding the paired smoothing value to both masses. Round to float32 and requantize separately for each prefix. Apply `fit_metrics` with no calibration thresholds. Average matched coverage and pooled-window AUC across layouts within rotation, then across rotations. The byte estimate uses §13.4. The exploratory mixtures were evaluated for accuracy only. The original comparison and all additional settings are in [the grid](../results/adaptation_grid.csv).

The direct lookup check uses packed 39-bit sign patterns as keys. Retain the training union, with no evaluation keys added. Give each site the same weight. For each pattern use mean within-run frequency over positive proxy runs and mean occurrence over negative proxy runs. Round both arrays to float32 for each site and pool in float64. Apply the same smoothing, float32 log evidence and signed eight-bit quantization as the compact method. Give an unseen key score zero. Use the unchanged calibration and test partitions. This is a diagnostic with a simulated shared dictionary. It does not establish a private protocol or a measured packet size.

For the family breakdown, take each layout's strict marginal decisions on the original evaluation runs. Average fractions of windows flagged per run, then pool run appearances by malware family across supported rotations and layouts. Count unique development programs separately. This descriptive weighting differs from the primary equal-rotation estimate.

The supporting CSVs are audit snapshots. `results` refreshes the original five tables. The additional profiles, paired intervals and diagnostics require the separate runs above.
