# FedCueGuard

**Reliability-Aware Federated Cross-Modal Supervision for Network-Only Malware Detection under Permanent Observation Asymmetry**

[Full research design](docs/FINAL_RESEARCH_DESIGN.md) · [Experimental results](docs/FINAL_RESEARCH_DESIGN.md#73-main-measurements) · [Citation](CITATION.cff) · [MIT license](LICENSE)

FedCueGuard studies how a laboratory can train a malware detector with help from other labs when the device running the detector will **only ever see network traffic**. Peers contribute small summaries of how host behavior relates to traffic. The training lab checks that those summaries are useful on its own records before using them to supervise a local model.

> **Research status**
>
> This repository contains the research specification, the reference forest method with its progressive certificate, the compact detector, and the controlled comparison studies, all runnable on the development data through the command line. Every study reuses cached results, and every saved development number that the commands cover was reproduced to within 5e-7 percentage points. No result here is a confirmation: the data are one development corpus whose programs recur across seeds. The repository includes aggregate research results. Training data and model weights are excluded.

## The research question

A lab can record system calls while a program runs. A network sensor deployed elsewhere may never have access to the host. Can the sensor benefit from those system calls without requiring the labs to exchange raw telemetry or entire detectors?

Consider a training lab whose own data make it difficult to distinguish two groups of programs. Another lab may see a clearer relationship between system calls and network behavior. FedCueGuard lets the training lab apply that relationship to **its own** host records, then train a model that needs only traffic at inference.

## How it works

```mermaid
flowchart TD
    A["Peer A · paired host and traffic records"] --> C["Check pairing at each peer"]
    B["Peer B · paired host and traffic records"] --> C
    C -->|Eligible summaries| D["Provider · reconstruct local training groups"]
    D --> E{"Do groups align with local traffic?"}
    E -->|Yes| F["Combine group assignments and traffic scores"]
    C -->|No eligible peer| G["Use local traffic ranks"]
    E -->|No| G
    F --> H["Fit one network model at the provider"]
    G --> H
    H --> I["Recipient · calibrate with known benign traffic"]
    I --> J["Score each network window locally"]
```

1. **Check each sender.** Each peer tests the association between syscall presence and a traffic cue derived from SYN activity. A peer whose records fail the check sends only its status.
2. **Recover the training groups.** The provider receives the most significant bits of the eligible summaries first. A directed graph test determines when further bits cannot change the grouping of its local runs.
3. **Check the provider.** The provider tests the grouping against its own traffic. If no peer qualifies or this check fails, training falls back to local traffic ranks.
4. **Train and deploy.** The reference learner fits 16 randomized trees. The recipient calibrates a threshold using distinct known-benign executions. Each inference uses one window with 39 network features.

The certificate concerns agreement with the training groups obtained from the complete 24-bit summaries. It does not certify malware labels, detection accuracy, privacy, or a deployment false-alert rate.

## Running what exists

The development source tables are not distributed here. Place them in `data/raw/cic_ynu_iotmal_2026/`; their names and SHA-256 digests are listed in [configs/study.yaml](configs/study.yaml).

```bash
make setup
uv run fedcueguard prepare
uv run fedcueguard evaluate
uv run fedcueguard results
```

`prepare` writes hash-checked tables once. Every other command verifies them, reuses earlier results and writes a report under `outputs/`. `doctor` checks the data and the CUDA device. `make check` runs every quality gate; the suite runs in parallel.

| Command | What it produces | Design section |
|---|---|---|
| `splits`, `screen` | Group-disjoint rotations and the sender check | §2.2, §3.1 |
| `teach`, `evaluate` | Training targets and the reference forests with five comparison methods | §3, §7 |
| `exchange` | Progressive and fixed-precision message sizes and the certificate | §4, §5 |
| `compact` | The compact detector and its grouping and accounting variants | §13.3, §13.5 |
| `release`, `predict` | A bound, serialized detector and standalone inference with abstention | §9, §13.4 |
| `forests`, `budget` | Compact and unrestricted forest comparisons and encoded sizes | §13.5 |
| `federated` | Network FedAvg, exact ridge, personalization and privileged distillation | §13.5 |
| `attribution` | Paired contrasts that separate architecture from supervision | §13.5 |
| `faults`, `guards` | Source-wide and pairing faults and the guard ablations | §8, §13.5 |
| `uncertainty` | Conditional bootstrap over component weights | §7.5 |
| `subsets`, `enrichment` | Source-subset and training-mix studies | §13.6 |
| `costs` | Bytes, memory and timing measurements | §10.1, §13.4 |
| `results` | Runs every study and writes the CSV tables under `results/` | §13.8 |

`results` writes `rotation_metrics.csv`, `variant_means.csv`, `contrasts.csv`, `uncertainty_intervals.csv` and `costs.csv` under `results/`. `development_comparisons.csv` there is the earlier saved evidence and is never overwritten.

## Development results

The study used the development portion of [CIC-YNU-IoTMal 2026](https://www.unb.ca/cic/datasets/ynu-iot-2026.html). Processor architectures simulated separate labs. Five development seeds produced 15 supported recipient rotations and 45 individual provider fits.

The primary measure is **malicious-window coverage at a matched 5% benign-run alert rate**. For each malicious execution, measure the fraction of its windows flagged and then average over executions. A benign execution counts as alerted if any retained window triggers. The matched threshold is a retrospective comparison of rankings.

| Training method | All supported provider fits | ARM as training provider |
|---|---:|---:|
| Local traffic ranks | 86.23% | 81.59% |
| Same learner with local host statistics | 86.77% | 79.05% |
| Largest external peer only | 88.20% | 83.34% |
| **FedCueGuard** | **88.51%** | **84.02%** |
| Unrestricted sharing of 16 trees across three providers | 90.67% | Multiple providers |

ARM was the weakest provider in every supported rotation. The ARM subgroup was selected after reviewing results. FedCueGuard improved coverage by **4.97 percentage points** over the equivalent local host method in that subset, winning 14 of 15 paired comparisons. For other providers the mean gain was 0.13 points. Across all 45 fits the median gain over local host fitting was zero. Adding a second peer improved the mean by 0.31 points. When sharing complete models is feasible, the unrestricted ensemble remains a strong alternative.

### Reliability and communication

| Development observation | Result |
|---|---|
| Clean pairing | Both checks preserved matched coverage at 88.51%. |
| Both peers deliberately mispaired | Coverage rose from 66.00% without the checks to 86.19% with them. Local traffic ranks alone reached 86.23%. |
| Provider deliberately mispaired | Coverage rose from 81.33% to 85.90%. |
| Clean training exchange | Mean simulated payload was 245.73 bytes per provider, including status and feedback. This excludes transport overhead and delivery of the trained model. |
| Practical one-shot alternative | Eight-bit summaries reproduced all observed clean partitions in one round. They have no general guarantee of exact recovery. |

The sender check was added after earlier failures. In the two severe shuffle conditions, the checks recovered to within 0.04 and 0.33 percentage points of local ranks, respectively. Both results fell below that baseline.

On the same clean fits, one-shot 24-bit and 8-bit exchanges averaged 688.27 and 258.76 bytes including status. Progressive transmission saved just **13.02 bytes** on average over 8-bit transmission and required 4.2 rounds versus one. Its maximum was 386 bytes versus 268. The certificate guarantees exact grouping. End-to-end savings remain unmeasured, and the separate model delivery involves a median 1,582,251 bytes.

### Calibration and limits

Using the independent benign calibration panels, the reference model reached **87.54% coverage** with a mean benign-run alert rate of **3.92%**. Fourteen of 45 fits exceeded 5% individually. A stricter threshold reduced that count to one and lowered coverage to 79.19%.

The study used known benign calibration data and a development-informed assumption about SYN activity. Generated benign workloads, repeated use of programs across seeds, and the concentration of positive examples in one family limit generalization. ARM as a **recipient** lacked enough calibration groups and was excluded from the supported mean. ARM as a **training provider** is included.

### Compact detector study

The [follow-up study](docs/FINAL_RESEARCH_DESIGN.md#13-compact-detector-and-comparison-study) compares network FedAvg, personalization, privileged distillation, model sharing and a compact detector. Each source uses one screened donor to form training groups. The detector learns how often a traffic pattern occurs in positive windows and how often it appears **at least once** in a negative run.

| Development comparison | Matched coverage | Encoded bytes, median |
|---|---:|---:|
| Compact detector | 90.31% | 2,267 |
| Small shared forest | 88.32% | 2,650 |
| Unrestricted shared forest with one donor per source | 90.74% | 104,030 |

The compact detector had lower AUC and average precision than either forest. Its gains over local host grouping nearly vanished when ARM was removed. In a separate non-ARM simulation with 45 positives among 50 training programs, external guidance improved coverage by 5.69 points and 4.41 points in a repeat. The effect did not persist across all class mixes.

The saved [rotation-level evidence](results/development_comparisons.csv) came from exploratory experiments. The commands above reproduce those rows, and `results` regenerates them as [rotation_metrics.csv](results/rotation_metrics.csv). The scarcity, challenger and bridge experiments were not ported and remain only as saved evidence. Training summaries have no formal privacy guarantee.

## Read the design

| Topic | Design section |
|---|---|
| Roles, allowed information and data splits | [Problem](docs/FINAL_RESEARCH_DESIGN.md#1-problem-roles-and-fixed-decisions) · [Data contract](docs/FINAL_RESEARCH_DESIGN.md#2-data-pairing-and-experimental-units) |
| Mathematical learning rule and message format | [Training target](docs/FINAL_RESEARCH_DESIGN.md#3-from-private-panels-to-a-training-target) · [Wire protocol](docs/FINAL_RESEARCH_DESIGN.md#4-wire-protocol-and-exact-reference) |
| Stopping proof and comparison with earlier methods | [Directed certificate](docs/FINAL_RESEARCH_DESIGN.md#5-directed-certificate-for-the-trimmed-largest-gap) · [Scientific novelty](docs/FINAL_RESEARCH_DESIGN.md#6-scientific-novelty-and-claims) |
| Evaluation and trade-offs | [Results](docs/FINAL_RESEARCH_DESIGN.md#73-main-measurements) · [Pairing faults](docs/FINAL_RESEARCH_DESIGN.md#8-pairing-faults-and-ablations) · [Calibration](docs/FINAL_RESEARCH_DESIGN.md#9-calibration-and-deployment-policy) |
| Implementation and verification | [Roadmap](docs/FINAL_RESEARCH_DESIGN.md#11-implementation-roadmap-and-research-decision) · [Evidence map](docs/FINAL_RESEARCH_DESIGN.md#12-reproduction-and-evidence-map) |

Section 2 specifies the source tables, all 39 network columns and 167 syscall coordinates, preprocessing, window sampling and split algorithm. Section 12 provides checks for independent implementations, including all 20 split digests.

## Implementation roadmap

- Implemented: the feature schema, pairing checks, group-disjoint splits, the full-precision reference, the progressive certificate, the compact detector with release and standalone inference, the comparison, fault, uncertainty, subset, training-mix and cost studies.
- Open: evaluate on independently collected telemetry, measure end-to-end communication and inference latency on the intended hardware, predeclare and test the class-mix hypothesis without tuning it on the evaluation sites, and analyze privacy.

## Citation

If you use this design or its exploratory findings, cite the repository and include the commit you consulted. Machine-readable metadata is available in [CITATION.cff](CITATION.cff).

```bibtex
@misc{naslouby2026fedcueguard,
  author = {Naslouby, Salaheddine},
  title  = {{FedCueGuard} --- Reliability-Aware Federated Cross-Modal Supervision for Network-Only Malware Detection under Permanent Observation Asymmetry},
  year   = {2026},
  url    = {https://github.com/naslouby-salahe/fedcueguard},
  note   = {Research design}
}
```

## Author and license

[Salaheddine Naslouby](https://orcid.org/0009-0002-7295-7816) · [GitHub](https://github.com/naslouby-salahe)

The original work in this repository is licensed under the [MIT License](LICENSE). Referenced datasets and third-party publications retain their own terms.
