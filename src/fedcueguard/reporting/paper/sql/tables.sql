-- Counts refer to sampled development programs, not unique hashes across rotations.
CREATE VIEW dataset_summary AS
SELECT
    architecture,
    count(*) AS programs,
    countif(family = 'Benign') AS benign,
    countif(family != 'Benign') AS malicious,
    countif(family = 'Mirai') AS mirai,
    count(DISTINCT component) AS components
FROM population
GROUP BY ALL
ORDER BY architecture;

CREATE VIEW family_distribution AS
SELECT
    family,
    countif(architecture = 'arm') AS arm,
    countif(architecture = 'mips') AS mips,
    countif(architecture = 'mipsel') AS mipsel,
    countif(architecture = 'x86') AS x86,
    count(*) AS programs,
    count(*) / sum(count(*)) OVER () AS share
FROM population
GROUP BY family
ORDER BY programs DESC;

CREATE VIEW component_statistics AS
SELECT
    members,
    architectures,
    count(*) AS components,
    sum(programs) AS programs_total,
    median(programs) AS median_size,
    max(programs) AS largest
FROM population_groups
GROUP BY ALL
ORDER BY architectures, members;

CREATE VIEW split_summary AS
SELECT
    recipient,
    seed,
    countif(part NOT IN ('adapt', 'calibration', 'test')) AS training,
    countif(part = 'adapt') AS adaptation,
    countif(part = 'calibration') AS calibration,
    countif(part = 'test') AS test,
    countif(part = 'test' AND family = 'Benign') AS benign,
    countif(part = 'test' AND family != 'Benign') AS positive,
    countif(part = 'test' AND family = 'Mirai') AS mirai,
    countif(part = 'calibration' AND family = 'Benign') AS benign_calibration
FROM split_members JOIN population USING (name)
GROUP BY ALL
ORDER BY recipient, seed;

CREATE VIEW rotation_support AS
SELECT
    *,
    least(benign_calibration, benign, positive) >= getvariable('minimum') AS supported,
    concat_ws(
        ' + ',
        if(positive < getvariable('minimum'), 'positive', NULL),
        if(benign < getvariable('minimum'), 'benign', NULL),
        if(benign_calibration < getvariable('minimum'), 'calibration', NULL)
    ) AS shortfall
FROM split_summary;

CREATE VIEW performance AS
SELECT
    "case",
    fault,
    rate,
    method,
    count(*) AS rows,
    avg(coverage) AS coverage,
    avg(fpr) AS fpr,
    min(coverage) AS min_coverage,
    max(fpr) AS max_fpr,
    avg(release) AS release,
    avg(training_bytes) AS training_bytes,
    median(coverage) AS median_coverage,
    stddev_samp(coverage) AS sd_coverage,
    quantile_cont(coverage, .75) - quantile_cont(coverage, .25) AS iqr_coverage,
    max(coverage) AS max_coverage,
    median(fpr) AS median_fpr,
    stddev_samp(fpr) AS sd_fpr,
    quantile_cont(fpr, .75) - quantile_cont(fpr, .25) AS iqr_fpr,
    min(fpr) AS min_fpr,
    count(DISTINCT rotation) AS rotations,
    count(DISTINCT recipient) AS recipients,
    if(fault = 'clean', 0, count(DISTINCT repeat)) AS masks_per_rotation
FROM program_fits
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 3, 4;

CREATE VIEW matched_baselines AS
SELECT
    "case",
    method,
    count(*) AS rows,
    avg(coverage) AS coverage,
    avg(fpr) AS fpr,
    avg(release) AS release,
    avg(total_bytes) AS total_bytes,
    avg(any_hit) AS any_hit,
    avg(first_window_hit) AS first_window_hit,
    stddev_samp(coverage) AS sd_coverage,
    stddev_samp(fpr) AS sd_fpr,
    max(avg(coverage)) FILTER (method = 'guarded') OVER (PARTITION BY "case")
    - avg(coverage) AS guard_minus_coverage,
    max(avg(fpr)) FILTER (method = 'guarded') OVER (PARTITION BY "case")
    - avg(fpr) AS guard_minus_fpr,
    'shared rotations, mask 0' AS protocol
FROM matched
GROUP BY "case", method
ORDER BY 1, 2;

