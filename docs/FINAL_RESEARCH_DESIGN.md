# FedCueGuard — Reliability-Aware Federated Cross-Modal Supervision for Network-Only Malware Detection under Permanent Observation Asymmetry

**Controlling research design · 16 December 2026 · Pre-implementation · Development evidence only**

**Author** · Salaheddine Naslouby · [ORCID](https://orcid.org/0009-0002-7295-7816) · [FedCueGuard repository](https://github.com/naslouby-salahe/fedcueguard)

**FedCueGuard** lets a laboratory train its own malware detector using evidence from peers. Two peers test whether their paired host and network records are informative, then send compressed summaries. The training lab uses those summaries to divide its own host profiles into two groups, checks whether the grouping agrees with its traffic, and fits a network-only regressor. The recipient needs no host measurements, group identifier or connection to the peers for inference.

The strongest observed benefit was for the weakest training provider. When ARM trained the model, the relay raised matched coverage from **79.05% to 84.02%** against the same learner using its own host association, and from **81.59% to 84.02%** against a stronger local traffic rank control. Across all supported providers the corresponding means were 86.77%, 86.23% and **88.51%**. An unrestricted 16-tree ensemble reached **90.67%**. If exchanging detectors is acceptable, that result makes the ensemble an important design alternative.

The scientific question is whether a provider can learn useful supervision from another lab, reproduce the training decision without receiving every coefficient bit, and fall back safely when the linkage between host and network records is unreliable. The evidence for these three capabilities differs. Detection gains depend on the training site. The communication proof guarantees an identical fixed-point grouping. Recovery from pairing errors was measured under controlled disruptions. No experiment establishes generalization to independent organizations.

**Quick navigation** · [Data](#2-data-pairing-and-experimental-units) · [Learning rule](#3-from-private-panels-to-a-training-target) · [Protocol](#4-wire-protocol-and-exact-reference) · [Proof](#5-directed-certificate-for-the-trimmed-largest-gap) · [Novelty](#6-scientific-novelty-and-claims) · [Results](#73-main-measurements) · [Faults](#8-pairing-faults-and-ablations) · [Calibration](#9-calibration-and-deployment-policy) · [Roadmap](#11-implementation-roadmap-and-research-decision) · [Reproduction](#12-reproduction-and-evidence-map)

**Name and scope.** FedCueGuard is the framework. The *cue* is a network statistic available during training. The *guards* are the sender and provider checks on whether paired observations support transfer. The *guarded relay* is the reference protocol that combines these checks with certified reconstruction of the provider’s training groups. The certificate guarantees agreement with the fixed-point grouping, not detection accuracy.

**How to use this specification**

- **Sections 1–5** define the reference algorithm, numerical conventions, proof and claim boundaries. Section 6 compares the method to prior art.
- **Sections 7–10** define evaluation, evidence, failure modes and costs. All original and stress results are exploratory. No independent confirmation protocol has been executed.
- **Sections 11–12** specify the implementation roadmap, checks, reproduction order and evidence files. Numerical defaults reproduce the current PoC. Proposed work is identified separately.
- This document supersedes the 15 December FCR design and its earlier appendices (`research/pocs/fcr_feasibility/FCR_DESIGN_2026-12-15.md`). The paid pair, spectral bidding, shared ridge geometry, earlier label budgets and compact run-risk tree are historical experiments. They are not steps in the guarded relay. The run-risk study (`research/pocs/fcr_feasibility/RUN_RISK.md`) contributed the repeated-alert endpoint. The initial relay (`research/pocs/fcr_feasibility/RELAY.md`) and independent challenge (`research/pocs/fcr_feasibility/RELAY_CHALLENGE.md`) explain why the later checks were added.

## 1. Problem, roles and fixed decisions

### 1.1 Roles and observation boundary

In each experiment, hold out a recipient $r$. The three other sites form the training set of labs $\mathcal S$. Select a provider $j\in\mathcal S$ before training. The two remaining sites $\mathcal P_j=\mathcal S\setminus\{j\}$ are senders. Repeat with each eligible provider. The provider is also the coordinator. No central server needs to see the raw records. The experiments simulate these roles in one process.

| Role | Permitted information | Output | Excluded from its learning interface |
|---|---|---|---|
| Offline data custodian | Development identifiers, architecture, family and paired summaries for grouping | Role assignments, manifests and benchmark truth | No trainable model or feature derived from IDs |
| Sender | Own paired traffic panels and host indicators | Availability byte and, if accepted, moment mask and requested bit planes | Other labs' examples, recipient features, verdicts |
| Provider | Own paired panels, two message streams and fixed settings | One fitted 16-tree network regressor | Source verdicts, peer records, recipient test data |
| Recipient calibration | Fixed regressor and distinct known-benign traffic panels | Scalar alert threshold | Host signals, positive validation labels, test data |
| Recipient inference | A network feature vector, frozen regressor and threshold | One score and one binary alert | Host, time order, execution identity, peer connectivity |
| Evaluator | Held-out network panels and truth after fitting | Group-aware metrics and paired comparisons | Any feedback into the fit or calibration of that run |

A sender and the provider must each be able to pair a host profile with network observations from the same local execution. The recipient has a permanent network-only observation boundary. There is no required identity match across institutions. A common syscall vocabulary at training sites and a common traffic schema at all sites are necessary. An unavailable measurement is not evidence that a syscall was absent. A production adapter must distinguish those cases.

This is federated transfer of a training statistic followed by local learning. No global forest is averaged in the reference method. The information restriction is a study scenario, not a law of the dataset. A pooled process could simulate this protocol. There is no claim that distributed access is intrinsically more informative than centralized access.

### 1.2 Reference choices and alternatives

| Decision | Reference for reproduction | Alternative and interpretation |
|---|---|---|
| Sender count | Two external peers, excluding the provider | Largest other peer for a lower-cost comparison |
| Supervision | No purchased training verdicts. Use a positively oriented SYN cue and host co-occurrence | True verdicts only in explicitly supervised diagnostics |
| Screening | Each sender tests its own pairing, then provider tests the one retained partition | Always accept, sender only, provider only and local ranks are controls |
| Precision | Signed 24-bit teacher, progressive planes, first check after four planes, directed trim certificate | Fixed eight bits for a one-message experimental alternative. No universal identity guarantee |
| Training target | Sum of two standardized fields, or traffic midranks on fallback | Hard group alone and within-group rank ordering remain ablations |
| Ranker | One provider's 16-tree ExtraTrees regressor | 6/5/5 trees from three sites only when model sharing is possible |
| Primary ranking endpoint | Mean positive-run window coverage at 5% negative-run any-hit probability | Any-hit recall and ordinary window metrics answer different questions |
| Operational threshold | Marginal order statistic, strict exceedance | A stricter per-fit tail bound is a separate operating point. Choose before evaluation |
| Evidence status | Development rotations, group-disjoint within a rotation | Fresh independent collection needed for external claims |

The label budget counts zero malware adjudications for source training. The method uses development-informed cue semantics and known benign calibration executions. It is not a label-free deployment. The external sender contributes no detector, and the recipient receives no host summaries. The evaluation harness has truth to build comparisons. The standalone learning interfaces do not require it.

## 2. Data, pairing and experimental units

### 2.1 Development data contract

Use the locally acquired CIC-YNU-IoTMal 2026 development cache. [The collection description](https://www.unb.ca/cic/datasets/ynu-iot-2026.html) and local feasibility record (`research/feasibility/datasets/data_audit.md`) give the acquisition context. Preserve the access terms. The following checks identify the local development inputs without redistributing telemetry.

| File under research/feasibility/datasets/raw/cic_ynu_iotmal_2026 | SHA-256 |
|---|---|
| dev_per_binary.npz | 7a911cc7a8b2fe8eaa05af0ade045aa3ae6f88898500e428df04e5542099dadf |
| dev_windows16.npz | 8b30aa8947da2e06a1f6963abd9b88b0c836e5ef9e6e5751d5cecd60714d68bd |

The development binary cache contains 12,816 records before representative selection, including 6,998 Benign and 5,560 Mirai, with 258 in the other retained families. The benchmark labels a retained non-Benign program as positive. This is an execution-level label, not a malicious-packet annotation. The imbalance among positive families and the generated benign workload are major restrictions on interpretation. The loader (`research/pocs/common/cic.py`) checks the development hash suffix restriction. Do not reconstruct this slice by opening reserved examples.

For run $i$ in site $s$, store an ordered schema and an **unordered** panel $X_{si}=(x_{si1},\ldots,x_{si m_{si}})$ with $1\le m_{si}\le16$ and $x_{si\ell}\in\mathbb R^{39}$. One binary indicator vector $h_{si}\in\{0,1\}^{167}$ records positive syscall counts in the shared name order. The cached binary hash identifies the program, architecture assigns the site, and the window owner array maps windows to binary rows. Preserve the stable within-owner order for replay, even though the method uses no temporal model. Pairing is local. Do not join across sites by filename, row position or cache order alone.

Raw windows use the first 39 network names in cache order. The actual ordered names are shown below. The SYN column has zero-based index 5. Use the stored values unchanged for forest splits. The suffix in a column name describes the extractor's feature. The cue averages that column over the retained windows of a run.

~~~text
00  Header_Length_mean
01  Protocol Type_mean
02  Time_To_Live_mean
03  Rate_mean
04  fin_flag_number_mean
05  syn_flag_number_mean
06  rst_flag_number_mean
07  psh_flag_number_mean
08  ack_flag_number_mean
09  ece_flag_number_mean
10  cwr_flag_number_mean
11  ack_count_mean
12  syn_count_mean
13  fin_count_mean
14  rst_count_mean
15  HTTP_mean
16  HTTPS_mean
17  DNS_mean
18  Telnet_mean
19  SMTP_mean
20  SSH_mean
21  IRC_mean
22  TCP_mean
23  UDP_mean
24  DHCP_mean
25  ARP_mean
26  ICMP_mean
27  IGMP_mean
28  IPv_mean
29  LLC_mean
30  Tot sum_mean
31  Min_mean
32  Max_mean
33  AVG_mean
34  Std_mean
35  Tot size_mean
36  IAT_mean
37  Number_mean
38  Variance_mean
~~~

An implementation must validate the entire schema, including units, extractor version, name order and presence semantics. Width checks in the PoC are weaker. The schema hash should accompany exported models. If the shared host schema cannot be established, declare the host path unavailable and record a separate traffic-only fit. Do not fill unknown host columns with zeros.

### 2.2 Exact partition procedure

1. Build groups once within the development cache using the component builder (`research/pocs/common/cic.py`). Concatenate signed-log traffic summaries and signed-log syscall counts, with transform $\operatorname{sign}(v)\log(1+|v|)$. Normalize each row by its Euclidean norm plus $10^{-12}$, cast to float32 and connect rows whose dot product is at least 0.99. Use transitive connected components. The cache has 2,429 components. Group membership uses privileged data offline to prevent leakage. It is unavailable at inference.
2. For each seed 41 through 45 and target in the order arm, mips, mipsel, x86, initialize NumPy default_rng with that seed. Visit programs in ascending identifier order, preserving component first-occurrence order. Draw one uniform variate for every group before making source-site choices. Follow probe.split (`research/pocs/fcr_feasibility/probe.py`) exactly.
3. For $U<.50$, choose uniformly among sorted eligible nonrecipient sites represented in the group. For $.50\le U<.65$ assign recipient adaptation, for $.65\le U<.80$ assign recipient benign calibration, and otherwise recipient test. Discard incompatible assignments. Calibration candidates must be independently known benign. Do not resample a missing role. The adaptation rows are reserved and unused.
4. Within the selected role retain the program with the lexicographically smallest SHA-256 hexadecimal digest of the UTF-8 string formed by seed, role and identifier joined by literal colon characters. A source role is its architecture name. Retain every cached window of that program. Sort selected rows by identifier within roles. Assert one occurrence of each retained component across all roles. Hash the JSON mapping from role to ordered identifiers with sorted keys and the default Python JSON separators for the manifest.
5. Sort the three training names lexicographically. Treat each once as provider with the other two as peers. Compare methods using the identical manifest, training rows, seed, estimator budget and calibration groups. Preserve the unsupported rows for description. Different seeds and held architectures can reuse underlying programs.

For the supported descriptive mean, require at least 20 distinct calibration groups and at least 20 test groups **in each class**. The support rule was inherited from the earlier PoC. It is not a general statistical power calculation. Each entry below gives calibration count / benign test count / positive test count.

| Recipient | 41 | 42 | 43 | 44 | 45 |
| --- | --- | --- | --- | --- | --- |
| ARM | 12 / 18 / 89 | 13 / 11 / 76 | 10 / 11 / 84 | 11 / 18 / 72 | 9 / 20 / 64 |
| MIPS | 90 / 119 / 49 | 92 / 125 / 50 | 72 / 133 / 47 | 92 / 118 / 51 | 86 / 123 / 30 |
| MIPSel | 87 / 116 / 43 | 92 / 120 / 43 | 84 / 128 / 50 | 104 / 132 / 43 | 90 / 117 / 27 |
| x86 | 105 / 112 / 52 | 92 / 139 / 60 | 101 / 127 / 53 | 94 / 125 / 53 | 110 / 122 / 37 |

### 2.3 Seed and arithmetic contract

Use zero-based target index $a$ in the fixed order above and zero-based lab position $s$ in the sorted training list. Let $b$ be the rotation seed. Use a fresh default_rng for each listed permutation stream. The following seeds reproduce the code, not a claim of independent institutional replications.

| Operation | Seed or ordered seed vector |
|---|---|
| Component allocation | $b$ |
| Sender permutation stream | $[b,a,s,822]$ |
| Provider permutation stream | $[b,a,j,500]$, where $j$ is provider position |
| Forest random state | $100b+3a+j$ |
| Pairing disruption, replicate $k=0,1,2$ | $[b,a,s,661,k]$ |
| Common conditional group weights | 9317, reset to the same component-indexed stream per fit |

Use float64 for cues, tests and model inputs, signed int64 for certificate sums and row differences, and explicit binary serialization for the wire. Let $Z(v)=(v-\bar v)/\max(\sqrt{\sum_i(v_i-\bar v)^2/n},10^{-14})$. Use population normalization. A constant vector standardizes to zero. Numerical tie tolerances apply to the Monte Carlo comparisons only. The integer certificate uses strict comparisons without an epsilon.

## 3. From private panels to a training target

### 3.1 Local field and sender reliability

Define $H_s$ to have rows $h_{si}^\top$ and let $u_s=Z(v_s)$, where $v_{si}=m_{si}^{-1}\sum_\ell x_{si\ell,5}$. This traffic cue is assumed to point toward malware. The assumption can be wrong in another network. The statistic weights each run equally, regardless of panel size.

Each sender constructs a $1000\times n_s$ matrix $U_s$. Row zero is the observed $u_s$. Each of the next 999 rows is an independent random permutation of that same vector, sampled with replacement across permutations. Never permute individual windows. Set

$$Q_t=\left\|\frac{1}{n_s}U_s[t,:]H_s\right\|_2^2,\qquad
p_s=\frac{1}{1000}\sum_{t=0}^{999}\mathbf1\{Q_t\ge Q_0-10^{-12}\}.$$

If at most 25 rows qualify, transmit a positive status byte and prepare the moment stream. Otherwise send the zero status byte and end the sender's participation. No sender examines a provider score or target verdict to decide eligibility. The transmitted real direction before quantization is $w_s=H_s^\top Z(u_s)/n_s$. The implementation standardizes the already standardized cue once again for the moment. This is immaterial for nondegenerate inputs in exact arithmetic. Retain the second call for reproducibility.

Under the null that run-to-profile linkage is exchangeable conditional on each lab's fixed data, the observed-inclusive upper-tail construction is conservative, including ties. Two planned sender tests at .025 give a union bound of .05 on accepting any true null in that pair. No independence between the two tests is required for this bound. This is not a bound on the probability of importing a harmful peer. The tests ask whether there is alignment with a cue. Shared build patterns or a common nuisance can produce genuine alignment.

### 3.2 Peer exclusion and finite-sample leverage

For provider $j$ let $\mathcal A_j$ denote the accepted subset of the two other sites. Give each sender equal weight through its own normalized moment. The provider contributes no term to the incoming projection. Division by the number of senders is unnecessary because a positive common rescaling preserves all gap comparisons. Use the sum of transmitted integers in §4.

The decomposition below explains why exclusion can help. Let $Y$ be binary truth, $\pi_s=\Pr_s(Y=1)$ and $d_s=E_s[h\mid Y=1]-E_s[h\mid Y=0]$. For the population counterpart of the centered moment,

$$\operatorname{Cov}_s(h,u)=
\pi_s(1-\pi_s)d_s\big(E_s[u\mid Y=1]-E_s[u\mid Y=0]\big)
+E_s[\operatorname{Cov}_s(h,u\mid Y)].$$

This follows by conditioning the covariance on $Y$. A provider with few examples of one class can estimate a direction dominated by a within-class traffic subgroup. A different lab may still have a useful between-class signal. Applying the external direction to local host rows avoids directly reusing that provider's nuisance covariance. It does not remove all nuisance dependence. The provider still uses its own cue to check orientation and train. This is a finite-data and distribution-shift hypothesis, not an information gain beyond the network Bayes optimum.

A sufficient deterministic condition illustrates the scope. Suppose the true classes both meet the trim requirement. Suppose every projected positive exceeds every negative and the interclass gap is strictly greater than every admissible adjacent gap within either class. Then the ordered gap rule returns the class labels. It follows by comparison of the feasible cuts. The condition is unobserved when training without labels. For a counterexample let $h$ encode only a binary collector setting independent of $Y$ and let $u$ increase with that setting. Both alignment tests can pass and the partition can be stable while containing no malware information. An unlabeled check cannot rule this out.

### 3.3 Provider membership rule

For a score vector $z$ of length $n\ge2$, let $m=\lceil n/20\rceil$. Stable-sort ascending, using one-based order statistics in the following equation.

$$k^*=\min\arg\max_{m\le k\le n-m}(z_{(k+1)}-z_{(k)}).$$

If the winning gap is strictly positive set $g_i=\mathbf1\{z_i\ge z_{(k^*+1)}\}$. If no admissible positive gap exists, set all $g_i=1/2$. A tie in positive gap size uses the earliest position. Equal projected values never split. The reference input is $z=H_j\sum_{s\in\mathcal A_j}W_s$ for the fixed-point vectors in §4. The accelerated decoder may return the same membership without fully reconstructing $z$.

If no peers pass, skip the projection. Otherwise, after establishing one grouping, build $U_j$ as for a sender using the provider permutation stream. Compute

$$D_t=U_j[t,:]Z(g),\qquad
p_j=\frac{1}{1000}\sum_{t=0}^{999}\mathbf1\{D_t\ge D_0-10^{-10}\}.$$

Accept when at most 50 rows qualify. The alternative is one-sided because the direction is prespecified. A constant group field makes every comparison tie and is rejected. The candidate tested here is the single sum of accepted peer directions. Choosing the best of multiple partitions using the same provider cue and then quoting this test would change its interpretation. The candidate must be constructed without using that cue. Receiver validity additionally assumes conditional exchangeability given the external selection and the provider host rows. The sender and receiver bounds are separate. They do not define a combined system error or a false-alert guarantee.

### 3.4 Target, model and score

Let $\operatorname{rank}(u)$ be ascending ranks beginning at one with the mean rank for ties. Choose

$$t_j=
\begin{cases}
Z(g)+Z(u_j), & |\mathcal A_j|>0\ \text{and}\ p_j\le .05,\\
\operatorname{rank}(u_j), & \text{otherwise}.
\end{cases}$$

Standardize $t_j$ once more before regression. A failed screen uses local ranks. Setting the coefficient of $Z(g)$ to zero in the accepted branch instead gives standardized SYN. These two controls differ. With a constant local cue the rank fallback is constant, so the scorer is uninformative. Report that condition. Do not silently buy labels, reverse orientation or select a new cue.

For nonconstant standardized fields $a,b$ with unit empirical norm under $\langle x,y\rangle_n=x^\top y/n$, every unit vector $v$ satisfies $\min(\langle v,a\rangle_n,\langle v,b\rangle_n)\le\|a+b\|_n/2$. The normalized sum attains equality if $a+b\ne0$. This is the angle-bisector justification for the fixed equal weighting. It balances agreement with proxies and gives no predictive-risk guarantee. Exact opposition fails the receiver test.

The local squared-error criterion corresponding to the training weights is

$$\mathcal L_j(f)=\frac1{n_j}\sum_{i=1}^{n_j}\frac1{m_{ji}}\sum_{\ell=1}^{m_{ji}}
\left[f(x_{ji\ell})-Z(t_j)_i\right]^2.$$

Use scikit-learn ExtraTreesRegressor with 16 trees, squared-error splits, max_features set to sqrt, no maximum depth, minimum leaf size 2 windows, default minimum split size 2, no bootstrap and one worker. Pass sample_weight equal to $1/m_{ji}$ for each window and the fixed random state. The factor $1/n_j$ is common to all training weights. The randomized greedy fit does not solve the global minimization over forests. Predict by the arithmetic mean of the 16 tree outputs. The output is a ranking score, not a probability. No post-fit combination with SYN is performed.

## 4. Wire protocol and exact reference

### 4.1 Numerical representation

For binary column $h$ with mean $p$ and a centered cue of empirical norm at most one, $|w_{s,k}|\le\sqrt{p(1-p)}\le1/2$ by Cauchy–Schwarz. Define

$$W_{s,k}=\operatorname{clip}\!\left(\operatorname{roundEven}(2^{24}w_{s,k}),-2^{23},2^{23}-1\right).$$

Use nearest-integer rounding with ties to even. The positive endpoint saturates one integer below $2^{23}$. Thus an unsaturated coordinate has error at most $2^{-25}$ and the positive endpoint can have error $2^{-24}$ in real units, ignoring upstream floating-point error. **Exact means identical to this fixed-point teacher.** It does not mean identical to every continuous projection.

### 4.2 Messages, sizes and ordering

| Stage | Sender to provider | Provider action |
|---|---|---|
| Eligibility | One byte per planned sender. 0 ends participation, 1 continues. | If none continue, select ranks. One active sender is sufficient. |
| Mask | For each active sender transmit the 167 indicators $M_{s,k}=\mathbf1\{W_{s,k}\ne0\}$ in dictionary order, padded to 21 bytes. | Treat masked-out coordinates as exact zero. Count active coefficients for each column. |
| Planes | For each nonzero entry encode $W_{s,k}+2^{23}$ as unsigned 24-bit offset binary. Send the most significant bit of each retained coordinate first, followed by successive planes. | Read all active senders' current planes before updating the common interval. No response is required for the first three planes. |
| Check | First delivery includes four planes. Then one more plane per requested round. | Stop if the certificate succeeds or at plane 24. Count one response byte per active sender at each check before plane 24, including an early stop. |
| Output | No host examples, local score vector or peer forest is transmitted. | Apply the single provider check, choose the training target and fit the forest. |

Within a plane use increasing feature index, pack the first bit in the most significant position of the first byte, and zero-pad the final byte. Each plane has its own byte boundary. The PoC uses NumPy packbits and unpackbits with their default big bit order. Status and masks are separate. The generator models control flow by advancing streams. The one-byte response is accounted for rather than sent through an actual network. Framing, authentication and transport costs are outside the simulation.

For $b$ received planes and prefix integer $P_{s,k}^{(b)}$ of a nonzero coefficient, the signed lower endpoint is $-2^{23}+2^{24-b}P_{s,k}^{(b)}$. Add $2^{24-b}-1$ for the upper endpoint. It is safe to include zero in an intermediate interval even when the mask excludes it. Sum endpoints over accepted senders to give $\ell$ and $u$ in each coordinate. Write $c=\ell+u$ and $r=u-\ell$. Then every possible **doubled** sum $v$ belongs to $c+[-r,r]$. At full resolution $r=0$ and $c=2\sum_sW_s$. Positive doubling preserves all memberships and ties.

With $a$ accepted peers and $q_s$ nonzero coordinates at sender $s$, the modeled number of bytes from both directions, including statuses, for $4\le b\le24$ is

$$B(b)=2+\sum_{s\in\mathcal A_j}\big[21+b\lceil q_s/8\rceil\big]+a\min(b-3,20).$$

With no accepted sender, $B=2$ and there are no plane rounds. At four planes an early stop entails one reply per sender. Full precision has 21 plane rounds and only 20 replies per sender. For example, if 100 and 104 coordinates are active and the stop is at seven planes, the payload is $2+42+7(13+13)+8=234$ bytes over four plane rounds.

### 4.3 End-to-end pseudocode

~~~text
FitProvider(provider j, two peers, ordered schemas, rotation seeds)
    Validate pairing, component ownership, schema, finite observations and panel lengths
    Compute every site's own standardized run cue on that site's records
    At each peer run the sender test and transmit the status
    If neither peer passed, set target to local cue midranks
    Otherwise
        Receive masks and initialize signed lower endpoints
        For b from 1 through 24
            Receive exactly one more plane from each active peer
            Update c and r from the accumulated prefixes
            If b < 4, continue
            If b = 24 or the directed certificate succeeds
                Resolve the grouping with Cut(H_j c)
                Stop requesting planes
                Exit loop
        Evaluate that one grouping with the provider permutation test
        Use the standardized sum on acceptance and local cue midranks otherwise
    Fit the 16-tree network regressor on standardized targets and run-balanced weights
    Return regressor, schema identifier, training provenance and protocol diagnostics

Calibrate(regressor, disjoint benign panels, prespecified policy)
    Score each window and retain each panel maximum
    Set the threshold by the selected order statistic from section 9
    Return a frozen threshold tied to this model and schema

Predict(window)
    Validate one complete 39-column vector in the agreed order
    Compute the mean tree score
    Return score and the indicator that score strictly exceeds the frozen threshold
~~~

The exact sender streams are the reference path. A one-shot eight-plane variant substitutes the midpoint grouping without a certificate. Test it separately with the screens enabled before treating it as a drop-in replacement under damaged linkage. Prior clean agreement does not prove agreement on a new collection.

## 5. Directed certificate for the trimmed largest gap

### Why the original graph was conservative

Let $n$ be the provider run count and $m=\lceil n/20\rceil$. Sort projected scores ascending. The winning gap is the earliest largest adjacent difference after any $k$ with $m\le k\le n-m$. A zero winning gap gives constant half labels. The previous proof ruled out **every** internal rival gap by requiring connectivity on both sides. An isolated extreme row can force more bits even if the only competing split it induces is too small to be admissible.

The new implementation (`research/pocs/fcr_feasibility/trim_certificate.py`) treats each certified comparison as a directed implication and tests the cardinality of the remaining alternatives. It supports the same membership rule and fallback. It does not change the trained objective.

### Lemma and proof

At any message prefix, write the doubled coefficient box as $v=c+\delta$ with $|\delta|\le r$ coordinatewise. Midpoint sorting gives candidate lower block $A$ and upper block $B$. For each $p\in B,n'\in A$ let $e=h_p-h_{n'}$. Require

$$L=\min_e(e^\top c-|e|^\top r)>0.$$

Then every completion preserves the candidate block order, even if observations reorder internally. For any vector $u$, a sufficient condition that its signed projection is strictly smaller than every possible cross-block separation is

$$\min_e\big[(e-u)^\top c-|e-u|^\top r\big]>0.$$

It is exact for this particular strict comparison over the continuous box because the minimum of a linear function is achieved by taking each endpoint against the corresponding sign. The box may contain impossible completions, which is conservative. A cheap sufficient test uses $u^\top c+|u|^\top r<L$. For binary rows the exact expression saves $2\sum_{k:e_k=u_k\ne0}r_k$ relative to independently bounding the two edges for each $e$.

Construct a separate graph on each block.

- On $A$, insert $i\to j$ when the test succeeds for $u=h_j-h_i$. A rival prefix containing $i$ but excluding $j$ would have gap at most $u^\top v$, strictly below the candidate. A competitive lower prefix must therefore contain every outgoing neighbor of every included vertex.
- On $B$, use $u=h_i-h_j$. The same argument applies to an **upper suffix**. It too must be closed under outgoing edges. Reversing the orientation on the upper side is essential.

For a nonempty graph $G$ with $q$ vertices, the largest proper outgoing-closed set, allowing the empty set, has size

$$ M(G)=q-\min_{C\ {\rm source\ SCC}} |C|. $$

Indeed a closed set is a union of strongly connected components. Its nonempty complement is predecessor-closed in the acyclic condensation and must contain a source component. Conversely, dropping just one source component always leaves an outgoing-closed set. Dropping the smallest such component proves equality.

**Stopping rule.** Accept if both $M(G_A)<m$ and $M(G_B)<m$ and the strict separation test holds. Every admissible competing cut must split exactly one candidate block since $A$ precedes $B$ for all completions. If it splits $A$, its lower prefix is proper and must contain at least $m$ runs. If it splits $B$, its upper suffix must do so. Both contradict the respective closure bound. Thus every possible completion has the same winning membership and orientation. This is sufficient, not necessary. A graph-closed set may have no realization as a prefix of any feasible projection. The proof certifies the training partition, not the false-alert rate, malware truth, or minimum possible communication.

**Corollary for the training pipeline.** Fix the private records, peer decisions, coefficient quantization, provider permutation stream and learner seed. If the check stops early, the provider computes the same binary vector as full decoding. Otherwise the fallback to plane 24 computes that vector or the same constant half field by construction. Since the provider test uses only this field and the unchanged local cue, its tail count and its acceptance decision are identical. The regressor receives exactly the same target, examples and weights under either decoding path. With a deterministic implementation in the same numerical environment, the fitted score function is therefore unchanged. This argument would fail if the provider used the partially decoded projection magnitudes as training weights. Only membership may enter the learned field.

### Implementation of the graph check

Use coordinatewise absolute values. For each cross pair store its lower bound. For the cheap within-block comparisons, use the signed midpoint difference and the weighted Hamming distance between binary rows. The cheap test can add all valid directed edges in a dense array. If that graph is inconclusive, inspect both directed orientations of each adjacent pair in midpoint order, checking the cross pairs that the cheap bound could not decide. For entries in $\{-1,0,1\}$, $|e_k-u_k|=|e_k|+|u_k|-2\mathbf1\{e_k=u_k\ne0\}$. This is why shared uncertainty may certify more edges than separate bounds.

~~~text
Certify(H, c, r)
    Form the candidate from Cut(H c)
    If constant or the smallest lower cross-gap bound is nonpositive, return false
    For the lower block and then the upper block
        Build directed edges with the signed cheap test
        Compute strong components and their incoming edges from other components
        If block size minus smallest source-component size is less than m, continue
        Attempt the stronger shared-uncertainty tests on missing adjacent edges
        Recompute components and the largest proper closed-set size
        If that size is at least m, return false
    Return true
~~~

A source strongly connected component (SCC) has no incoming arc from another SCC. A component that fills its graph is its only source, giving largest proper closed size zero. A failed certificate is inconclusive. It never instructs the learner to change the grouping or relax a strict inequality.

### Strict improvement and implementation boundaries

Take 21 binary rows with one $(1,0)$, nine $(0,0)$ and eleven $(0,1)$. Let $c=(-10,4)$ and $r=(1,1)$. The isolated low outlier has the largest gap but cannot stand alone since $m=2$. The winning feasible split is ten versus eleven. The low graph permits only the singleton as its largest proper closed prefix. The high graph is connected. The directed test succeeds while the untrimmed and undirected checks fail. This is a constructive separation even before considering real data.

Both senders pack a nonzero mask, then offset-binary coefficient planes. The provider receives four planes before its first check and requests one additional plane per round as needed. All row differences are represented in integer arithmetic, with weighted Hamming distances calculated in float64 within exact integer range. Skip an expensive refinement if more than 20,000 cross pairs remain ambiguous. Extra exact tests are limited to adjacent midpoint-order pairs. Omitting an edge only weakens the test. Full decoding settles ties deterministically. The maximum number of sequential plane rounds is 21. The graphs require quadratic memory in the provider run count. These assumptions and resource limits matter outside the current data.

### Verification and costs

Independent enumerations (`research/pocs/fcr_feasibility/check_trim.py`) checked the closure formula against brute force on 930 directed graphs. On 1,000 generated boxes with 21–24 rows, 163 certified early, including 31 additional successes relative to the untrimmed variant. All 7,277 integer completions of those accepted boxes gave the claimed partition. Ties and constant inputs were also checked. Across all development fits the decoder reproduced every fixed-point reference partition.

| Clean two-peer policy | Mean bytes | Mean plane rounds | Worst bytes |
|---|---:|---:|---:|
| Prior coupled certificate | 288.27 | 8.53 | 736 |
| Directed without trim | 288.27 | 8.53 | 736 |
| Trim without direction | 288.27 | 8.53 | 736 |
| Directed trim, simple independent edge bounds | 251.67 | 7.27 | 390 |
| Directed trim, shared uncertainty | 249.73 | 7.20 | 390 |
| Above with four initial planes | **243.73** | **4.20** | 384 |
| Fixed eight bits, no general certificate | 256.76 | 1 | 266 |

These figures count masks, actual packed planes and feedback before adding sender status. Eleven of the 45 fits needed fewer planes than the old rule, and none needed more. The batched certificate saves 15.45% of mean payload versus the previous certificate. The planned four-plane opening saves six feedback bytes in this sample. The original graph always required at least five planes here. Applying the same batching to it would reduce its mean to 282.27 bytes. Most of the reduction comes from exploiting trim and direction together. Shared uncertainty contributes little here. The strengthened protocol adds two status bytes for 245.73 mean bytes on clean fits. The eight-bit version retained all observed clean decisions with a lower worst payload and fewer rounds. The adaptive approach is justified by exact reproduction, not guaranteed lower latency.

## 6. Scientific novelty and claims

**Defensible contribution.** A lab can determine one trimmed, oriented grouping of its own private rows from incomplete peer moment messages. The directed closure test exploits the fact that a competing prefix must contain at least a prescribed number of runs and that every distance depends on the same unknown coefficient vector. This certifies the grouping before a single provider alignment test and local network fit. The practical contribution is preserving clean results while recovering toward a local fallback under simulated linkage loss. Evidence for the certificate and for detection gain must be reported separately.

The table below identifies prior operations and the narrower difference under study. Detailed reading records and source hashes are maintained in the relay prior-art audit (`research/pocs/fcr_feasibility/RELAY_PRIOR_ART.md`) and the earlier source index (`research/pocs/fcr_feasibility/RELAY.md`). This comparison does not imply a claim of worldwide priority.

### Prior-art comparison

This is a targeted search, not a systematic review. Search families covered partial least squares (PLS) and federated PLS, cross-modal transfer with missing modalities, personalized peer selection, dependence testing, projection spacing, size-constrained clustering, directed linkage, uncertain graph queries, distributed quantization, and progressive classification. The earlier analysis (`research/pocs/fcr_feasibility/RELAY.md`) already covers Peña and Prieto, Hanna et al. and Mathwieser and Çela. Newly examined primary texts and project sources are linked alongside each claim. We inspected the mathematical operations relevant to the comparison. A paper's presence here does not imply that its full software was reproduced.

| Work and location | Closest shared operation | What survives the comparison |
|---|---|---|
| [Druilhet and Mom, Eq. 7](https://lmbp.uca.fr/~druilhet/PLS.pdf) · relay_pls | Maximizing covariance of the projected predictor and scalar response under a unit norm constraint gives the normalized cross-product. | Take syscall presence as predictor and the local SYN cue as response. The peer direction before rounding is exactly first-component PLS on weighted, site-centered blocks. Neither a new projection nor a fundamentally new spectral learner is defensible. |
| [P3LS, Algorithms 1–2](https://arxiv.org/abs/2401.14884) · relay_p3ls | SVD of cross-products, masks and distributed regression. | Sending sufficient statistics for PLS is not the distinction. Relay reconstructs a particular local pseudo-label partition without needing all coefficient digits. P3LS addresses a different confidentiality objective. We provide no cryptographic substitute. |
| [Barshan et al.](https://uwaterloo.ca/data-analytics/sites/default/files/uploads/documents/barshan_supervised_preprint.pdf) · barshan2011spca and [Ren et al., empirical HSIC](https://proceedings.mlr.press/v238/ren24a/ren24a.pdf) · ren2024hsic | Hilbert–Schmidt independence criterion with linear kernels. | The squared norm of the sender moment is biased empirical linear HSIC with the $n^{-2}$ convention. For a scalar cue the dependence matrix is rank at most one. Its leading direction is also the linear supervised PCA direction up to sign when nonzero. Thus the earlier aspiration to escape supervised PCA by changing just the direction fails. |
| [Peña and Prieto, spacing procedure](https://halweb.uc3m.es/esp/personal/personas/dpena/publications/ingles/2001JASA_prieto.pdf) · clusterproject and [Zadeh and Ben-David, single linkage](https://web.stanford.edu/~rezab/papers/slunique.pdf) · relay_uniqueness | Gaps in one-dimensional projections and edge-order clustering. | At minimum size one, splitting at the largest consecutive gap is cutting a longest edge of a one-dimensional minimum spanning tree. Orientation and deterministic tie handling specify an implementation. |
| [Laber and Murtinho, Algorithm 1 and Theorem 4.1](https://arxiv.org/abs/2401.07091) · relay_size | Minimum spacing under minimum cluster size and bicriteria clustering. | Minimum size is established. Our two blocks must be a prefix and a suffix of an unknown scalar projection. We certify the winner for a family of projections. Their general metric optimization problem must not be conflated with our restriction. |
| [Carlsson et al., nonreciprocal clustering and Proposition 2](https://arxiv.org/abs/1301.7724) · relay_asym | Directed paths with bounded edge costs allow mutual reachability. | Strong components are standard. Our directed edges are logical implications about any rival prefix. The smallest source component determines the largest proper closed subset allowed by those implications. We need neither mutual reachability of every vertex nor a whole hierarchy. |
| [Mathwieser and Çela, MST uncertainty and verification](https://arxiv.org/abs/2211.15611) · mstuncertain | Adaptive information queries for graph problems with uncertain weights. | A peer bit plane changes a common coefficient box for every row pair. The stopping predicate is invariant membership in one trimmed split. Independent edge uncertainty discards cancellation. No competitive ratio or optimal query policy is claimed. |
| [Hanna et al., system model](https://arxiv.org/abs/1911.00216) · quantclass and [Daumé et al., §4](https://proceedings.mlr.press/v22/daume12/daume12.pdf) · relay_distributed | Distributed quantization for classification and interactive communication for learning. | Task-sensitive compression and adaptive learning exchanges are established. Here the provider holds the private design matrix. The unknown quantities are remote training coefficients. Partial reconstruction suffices before a local forest is fit. |
| [FedFomo, §3](https://arxiv.org/abs/2012.08565) · relay_fomo and [FedMIR](https://www.mdpi.com/1424-8220/26/10/2954) · fedmir2026 | Local evaluation of remote models or missing-modality completion and routing. | The proposed check uses no validation verdicts, transferred detector or imputed host at the recipient. It can test only association with a proxy. These methods use different information and are conceptual comparisons, not measured wins. |
| [Phipson and Smyth, §6](https://gksmyth.github.io/pubs/PermPValuesPreprint.pdf) · relay_perm | Monte Carlo permutations with replacement. | The observed-assignment-inclusive tail fraction is a conservative randomization construction under the stated null. It is not an original statistical test. |

### Exact reductions and limits

Stack the peer blocks after multiplying both centered host columns and standardized cues by $n_s^{-1/2}$. The resulting product $X^\top y$ is $\sum_s H_s^\top u_s/n_s$ since $1^\top u_s=0$. Maximizing $(v^\top X^\top y)^2$ over unit $v$ gives the same direction up to sign. This is a mathematical reduction prior to quantization. A pooled unweighted concatenation would weight labs differently. The inspected code also standardizes twice for numerical stability. A zero product has no preferred orientation.

Likewise, for the sender $K=HH^\top$, $L=uu^\top$ and centering matrix $C$, $n^{-2}\operatorname{tr}(KCLC)=\|H^\top u/n\|^2$ for a centered cue. Statistical alignment is not causal evidence of transfer. A shared build environment alone could induce a large value. A good detector under covariate shift is not identified by these unlabeled associations.

A central implementation with access to every lab's statistics can simulate the method. Its value must be established under the communication and observation constraints. Removing the certificate leaves a plausible but conventional low-bit projection-and-distillation pipeline. Removing sender and receiver tests preserves the clean endpoint but exposes linkage-fault failures. Removing host transfer makes the empirical effect on the weak provider disappear. Removing the second peer costs little on average. Removing the directed trim rule increases certified bytes. This is the appropriate granularity for novelty claims.

The main unresolved priority question is whether an existing robust ordered-clustering or distributed decision-certification method already derives the same directed closed-set condition for partial projections. Generic SCC routines, PLS, standard quantization or a permission to trim cannot answer it. A publication should present the lemma as a derivation for this problem, with no “first” claim. The application also needs independent evidence that the asymmetric restriction occurs in deployments.

## 7. How to evaluate the statistical claims

### 7.1 Primary estimand

Let $I_+$ and $I_-$ index positive and benign test runs at the recipient. Let $s_{i\ell}$ denote a network score, $M_i=\max_\ell s_{i\ell}$, and $d_\tau(s)=\mathbf1\{s>\tau\}$. Each run contributes unit mass within its class. Define

$$F(\tau)=\frac{1}{|I_-|}\sum_{i\in I_-}d_\tau(M_i),\qquad
C(\tau)=\frac{1}{|I_+|}\sum_{i\in I_+}\frac{1}{m_i}\sum_{\ell=1}^{m_i}d_\tau(s_{i\ell}),$$

$$A(\tau)=\frac{1}{|I_+|}\sum_{i\in I_+}d_\tau(M_i).$$

The primary endpoint is $C$ at matched $F=.05$. Use all threshold points, without dropping intermediate points. If .05 is between two adjacent false-positive rates, interpolate coverage linearly at that boundary. A probabilistic interpretation uses one common randomized decision for all tied windows within a run. Retain the highest attained recall at repeated false-positive rates. The scoring code (`research/pocs/fcr_feasibility/run_risk.py`) duplicates each benign maximum across its windows with weight $1/m_i$ and keeps each positive window's own score at the same weight. This produces the desired run-weighted ROC. The rule uses test truth for **retrospective comparison only**. It is not the threshold installed on a device.

The secondary endpoint is $A$ at matched $F=.05$. The ordinary window endpoint instead gives each window equal weight and matches benign **window** false positives at .05. ROC AUC and average precision use ordinary window scores and inherited execution labels. Calibrated columns use $F,C,A$ at the threshold selected in §9, with no interpolation. For example, a run with four positive windows and one alert contributes .25 to $C$ and one to $A$. Reducing coverage can leave any-hit detection almost unchanged. Tests on up to 16 unordered windows cannot estimate time to detection, alerts per day or the probability of an alert over an unbounded stream.

### 7.2 Comparison units and controls

Each of the three training labs is evaluated as the provider in each rotation. Arithmetic means first weight providers equally within a rotation and then weight supported recipient/seed rotations equally. The provider-specific comparison holds the provider fixed and pairs scores on the same recipient runs. The weakest-provider summary takes the minimum of the three values in each rotation and then averages. Selecting the best provider using test outcomes is an oracle diagnostic only.

For the local and peer ablations, use the same learner, same weights, same panel allocation and same model seed. Unless a rule says otherwise, add the standardized grouping to the same standardized local SYN cue before fitting.

| Rule | Precisely what changes |
|---|---|
| Peer | Use the sum of the two external host moments. The guarded and unscreened methods have identical clean outcomes here. |
| Local gap | Use only the provider's own host moment in the same gap rule. This isolates importing a direction. |
| One peer | Use only the other lab with the largest training run count. Resolve ties in the sorted lab order. |
| Local rank | Fit on local cue midranks alone. This is the actual fallback. |
| Wide traffic | Replace binary syscall presence by 39 positive-mean indicators and three within-site quartile exceedances per feature, for 156 binary coordinates. Compute peer moments and apply them to the provider in this representation. |
| Pooled | Include the provider's moment with both peers. This changes the direction, independently of the screening question. |
| Fully supervised diagnostic | Replace the binary proxy with verified run labels while retaining the local cue. Extra information makes this an unequal-budget reference. |
| Shared 16 | Fit each provider with peer assistance and average predictions from its first 6, 5 or 5 trees in sorted lab order. This assumes full model exchange. |
| Linkage controls | Replace whole host profiles by permutations within site after selecting one representative per component. Hold cues and the remaining sites fixed. No individual windows are separately shuffled. |

The reference procedure does not average trained peer forests. The shared comparator uses multiple training corpora and extra training work, even though its deployed tree count is identical. The 156-indicator control is a specific traffic representation. Its performance does not bound all network-only methods. The larger matched suite (`research/pocs/fcr_feasibility/MIX_TABLES.md`) includes raw cues, alternative transformations, the pooled projection, single-peer selection, different fixed-bit schemes and verified labels.

### 7.3 Main measurements

Percentages below come from the stored supported rotations. Matched, Any and Window use the three definitions above. CalFPR, CalCov and CalAny use the original marginal rule. The comparison is on intact links. In the clean sample the guarded method retains both peers, so the original peer row is also the final method's clean result.

| Rule | Matched | Any | Window | AUC | AP | CalFPR | CalCov | CalAny |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| peer | 88.51 | 98.21 | 93.35 | 97.55 | 96.83 | 3.92 | 87.54 | 97.85 |
| local_gap | 86.77 | 98.04 | 92.62 | 97.47 | 96.64 | 4.32 | 85.75 | 97.68 |
| rank | 86.23 | 97.21 | 91.81 | 96.90 | 96.00 | 4.53 | 85.61 | 97.16 |
| wide | 84.53 | 97.43 | 91.56 | 97.00 | 95.98 | 4.66 | 82.88 | 96.94 |
| one | 88.20 | 98.15 | 93.30 | 97.58 | 96.83 | 4.13 | 87.31 | 97.73 |
| shared16 | 90.67 | 98.84 | 93.65 | 97.63 | 96.95 | 3.48 | 89.91 | 98.49 |

**Interpretation.** Against the equivalent local host rule, ARM gains 4.97 percentage points, with median gain 4.86 and 14 wins out of 15. Against local SYN ranks it gains 2.43 points. The other providers together gain just 0.13 points over local host fitting. Across all providers the mean gain is 1.74 points, the median zero. The second peer adds 0.31 points on average over one, also median zero. One ARM-to-x86 rotation accounts for much of that difference. Dropping that rotation as a sensitivity check reduces the mean incremental gain to 0.10 points. It remains in all primary results.

The mean minimum coverage over the three providers was 84.02% for the relay, 79.05% for local gap and 81.59% for local rank. In 45 paired comparisons against local gap, the relay won 19, lost 10 and tied 16. Against local ranks it won 43 and lost two. Against one peer it won eight, lost eight and tied 29. Among providers other than ARM the local gap comparison produced five wins, nine losses and 16 ties. This is a concentrated benefit, not evidence that every provider improves.

The original teacher ablations (`research/pocs/fcr_feasibility/RELAY_TABLES.md`) also explain why the traffic term stayed. Hard peer groups alone reached 87.63% matched coverage and 98.85% matched any-hit versus 88.51% and 98.21% with the sum. Combining the fields lifted calibrated coverage from 83.11% to 87.54% but cost 0.64 points of matched any-hit. The ARM provider's calibrated mean rose from 69.15% to 82.31%. In the original hard-label diagnosis, three ARM-to-MIPS fits fell below 15% calibrated coverage. The minimum over supported ARM-provider outcomes after combining signals was 69.06%. This is development-guided selection. The evidence identifies sensitivity to the field construction without isolating a causal mechanism.

### 7.4 Architecture and seed breakdown

In the next table “provider ARM” means models trained on ARM for other recipients. “Recipient ARM” means detectors trained elsewhere evaluated on ARM. The latter has no supported calibration estimate. All mean metrics in the recipient table average the three providers and five seeds. The ARM row is excluded from the supported mean.

| Recipient | Use | Matched | Any | Window | AUC | AP | CalFPR | CalCov | CalAny |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ARM | descriptive | 67.98 | 90.45 | 73.39 | 87.14 | 97.38 | 0.00 | 0.00 | 0.00 |
| MIPS | supported | 91.20 | 99.01 | 94.53 | 97.97 | 97.32 | 3.04 | 89.82 | 98.43 |
| MIPSel | supported | 91.46 | 99.44 | 95.08 | 98.31 | 97.55 | 4.46 | 90.71 | 99.44 |
| x86 | supported | 82.87 | 96.18 | 90.44 | 96.37 | 95.62 | 4.27 | 82.09 | 95.67 |

For each supported rotation, the first four scores below use ARM as provider. The final two entries average all three providers for that recipient. All are matched coverage percentages. The unrounded per-fit evidence (`research/pocs/fcr_feasibility/audit_relay.json`) and stress data (`research/pocs/fcr_feasibility/stress_cells.csv`) allow inspection of each case.

| Seed | Recipient | ARM local gap | ARM ranks | ARM one peer | ARM relay | All local gap | All relay |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 41 | MIPS | 85.97 | 87.12 | 90.69 | 90.69 | 89.41 | 90.86 |
| 41 | MIPSel | 86.92 | 88.66 | 92.15 | 92.15 | 92.83 | 94.57 |
| 41 | x86 | 73.32 | 74.64 | 82.09 | 82.09 | 81.65 | 84.50 |
| 42 | MIPS | 87.62 | 85.75 | 88.50 | 88.50 | 92.62 | 92.83 |
| 42 | MIPSel | 78.78 | 84.01 | 87.79 | 87.79 | 88.32 | 90.79 |
| 42 | x86 | 72.08 | 71.25 | 69.06 | 69.06 | 79.97 | 79.31 |
| 43 | MIPS | 81.52 | 86.30 | 87.50 | 88.03 | 87.54 | 89.94 |
| 43 | MIPSel | 76.75 | 82.62 | 87.88 | 88.00 | 87.83 | 91.54 |
| 43 | x86 | 63.92 | 69.46 | 66.63 | 76.18 | 76.77 | 80.86 |
| 44 | MIPS | 87.38 | 87.50 | 88.11 | 88.11 | 92.57 | 92.93 |
| 44 | MIPSel | 84.74 | 85.32 | 86.19 | 86.19 | 90.65 | 90.75 |
| 44 | x86 | 73.82 | 82.67 | 78.30 | 78.30 | 82.63 | 85.53 |
| 45 | MIPS | 81.88 | 82.50 | 83.75 | 83.75 | 88.12 | 89.44 |
| 45 | MIPSel | 80.32 | 80.09 | 85.19 | 85.19 | 88.04 | 89.66 |
| 45 | x86 | 70.71 | 75.98 | 76.22 | 76.22 | 82.62 | 84.18 |

### 7.5 What the uncertainty ranges mean

In the table, “arm” identifies the provider and “others” pools the two non-ARM providers within each supported rotation. Differences subtract the named comparator from the relay. Mean and median refer to the observed paired differences across fits. P2.5 and P97.5 are quantiles of the reweighted mean differences. All four columns use percentage points.

The paired reweighting (`research/pocs/fcr_feasibility/audit_relay.py`) uses 400 draws with a common exponential weight per global component ID across rotations and recalculates the matched operating point. Conditional central 95% ranges for peer minus local host are +0.98 to +2.09 points overall, +2.77 to +6.27 with ARM training and −0.35 to +0.31 elsewhere. Peer minus one peer ranges from −0.07 to +0.49 overall. These describe sensitivity of fixed scores to test-group weighting. They omit training variation, repeated design choices, family dependence and site sampling. They are not confirmation intervals.

| Provider | Comparator | Fits | Mean | Median | P2.5 | P97.5 |
| --- | --- | --- | --- | --- | --- | --- |
| all | peer | 45 | 0.00 | 0.00 | 0.00 | 0.00 |
| all | local_gap | 45 | 1.74 | 0.00 | 0.98 | 2.09 |
| all | one | 45 | 0.31 | 0.00 | -0.07 | 0.49 |
| all | rank | 45 | 2.28 | 2.12 | 1.35 | 2.86 |
| all | wide | 45 | 3.98 | 2.50 | 3.11 | 5.39 |
| arm | peer | 15 | 0.00 | 0.00 | 0.00 | 0.00 |
| arm | local_gap | 15 | 4.97 | 4.86 | 2.77 | 6.27 |
| arm | one | 15 | 0.68 | 0.00 | 0.11 | 1.09 |
| arm | rank | 15 | 2.43 | 2.75 | 0.36 | 3.46 |
| arm | wide | 15 | 8.31 | 8.54 | 6.04 | 10.67 |
| others | peer | 30 | 0.00 | 0.00 | 0.00 | 0.00 |
| others | local_gap | 30 | 0.13 | 0.00 | -0.35 | 0.31 |
| others | one | 30 | 0.12 | 0.00 | -0.28 | 0.30 |
| others | rank | 30 | 2.21 | 2.12 | 1.64 | 2.85 |
| others | wide | 30 | 1.82 | 1.51 | 1.30 | 3.08 |

For each replicate, the same component receives the same exponential weight wherever it appears, preserving pairing across compared models. Multiply test windows by that component weight and inverse panel length, recompute the empirical ROC boundary, then average paired differences. The extra deterministic unit-weight row in the bootstrap helper checks its ordinary metric implementation. It is not an extra draw. No tests were used to select a “significant” recipient. The ARM-provider emphasis arose after observing development results. With only a few proxy sites, neither a narrow conditional range nor a large number of repeated fits demonstrates site-population validity.

## 8. Pairing faults and ablations

The original permutation broke the provider and both peers together. The new comparison (`research/pocs/fcr_feasibility/audit_relay.py`) holds the provider fixed while shuffling whole host profiles within each peer, then reverses that intervention. Each group contributes one representative. A traffic-only counterpart uses positive presence and within-lab quartiles on all 39 network features, yielding 156 binary coordinates alongside the 167 host coordinates. This is a closer capacity control than 39 presence bits, although its features are correlated and it is not an upper bound on traffic-only methods.

The following are stress experiments, **not measured linkage error rates**. For each supported provider fit, repeat each imposed fault with three seeded whole-group permutations. Each condition therefore has 135 fits, compared with 45 clean fits. “Both checks” denotes sender-side dependence screening and one provider-side alignment test on the retained sum. The sender addition followed inspection of receiver failures and is therefore exploratory.

| Condition | Original sum | Provider checks sum | Sender check only | Both checks | Rank fallback alone | Mean two-check bytes |
|---|---:|---:|---:|---:|---:|---:|
| Clean | 88.51% | 88.51% | 88.51% | 88.51% | 86.23% | 245.73 |
| Larger peer mispaired | 87.53% | 87.53% | 87.77% | 87.77% | 86.23% | 143.14 |
| Smaller peer mispaired | 88.18% | 88.18% | 88.20% | 88.20% | 86.23% | 108.61 |
| Both peers mispaired | 66.00% | 85.65% | 85.26% | 86.19% | 86.23% | 8.01 |
| Provider mispaired | 81.33% | 85.90% | 81.33% | 85.90% | 86.23% | 245.73 |

This is recovery toward a good local fallback under severe linkage loss. Saying that the checks improve normal detection by 20 points would be misleading. The receiver-only check already recovers much of the damage. The sender check primarily saves messages on damaged links. With both peers shuffled the dual rule used the fallback 133/135 times. When only the provider was shuffled it used the fallback 126/135 times. With clean records every supported fit retained both peers. A wrong pairing may occur gradually or systematically rather than as a uniform permutation. None of these cases tests malicious manipulation, partial linkage, natural temporal drift or confidentiality.

An additional alternative tested all three candidate partitions at the provider with a Bonferroni adjustment and selected among them. It reached 85.96% with both peers shuffled and 86.20% with provider shuffling. It needs individual sender partitions as well as their sum. The final version certifies only one sum and can avoid sending uninformative summaries. The strongest simpler implementation may be one peer plus an alignment check where bandwidth is scarce. Its clean matched coverage is 88.20%. All variants (`research/pocs/fcr_feasibility/RELAY_AUDIT_TABLES.md`) report the other endpoints.

**Reproduction of the stress arms.** The larger and smaller peer are defined by local training run counts excluding the current provider, in stable descending order. For each repetition use one permutation of complete host rows per affected lab. The original cues, network learner, data roles, and calibration examples stay fixed. When the provider alone is disrupted, recalculating the sender tests cannot detect that local mismatch. This is why a separate receiver check is useful.

Each supported stress condition contains 15 rotations × 3 providers × 3 repetitions. Under only the larger peer's fault, the dual rule used the smaller peer alone in 134/135 fits. Under only the smaller peer's fault it used the larger peer alone in 132/135. With both senders mispaired, calibrated coverage rose from 64.25% to 85.58% and realized benign alerts moved from 4.33% to 4.49%. With only provider mispairing calibrated coverage rose from 79.99% to 85.18%, and benign alerts moved from 4.34% to 4.42%. Local ranks alone were competitive in both severe cases. Reliability means recovery toward a local baseline here. It does not mean that every unusable link can be detected.

The two-check proposal was developed after inspecting earlier stress failures. It was not locked before all data were observed. Compare the initial audit plan (`research/pocs/fcr_feasibility/RELAY_AUDIT_PROTOCOL.md`), receiver stress plan (`research/pocs/fcr_feasibility/RELAY_STRESS_PROTOCOL.md`), full tables (`research/pocs/fcr_feasibility/RELAY_AUDIT_TABLES.md`) and direct protocol replay (`research/pocs/fcr_feasibility/guarded_replay.json`). No effect from the artificial shuffles should be quoted as a field improvement without the condition and baseline.

## 9. Calibration and deployment policy

### 9.1 Default marginal policy

For $n_0$ distinct known-benign calibration runs, get one maximum score per run and sort ascending to obtain $B_{(1)},\ldots,B_{(n_0)}$. Use $k_0=\lceil .95(n_0+1)\rceil$. Set $\tau=B_{(k_0)}$ if $k_0\le n_0$ and $+\infty$ otherwise. The operational alert is $\mathbf1\{f(x)>\tau\}$, strictly greater. Each decision uses only a window. The calibration and evaluation tasks require offline grouping to measure repeat contacts.

Under exchangeability of the calibration maxima and the next benign maximum, conditional on a fixed independent scorer, the next rank is uniform after random tie breaking. The strict threshold is conservative on ties, giving marginal exceedance probability at most $(n_0+1-k_0)/(n_0+1)$ when the rank is available. This is a probability averaged over calibration draws. It does not force each realized site or fixed calibration panel below 5%. With fewer than 19 calibration runs the default rank is unavailable. The separate support convention uses 20. A device with an infinite threshold is uncalibrated and produces no alerts. It must not be reported as having validated zero false alarms.

### 9.2 Optional population-tail policy

Here $n=n_0$ is the calibration count. The original threshold is the $\lceil .95(n+1)\rceil$th smallest benign calibration maximum, or infinity if unavailable. Strict exceedance targets marginal false-alert control under exchangeability for a fixed scorer. In these evaluations the mean was 3.92%, yet **14/45** supported fits had empirical benign test rates above 5%. Maximum observed rate was 8.47%. This does not by itself refute marginal control.

A stricter alternative follows the [Neyman–Pearson order-statistic framework](https://www.jmlr.org/papers/volume25/22-0795/22-0795.pdf). For a fixed scorer independent of i.i.d. benign calibration maxima, set the smallest $k$ satisfying

$$\Pr\{\operatorname{Binomial}(n,.95)\ge k\}\le .05.$$

Use the $k$th smallest maximum with strict exceedance or infinity for $k>n$. If the true tail above the selected threshold exceeds .05, at least $k$ draws must be strictly below the population .95 quantile. The probability for each draw is at most .95. This gives the binomial bound even with atoms. It is per fit, over calibration samples, under the stated assumptions. It is neither simultaneous protection for all sites nor a guarantee about finite test fractions. Existing panel grouping and real-world drift may invalidate the assumptions.

| Peer classifier | Mean calibrated coverage | Mean benign-run hits | Fits above 5% | Calibrated any-hit |
|---|---:|---:|---:|---:|
| Original marginal rule | 87.54% | 3.92% | 14/45 | 97.85% |
| Stricter rule | 79.19% | 1.06% | 1/45 | 96.13% |

The stricter option costs 8.35 coverage points. Its one empirical exceedance was 5.60% on x86 at seed 44. ARM-provider coverage under the stricter rule was 70.64% versus 66.21% with the local host counterpart and 69.76% with local ranks. Use the operating point justified by the intended false-alert requirement. The improved framework does not silently switch the primary endpoint.

For instance, with 90 calibration runs the default uses the 87th maximum. The stricter rule uses the 90th maximum. For this second policy, a finite threshold becomes possible when $.95^{n_0}\le .05$, first at 59 independent benign runs. At $n_0=0$ both policies abstain. The formula describes a single calibrated classifier. Repeated model selection on the same calibration panel or changed panel construction invalidates the stated interpretation. Never choose between the two policies by looking at test coverage.

## 10. Engineering evidence and limitations

`research/pocs/fcr_feasibility/guarded_relay.py` exposes separate sender, receiver, fitting and inference functions. Peers yield only status, mask and requested bit-plane bytes. The provider reconstructs a partition without reading their full vectors. The simulator controls continuation by advancing generators and counts a one-byte response per active peer for each nonfinal request or stop. No real network transport was measured. The test harness has ground truth for evaluation. Neither training function receives verdicts. An extra inference column is rejected. Protocol costs assume a common, already aligned 167-column syscall dictionary. Cross-architecture syscall semantics and dictionary agreement require validation at new sites. The PoC makes no formal privacy claim. Per-coordinate summaries, masks, status and reply counts can disclose local properties.

The end-to-end replay recalculated sender decisions and receiver fields from cached data and refit each distinct provider target. Identical targets within a provider rotation reuse their fitted model. The replay checked message counts, acceptance or fallback and every metric against all **780** records, including unsupported recipients. These are 20 rotations × 3 providers × (one clean case + four stresses × three permutations), not 780 independent tests. Prediction equivalence for certified splits follows from identical targets and seeds. Direct assertions compare all eight metrics, not every raw predicted value.

For the 45 supported clean fits, median in-process protocol plus local fitting time was 69.8 ms with a 37.5–132.1 ms range, excluding cache loading, initial cue computation and calibration. The serialized scikit-learn regressor took a median 1,582,251 bytes. Median batch throughput corresponded to 0.94 microseconds per window over five prediction calls per fit. This is workstation batch timing, not single-sample latency on a constrained endpoint. Peak process RSS across the replay was about 523 MiB including the dataset and harness. The model is much larger than the earlier compact tree experiment. Hardware suitability remains open.

### 10.1 Computational costs

Let $d=167$, $R=1000$ including the original permutation and $n$ be the number of provider runs. A sender's dependence test costs $O(R n_s d)$ operations with dense products. The current vectorized code stores $O(R n_s+R d)$ intermediate values. A provider computes one local alignment in $O(Rn)$ after decoding. These permutations cost computation even when they save traffic.

For one certificate check, computing all pairwise weighted Hamming distances costs $O(n^2 d)$ and the graph representation consumes $O(n^2)$ memory. Strong components require linear time in vertices plus retained edges. The optional exact comparisons are more expensive. At most order $n$ neighbor directions each scan up to order $n^2$ cross pairs and compare at most 20,000 ambiguous differences in $d$ coordinates. A conservative additional time bound is $O(n^3+n\,d\min(n^2,20000))$ per check. Full decoding bypasses the last check. Do not infer scalability to very large providers from these small panels. A production implementation can decline extra edge refinements and request more planes while preserving correctness.

At inference, a single window visits one path in each of 16 trees. Cost is the sum of path lengths and the score reduction, plus feature extraction. There is no imposed maximum depth. Serialized size is estimator-dependent. The 102-byte example in the earlier risk-tree study is a different classifier with a different training algorithm. Do not use it as the relay's memory footprint.

### 10.2 Limitations that change the claim

| Limitation | Consequence for the claim | Specific next test or mitigation |
|---|---|---|
| Architecture is a proxy for an institution | Results do not establish independent organizational transfer | Select providers by a real operational role before evaluating new sites |
| Benign generation and positive family concentration | Host and SYN associations may identify the collection pipeline | Measure realistic benign applications, family-held-out outcomes and time shift |
| Poor support for ARM recipients | No validated ARM-recipient operating point | Increase independent benign panels and report how many sites abstain |
| Development reuse | Design and comparator choices depend on the same collection | Use a distinct, lawful corpus or genuinely unseen groups under a recorded protocol |
| Shared host vocabulary | Different syscall availability or instrumentation can corrupt alignment | Compare actual extractor semantics, structural missingness and explicit mapping errors |
| Random stress disruptions | The benefit need not transfer to partial or correlated faults | Test realistic linkage errors with independent provenance and severity strata |
| Positive cue orientation | A coherent but irrelevant signature can pass both checks | Evaluate across networks with different benign TCP usage and cue reversal |
| Disclosure through the protocol | Masks, directions, test status and stopping times can reveal site characteristics | Quantify disclosure and account for the effect of any protection on the coefficient box |
| Transfer of a forest to the recipient | Training traffic savings do not imply small inference memory | Measure full delivery, extraction, cold-start and per-window latency on target hardware |
| Other learning paradigms | Equal local tree counts do not cover all credible alternatives | Add matched network FL, personalized learning and privileged distillation where their inputs are available |

Raw records stay local in the mathematical protocol. The simulator does not implement secure aggregation, differential privacy, authenticated transport, malicious-participant tolerance or protection against inference from summaries. No classifier can be assumed robust to untrusted updates. The precision proof assumes honest, internally consistent prefixes and fixed local rows. A protection mechanism changing coefficients changes the reference teacher unless its perturbation is included in the certified interval.

## 11. Implementation roadmap and research decision

### 11.1 What to build first

The following are prospective engineering choices. They describe the next implementation, not features already demonstrated in the PoC.

1. **Data and assignment layer.** Create a versioned schema for the network vector, syscall dictionary and owner mapping. Give each role an explicit view. Keep evaluation labels and family metadata outside training objects. Validate row counts, finite values, duplicate groups, component ownership and split digests before fitting.
2. **Reference solver.** Implement uncompressed fixed-point teaching, both statistical checks, rank fallback, deterministic cut, run weighting and the 16-tree scorer. Reproduce the model inputs and reference metrics before adding communication optimizations. Retain the ungated variants as tests.
3. **Protocol layer.** Implement separate senders and the provider. Version the message format. Validate peer identity, expected mask width, plane size, round order and payload consistency. Reject malformed or truncated sessions before publishing a model. For a failed transport, preserve the previous valid artifact and surface the failure separately from statistical rejection.
4. **Certificate layer.** Add the interval recurrence, directed graph, source-component calculation and optional cancellation refinement. Compare membership with the full decoder in each differential test. If the logical test is inconclusive, obtain more bits. Do not pass an uncertain midpoint off as an exact result.
5. **Model release and calibration.** Bind the estimator, ordered feature specification, model digest, accepted configuration, calibration manifest digest, threshold rank, numeric threshold and strict comparison convention together. Prevent a threshold from being applied to another model version. Record abstention explicitly. Deliver no host fields, peer coefficients or source identifiers to the inference API.
6. **Observability and evaluation.** Log per-fit byte counts by direction, permutation decisions, stopping plane, fallback reason, model size, peak memory, timing and all metric denominators. Retain the common group manifest and paired outcomes. Keep the chosen operating policy immutable for each independent evaluation.

### 11.2 Acceptance tests for faithful implementation

| Test | Expected behavior |
|---|---|
| Constant cue or all identical host rows | No spurious positive sender evidence. The constant provider partition fails the receiver test. A constant fallback yields an explicitly uninformative scorer. |
| One failed sender | Only the retained sender contributes coefficients. The original cutoff remains .025 for each planned peer. |
| Two failed senders | Two status bytes, no planes, no provider projection and rank fallback |
| Positive and negative endpoint | Signed integers saturate at 8,388,607 and −8,388,608 respectively. Zero coordinates remain masked. |
| Identical top gaps | Earliest feasible gap wins at full precision. A tie cannot be certified by replacing strict comparisons with non-strict ones. |
| Small samples | Trim is ceil(n/20). Check the discontinuity at 20 to 21 and 40 to 41. Fewer than two provider runs cannot support a split. |
| Correlated coefficient uncertainty | Compare each certified candidate against all completions on small boxes. Verify the upper-side edge orientation explicitly. |
| Input boundary | Reject host columns, reordered or nonfinite network input, mismatched schema and missing owner rows. The current PoC tests width but cannot detect a concealed reorder. |
| Calibration | Scores equal to the threshold are not alerts. Missing rank yields abstention. No recipient test labels enter selection. |
| Reproducibility | Recreate the existing manifests, reference group fields and all eight metrics. For a new numerical backend, explain any rounding differences before interpreting detection changes. |

### 11.3 What would substantiate a journal contribution?

The most defensible paper concerns **local learning from externally checked host summaries with an exact, communication-aware training decision**. Present the directed trim theorem and counterexample alongside provider-specific outcomes. Claim recovery under the tested linkage interventions and report the simple fixed-eight-bit and one-peer alternatives. Quantify the price of exactness. Do not describe the whole pipeline as a new spectral estimator, infer formal privacy from data locality, or use a 20-point stress recovery as the expected clean benefit.

Before a new confirmation evaluation, record in the research decision ledger the exact question, grouping keys, split digest, provider eligibility, label costs, method variant, threshold policy, primary endpoint, baselines, seeds, hardware and aggregation rule. The primary proposed contrast is paired matched coverage against the same local host learner for a provider defined by operational constraints in advance. Local ranks and one peer test whether extra information or coordination is justified. Include a matched traffic representation, the unrestricted equal-tree ensemble and the full-precision teacher. Use reference and adaptive versions on identical records to verify grouping equality. Report average and worst-provider behavior, per-recipient outcomes, fallback rates and the deployment threshold trade-off.

A new study should test whether the provider advantage persists under independent data rather than require a prescribed gain. If model sharing is allowed and the equal-size ensemble remains better, prefer it for that setting. If the fixed-bit method meets the application's fidelity and latency needs, the certificate's value lies in the explicit guarantee. If a second peer adds little, report the simpler one-peer protocol as a viable deployment. These decisions keep scientific claims tied to what practitioners gain.

## 12. Reproduction and evidence map

**Scope of the commands.** The FedCueGuard repository starts with this research specification. The following paths, scripts and saved results belong to the separate development workspace used for the proof of concept. In the standalone edition, file references identify provenance. A clone of the design repository alone cannot reproduce these experiments.

Use the existing WSL environment and the two local development caches in §2. The consolidation environment reported Python 3.12.3, NumPy 2.3.5, SciPy 1.18.0 and scikit-learn 1.8.0. These are observed replay dependencies, not a historical environment lock. Follow the project's one-heavy-job-at-a-time rule and resource checks for recomputation. Regeneration writes named result files. Preserve prior artifacts when comparing implementations.

Run from the root of the original development workspace. For verification using existing relay outputs, the final six commands are the audit sequence. For a complete development checkout with authorized caches and no saved results, first run the prerequisite sequence shown here.

~~~bash
cd research/pocs/fcr_feasibility
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1

# Earlier comparisons, original communication baseline and consistency checks
python3 -B relay_compare.py
python3 -B gap_graph.py
python3 -B relay_guard.py
python3 -B relay_controls.py
python3 -B verify_relay.py
python3 -B relay_tables.py
python3 -B mix_tables.py

# Audit, mathematical checks, stress interventions and end-to-end replay
python3 -B audit_relay.py
python3 -B check_trim.py
python3 -B relay_stress.py
python3 -B sender_check.py
python3 -B guarded_relay.py
python3 -B audit_tables.py
~~~

The standalone learning entry points are sender, receive, fit and predict in `research/pocs/fcr_feasibility/guarded_relay.py`. Running that file as a script invokes a verification harness which reads earlier results and checks equality. It is not a production training command. `research/pocs/fcr_feasibility/relay_cert.py` implements fixed-point moments and the cut. `research/pocs/fcr_feasibility/trim_certificate.py` implements the directed proof. `research/pocs/fcr_feasibility/run_risk.py` implements the original scoring convention. `research/pocs/fcr_feasibility/audit_relay.py` computes the alternate threshold.

| Evidence | Files |
|---|---|
| Refits, calibration and conditional draws | code (`research/pocs/fcr_feasibility/audit_relay.py`), data (`research/pocs/fcr_feasibility/audit_relay.json`) |
| Certificate enumeration and message replay | code (`research/pocs/fcr_feasibility/check_trim.py`), trace (`research/pocs/fcr_feasibility/trim_audit.json`) |
| Receiver alternatives and sender screening | receiver (`research/pocs/fcr_feasibility/relay_stress.py`), sender (`research/pocs/fcr_feasibility/sender_check.py`), receiver metrics (`research/pocs/fcr_feasibility/relay_stress.json`), dual metrics (`research/pocs/fcr_feasibility/sender_results.json`) |
| End-to-end fit and inference checks | implementation (`research/pocs/fcr_feasibility/guarded_relay.py`), measured replay (`research/pocs/fcr_feasibility/guarded_replay.json`) |
| Summary and all clean/stress cells | tables (`research/pocs/fcr_feasibility/RELAY_AUDIT_TABLES.md`), CSV (`research/pocs/fcr_feasibility/stress_cells.csv`), generator (`research/pocs/fcr_feasibility/audit_tables.py`) |

All FedCueGuard results in this document are exploratory. Full implementation, independent confirmation and publication remain future work.