CREATE VIEW architecture_performance AS
SELECT
    "case",
    method,
    recipient,
    count(*) AS rotations,
    avg(coverage) AS coverage,
    avg(fpr) AS fpr,
    avg(any_hit) AS any_hit
FROM matched
GROUP BY ALL
ORDER BY 1, 2, 3;

CREATE VIEW performance_distribution AS
SELECT
    "case",
    method,
    metric,
    min(value) AS minimum,
    quantile_cont(value, .25) AS q1,
    median(value) AS median,
    quantile_cont(value, .75) AS q3,
    max(value) AS maximum,
    stddev_samp(value) AS sd
FROM (UNPIVOT matched ON coverage, fpr, any_hit, first_window_hit INTO NAME metric VALUE value)
GROUP BY ALL
ORDER BY 1, 2, 3;

CREATE VIEW worst_case_performance AS
SELECT
    scenario,
    recipient,
    seed,
    repeat,
    positive,
    negative,
    coverage,
    fpr,
    false_alarms,
    coverage = min(coverage) OVER (PARTITION BY scenario) AS lowest_coverage,
    fpr = max(fpr) OVER (PARTITION BY scenario) AS highest_fpr
FROM guarded QUALIFY lowest_coverage OR highest_fpr
ORDER BY 1, 2, 3, 4;

CREATE VIEW paired_method_comparisons AS
SELECT
    "case",
    focal,
    comparator,
    count(*) AS pairs,
    avg(dc) AS delta_coverage,
    median(dc) AS median_delta,
    min(dc) AS minimum,
    max(dc) AS maximum,
    avg(df) AS delta_fpr,
    countif(dc > 0) AS wins,
    countif(dc = 0) AS ties,
    countif(dc < 0) AS losses,
    countif(df < 0) AS fewer_alerts,
    countif(df = 0) AS tied_alerts,
    countif(df > 0) AS more_alerts
FROM paired
GROUP BY ALL
ORDER BY 1, 2, 3;

CREATE VIEW joint_detection_outcomes AS
SELECT
    "case",
    focal,
    comparator,
    sign(dc) AS coverage_direction,
    sign(df) AS fpr_direction,
    count(*) AS rotations
FROM paired
GROUP BY ALL
ORDER BY 1, 2, 3, 4, 5;

CREATE VIEW detection_endpoints AS
SELECT
    "case",
    fault,
    rate,
    method,
    avg(first_window_hit) AS first_hit,
    avg(coverage) AS coverage,
    avg(any_hit) AS any_hit,
    avg(fpr) AS fpr
FROM program_fits
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 3, 4;

CREATE VIEW weighting_comparison AS
SELECT
    "case",
    fault,
    rate,
    countif(method = 'plain') AS pairs,
    countif(identical AND method = 'plain') AS same_plain,
    countif(identical AND method = 'residual') AS same_residual,
    countif(method = 'plain' AND dc > 0) AS wins,
    countif(method = 'plain' AND dc = 0) AS ties,
    countif(method = 'plain' AND dc < 0) AS losses,
    avg(dc) FILTER (method = 'plain') AS delta_coverage,
    avg(df) FILTER (method = 'plain') AS delta_fpr,
    median(dc) FILTER (method = 'plain') AS median_delta,
    min(dc) FILTER (method = 'plain') AS minimum,
    max(dc) FILTER (method = 'plain') AS maximum,
    avg(dc) FILTER (method = 'residual') AS delta_residual,
    avg(df) FILTER (method = 'residual') AS delta_residual_fpr,
    countif(method = 'plain' AND df < 0) AS fewer_alerts,
    countif(method = 'plain' AND df > 0) AS more_alerts,
    countif(method = 'plain' AND df = 0) AS equal_alerts
FROM pairing
GROUP BY ALL
ORDER BY 1, 2, 3;

CREATE VIEW scoring_ablation AS
SELECT
    profile,
    scoring,
    count(*) AS rotations,
    avg(coverage) AS coverage,
    avg(fpr) AS fpr,
    avg(any_hit) AS any_hit,
    avg(auc) AS roc_auc,
    avg(ap) AS average_precision
FROM policies
GROUP BY ALL
ORDER BY 1, 2;

CREATE VIEW proxy_corruption AS
SELECT * FROM performance
WHERE fault <> 'clean';

CREATE VIEW corruption_repetitions AS
SELECT
    fault,
    rate,
    repeat,
    method,
    count(*) AS rotations,
    avg(coverage) AS coverage,
    avg(fpr) AS fpr
FROM program_fits
WHERE fault != 'clean'
GROUP BY ALL
ORDER BY 1, 2, 3, 4;

CREATE VIEW safeguard_recovery AS
SELECT
    scenario,
    recipient,
    seed,
    repeat,
    dc AS gain,
    df AS alert_change,
    reference_coverage,
    coverage
FROM pairing
WHERE method = 'residual'
ORDER BY ALL;

CREATE VIEW guard_decisions AS
SELECT
    scenario,
    recipient,
    seed,
    repeat,
    decision,
    countif(vote = 'strong') AS strong,
    countif(vote = 'weak') AS weak,
    countif(vote NOT IN ('weak', 'strong')) AS vetoes,
    sum(flips) / sum(programs) AS realized_rate
FROM sites
GROUP BY ALL
ORDER BY 1, 2, 3, 4;

CREATE VIEW source_reliability AS
SELECT * FROM sites
ORDER BY 1, 2, 3, 4, sender;

CREATE VIEW sparse_support AS
SELECT
    scenario,
    recipient,
    seed,
    decision,
    sender,
    positives,
    programs,
    applied_mass
FROM sites
WHERE scenario IN ('excluded', 'scarce')
ORDER BY ALL;

CREATE VIEW order_sensitivity AS
SELECT
    scenario,
    recipient,
    seed,
    negative,
    coverage,
    reverse_coverage,
    fpr,
    reverse_fpr,
    false_alarms,
    round(reverse_fpr * negative)::INT AS reversed_alerts
FROM guarded
WHERE fault = 'clean'
ORDER BY 1, 2, 3;

CREATE VIEW source_faults AS
SELECT f.*
FROM (SELECT unnest(fault_rows) f FROM generalization)
ORDER BY 1, 2;

CREATE VIEW calibration_policies AS
SELECT *
FROM policies
ORDER BY profile, scoring, recipient, seed;

CREATE VIEW calibration_sensitivity AS
SELECT * FROM sensitivity
ORDER BY 1, 2, 3, 4;

CREATE VIEW family_support AS
SELECT
    holdout AS family,
    * EXCLUDE (study, holdout)
FROM eligibility
WHERE study = 'family'
ORDER BY 1, 2;

CREATE VIEW cluster_holdouts AS
SELECT
    holdout AS fold,
    * EXCLUDE (study, holdout)
FROM eligibility
WHERE study = 'cluster'
ORDER BY 1, 2;

CREATE VIEW mirai_exclusion AS
SELECT
    e.recipient,
    e.seed,
    e.positive,
    e.negative,
    e.decision,
    e.coverage AS excluded_coverage,
    s.coverage AS scarce_coverage,
    e.fpr AS excluded_fpr,
    s.fpr AS scarce_fpr
FROM guarded e
JOIN guarded s USING (recipient, seed)
WHERE e.scenario = 'excluded' AND s.scenario = 'scarce'
ORDER BY 1, 2;

CREATE VIEW communication_costs AS
SELECT
    "case",
    method,
    recipient,
    seed,
    donor,
    wire AS model_exchange,
    total_bytes,
    release,
    if(
        method = 'forest',
        'tree arrays',
        if(method = 'guarded', 'encoded detector', 'parameter tensors')
    ) AS representation
FROM matched
ORDER BY 1, 2, 3, 4;

CREATE VIEW detector_representation AS
SELECT
    scenario,
    recipient,
    seed,
    release,
    timing.columns AS feature_indices,
    timing.bitmap AS bitmap,
    timing.codes AS codes,
    release - timing.columns - timing.bitmap - timing.codes AS header_and_scale,
    masks,
    donor,
    upload,
    control,
    training_bytes
FROM guarded
CROSS JOIN
    (SELECT host FROM experiment
    )
WHERE timing IS NOT NULL
ORDER BY 1, 2, 3;

CREATE VIEW runtime_measurements AS
SELECT
    scenario,
    recipient,
    seed,
    timing.windows AS windows,
    timing.repeats AS repeats,
    timing.microseconds AS median_batch_us_per_window,
    timing.peak AS peak_traced_bytes,
    'CPU batch scoring and prefixes' AS workload,
    host.platform AS platform,
    host.machine AS architecture,
    host.processors AS logical_cpus,
    host.python AS python,
    host.numpy AS numpy
FROM guarded
CROSS JOIN
    (SELECT host FROM experiment
    )
WHERE timing IS NOT NULL
ORDER BY 1, 2, 3;

CREATE VIEW reference_models AS
WITH variants AS (
    SELECT
        'forest' AS study,
        v.variant.rule || '_' || v.variant.pooling AS variant,
        v.variant.rule AS rule,
        v.variant.pooling AS strategy,
        supported_fits AS rotations,
        v.means AS measures
    FROM (
        SELECT
            supported_fits,
            unnest(variants) v
        FROM read_json_auto('outputs/reports/forests.json')
    )
    UNION ALL
    SELECT
        'federated',
        v.variant.learner || '_' || v.variant.rule,
        v.variant.rule,
        v.variant.learner,
        supported_fits,
        v.means
    FROM (
        SELECT
            supported_fits,
            unnest(variants) v
        FROM read_json_auto('outputs/reports/federated.json')
    )
)

SELECT
    * EXCLUDE (measures),
    measures.population_tail.coverage AS coverage,
    measures.population_tail.false_alerts AS fpr,
    measures.population_tail.any_hit AS any_hit,
    measures.ranking.roc_auc AS roc_auc,
    measures.ranking.average_precision AS average_precision,
    measures.marginal.coverage AS marginal_coverage,
    measures.marginal.false_alerts AS marginal_fpr,
    'reference grid' AS protocol
FROM variants
ORDER BY study, variant;

CREATE VIEW experimental_settings AS
SELECT
    substr(fullkey, 3) AS parameter,
    atom AS setting
FROM json_tree(getvariable('study'))
WHERE
    atom IS NOT NULL AND parent IS NOT NULL
    AND regexp_matches(
        fullkey,
        '^\$\.(split|calibration|compact|residual|generalization|'
        || 'faults|evaluation|contract|calibration_curve)\.[a-z_]+$'
    );

CREATE VIEW baseline_settings AS
SELECT
    key AS parameter,
    atom AS setting
FROM json_each(getvariable('study'), '$.baselines');

CREATE VIEW protocol_comparison AS
SELECT
    'Main' AS protocol,
    scenario AS condition,
    count(*) AS fits,
    count(DISTINCT rotation) AS rotations,
    min(cal) AS min_cal,
    max(cal) AS max_cal
FROM guarded
GROUP BY ALL
UNION ALL
SELECT
    'Matched',
    "case",
    count(*),
    count(DISTINCT rotation),
    min(cal),
    max(cal)
FROM baseline_fits
GROUP BY ALL
UNION ALL
SELECT
    'Donor',
    study,
    count(*),
    countif(supported = 1),
    min(calibration),
    max(calibration)
FROM eligibility
GROUP BY ALL
ORDER BY 1, 2;

CREATE VIEW round_metrics AS
SELECT
    "case",
    recipient,
    seed,
    method,
    step,
    c.coverage AS coverage,
    c.fpr AS fpr,
    c.threshold AS threshold,
    c.wire + donor AS training_bytes
FROM (
    SELECT
        "case",
        recipient,
        seed,
        method,
        donor,
        unnest(checkpoints) c,
        generate_subscripts(checkpoints, 1) step
    FROM baseline_fits
    WHERE method != 'forest'
)
ORDER BY 1, 2, 3, 4, 5;

CREATE VIEW weighting_by_target AS
SELECT
    scenario,
    recipient,
    method,
    count(*) AS pairs,
    avg(dc) AS delta_coverage,
    avg(df) AS delta_fpr,
    countif(dc > 0) AS wins,
    countif(dc = 0) AS ties,
    countif(dc < 0) AS losses,
    countif(dc >= 0 AND df <= 0 AND dc > df) AS dominates,
    countif(dc <= 0 AND df >= 0 AND df > dc) AS dominated,
    countif(dc = 0 AND df = 0) AS equal,
    countif(dc * df > 0) AS tradeoffs
FROM pairing
GROUP BY ALL
ORDER BY 1, 2, 3;
