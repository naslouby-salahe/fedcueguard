CREATE VIEW plot_residual_weights AS
WITH points AS (
    SELECT
        i / 100 AS p,
        json_extract(getvariable('study'), '$.residual.floor')::double AS f
    FROM range(101) t (i)
)

SELECT
    p,
    f + (1 - p) ^ 2,
    'Positive',
    ''
FROM points
UNION ALL
SELECT
    p,
    f + p ^ 2,
    'Negative',
    ''
FROM points
UNION ALL
SELECT
    p,
    1,
    'Counts',
    ''
FROM points;

CREATE VIEW plot_prefix_scores AS
WITH r AS (
    SELECT evidence FROM guarded
    WHERE scenario = 'standard'
    ORDER BY recipient, seed LIMIT 1
),

s AS (
    SELECT
        generate_subscripts(evidence.example, 1) i,
        unnest(evidence.example) p,
        evidence.threshold AS cut
    FROM r
)

SELECT
    i,
    p,
    'Prefix mean',
    ''
FROM s
UNION ALL
SELECT
    i,
    cut,
    'Cutoff',
    ''
FROM s;

CREATE VIEW plot_architecture_counts AS
SELECT
    benign,
    row_number() OVER (ORDER BY architecture) - 1 - .09,
    'Benign',
    ''
FROM dataset_summary
UNION ALL
SELECT
    malicious,
    row_number() OVER (ORDER BY architecture) - 1 + .09,
    'Malicious',
    ''
FROM dataset_summary;

CREATE VIEW plot_malware_families AS
SELECT
    programs,
    row_number() OVER (ORDER BY programs DESC) - 1,
    '',
    ''
FROM family_distribution
WHERE family <> 'Benign';

CREATE VIEW plot_component_sizes AS
SELECT DISTINCT
    programs,
    100 * cume_dist() OVER (ORDER BY programs),
    '',
    ''
FROM population_groups
ORDER BY 1;

CREATE VIEW plot_architecture_overlap AS
SELECT
    dense_rank() OVER (ORDER BY a.architecture) - 1,
    dense_rank() OVER (ORDER BY b.architecture) - 1,
    log10(1 + count(DISTINCT component))::varchar,
    num(count(DISTINCT component))
FROM population a
JOIN population b USING (component)
GROUP BY a.architecture, b.architecture;

CREATE VIEW plot_evaluation_support_1 AS
SELECT
    median(benign_calibration),
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1,
    '',
    min(benign_calibration) || '|' || max(benign_calibration)
FROM rotation_support
GROUP BY recipient;

CREATE VIEW plot_evaluation_support_2 AS
SELECT
    median(benign),
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1,
    '',
    min(benign) || '|' || max(benign)
FROM rotation_support
GROUP BY recipient;

CREATE VIEW plot_evaluation_support_3 AS
SELECT
    median(positive),
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1,
    '',
    min(positive) || '|' || max(positive)
FROM rotation_support
GROUP BY recipient;

CREATE VIEW plot_family_support AS
SELECT
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1,
    dense_rank() OVER (ORDER BY family) - 1,
    if(calibrated, '2', supported::varchar),
    positive || if(calibrated, ' T', if(supported = 1, ' R', ' -'))
FROM family_support;

CREATE VIEW plot_cluster_holdouts AS
SELECT
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1,
    dense_rank() OVER (ORDER BY fold) - 1,
    if(calibrated, '2', supported::varchar),
    positive || if(calibrated, ' T', if(supported = 1, ' R', ' -'))
FROM cluster_holdouts;

CREATE VIEW plot_clean_performance_1 AS
SELECT
    coverage * 100,
    model_order(method)
    - 1
    + (list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1 - 2) * .15
    + ((seed - avg(seed) OVER (PARTITION BY recipient)) * 0.061) * .45,
    armname(recipient),
    ''
FROM matched
WHERE "case" = 'clean'
ORDER BY recipient;

CREATE VIEW plot_clean_performance_2 AS
SELECT
    fpr * 100,
    model_order(method)
    - 1
    + (list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1 - 2) * .15
    + ((seed - avg(seed) OVER (PARTITION BY recipient)) * 0.061) * .45,
    armname(recipient),
    ''
FROM matched
WHERE "case" = 'clean'
ORDER BY recipient;

CREATE VIEW plot_detection_tradeoff_1 AS
SELECT
    fpr * 100,
    coverage * 100,
    modelname(method),
    ''
FROM matched_baselines
WHERE "case" = 'clean'
ORDER BY model_order(method);

CREATE VIEW plot_detection_tradeoff_2 AS
SELECT
    fpr * 100,
    coverage * 100,
    modelname(method),
    ''
FROM matched_baselines
WHERE "case" = 'iid10'
ORDER BY model_order(method);

CREATE VIEW plot_detection_tradeoff_3 AS
SELECT
    fpr * 100,
    coverage * 100,
    modelname(method),
    ''
FROM matched_baselines
WHERE "case" = 'excluded'
ORDER BY model_order(method);

CREATE VIEW plot_paired_gains_1 AS
SELECT
    dc * 100,
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 2
    + (seed - avg(seed) OVER (PARTITION BY recipient)) * 0.137,
    '',
    ''
FROM pairing
WHERE scenario = 'standard' AND method = 'plain';

CREATE VIEW plot_paired_gains_2 AS
SELECT
    dc * 100,
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 1
    + (seed - avg(seed) OVER (PARTITION BY recipient)) * 0.137,
    '',
    ''
FROM pairing
WHERE scenario = 'excluded' AND method = 'plain';

CREATE VIEW plot_forest_contrasts_1 AS
SELECT
    df * 100,
    dc * 100,
    armname(recipient),
    ''
FROM paired
WHERE focal = 'guarded' AND comparator = 'forest' AND "case" = 'clean'
ORDER BY recipient;

CREATE VIEW plot_forest_contrasts_2 AS
SELECT
    df * 100,
    dc * 100,
    armname(recipient),
    ''
FROM paired
WHERE focal = 'guarded' AND comparator = 'forest' AND "case" = 'iid10'
ORDER BY recipient;

CREATE VIEW plot_forest_contrasts_3 AS
SELECT
    df * 100,
    dc * 100,
    armname(recipient),
    ''
FROM paired
WHERE focal = 'guarded' AND comparator = 'forest' AND "case" = 'excluded'
ORDER BY recipient;

CREATE VIEW plot_target_performance_1 AS
SELECT
    coverage * 100,
    model_order(method)
    - 1
    + (list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1 - 1.5) * .15,
    armname(recipient),
    ''
FROM architecture_performance
WHERE "case" = 'clean'
ORDER BY recipient;

CREATE VIEW plot_target_performance_2 AS
SELECT
    coverage * 100,
    model_order(method)
    - 1
    + (list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1 - 1.5) * .15,
    armname(recipient),
    ''
FROM architecture_performance
WHERE "case" = 'iid10'
ORDER BY recipient;

CREATE VIEW plot_target_performance_3 AS
SELECT
    coverage * 100,
    model_order(method)
    - 1
    + (list_position(['arm', 'mips', 'mipsel', 'x86'], recipient) - 1 - 1.5) * .15,
    armname(recipient),
    ''
FROM architecture_performance
WHERE "case" = 'excluded'
ORDER BY recipient;

CREATE VIEW plot_rotation_dispersion AS
SELECT
    median * 100,
    model_order(method)
    - 1
    + CASE "case" WHEN 'clean' THEN -.22 WHEN 'excluded' THEN .22 ELSE 0 END,
    scenario_name("case"),
    (q1 * 100) || '|' || (q3 * 100)
FROM performance_distribution
WHERE metric = 'coverage'
ORDER BY list_position(['clean', 'iid10', 'excluded'], "case");

CREATE VIEW plot_extremes_1 AS
SELECT
    avg(coverage) * 100,
    scen(scenario) - 1,
    '',
    (avg(coverage) * 100) || '|' || (min(coverage) * 100)
FROM guarded
GROUP BY scenario;

CREATE VIEW plot_extremes_2 AS
SELECT
    avg(fpr) * 100,
    scen(scenario) - 1,
    '',
    (avg(fpr) * 100) || '|' || (max(fpr) * 100)
FROM guarded
GROUP BY scenario;

CREATE VIEW plot_detection_endpoints AS
SELECT
    v * 100,
    list_position(['standard', 'excluded', 'scarce'], "case")
    - 1
    + CASE m WHEN 'first_hit' THEN -.19 WHEN 'coverage' THEN 0 ELSE .19 END,
    CASE m WHEN 'first_hit' THEN 'First' WHEN 'any_hit' THEN 'Any hit' ELSE 'Coverage' END,
    ''
FROM (UNPIVOT detection_endpoints ON first_hit, coverage, any_hit INTO NAME m VALUE v)
WHERE fault = 'clean' AND method = 'guarded-residual'
ORDER BY 2;

CREATE VIEW plot_scoring_ablation_1 AS
SELECT
    coverage * 100,
    list_position(['prefix', 'resettable', 'raw'], scoring) - 1,
    '',
    ''
FROM scoring_ablation
WHERE profile = 'guarded-residual';

CREATE VIEW plot_scoring_ablation_2 AS
SELECT
    any_hit * 100,
    list_position(['prefix', 'resettable', 'raw'], scoring) - 1,
    '',
    ''
FROM scoring_ablation
WHERE profile = 'guarded-residual';

CREATE VIEW plot_scoring_ablation_3 AS
SELECT
    fpr * 100,
    list_position(['prefix', 'resettable', 'raw'], scoring) - 1,
    '',
    ''
FROM scoring_ablation
WHERE profile = 'guarded-residual';

CREATE VIEW plot_reference_grid_1 AS
SELECT
    100 * fpr,
    100 * coverage,
    strategy_label(strategy),
    ''
FROM reference_models
WHERE study = 'forest'
ORDER BY strategy;

CREATE VIEW plot_reference_grid_2 AS
SELECT
    100 * fpr,
    100 * coverage,
    strategy_label(strategy),
    ''
FROM reference_models
WHERE study = 'federated'
ORDER BY strategy;

CREATE VIEW plot_independent_corruption_1 AS
SELECT
    rate * 100,
    100 * coverage,
    modelname(method),
    ''
FROM performance
WHERE "case" = 'standard' AND fault IN ('clean', 'iid') AND method != 'traffic'
ORDER BY CASE method WHEN 'plain' THEN 0 WHEN 'residual' THEN 1 ELSE 2 END, rate;

CREATE VIEW plot_independent_corruption_2 AS
SELECT
    rate * 100,
    100 * fpr,
    modelname(method),
    ''
FROM performance
WHERE "case" = 'standard' AND fault IN ('clean', 'iid') AND method != 'traffic'
ORDER BY CASE method WHEN 'plain' THEN 0 WHEN 'residual' THEN 1 ELSE 2 END, rate;

CREATE VIEW plot_clustered_corruption_1 AS
SELECT
    rate * 100,
    100 * coverage,
    modelname(method),
    ''
FROM performance
WHERE "case" = 'standard' AND fault IN ('clean', 'cluster') AND method != 'traffic'
ORDER BY CASE method WHEN 'plain' THEN 0 WHEN 'residual' THEN 1 ELSE 2 END, rate;

CREATE VIEW plot_clustered_corruption_2 AS
SELECT
    rate * 100,
    100 * fpr,
    modelname(method),
    ''
FROM performance
WHERE "case" = 'standard' AND fault IN ('clean', 'cluster') AND method != 'traffic'
ORDER BY CASE method WHEN 'plain' THEN 0 WHEN 'residual' THEN 1 ELSE 2 END, rate;

CREATE VIEW plot_safeguard_recovery AS
SELECT
    100 * avg(gain),
    scen(scenario) - 1,
    '',
    (100 * min(gain)) || '|' || (100 * max(gain))
FROM safeguard_recovery
GROUP BY scenario;

CREATE VIEW plot_detector_equivalence AS
SELECT
    100 * avg(identical::int),
    scen(scenario) - 1 + if(method = 'plain', -.1, .1),
    modelname(method),
    ''
FROM pairing
WHERE method IN ('residual', 'plain')
GROUP BY scenario, method
ORDER BY method;

CREATE VIEW plot_source_separation AS
SELECT
    d,
    scen(scenario)
    - 1
    + if(m = 'ordinary', -.13, .13)
    + .12
    * (
        percent_rank() OVER (PARTITION BY m, scenario ORDER BY seed, recipient, repeat, sender) - .5
    ),
    if(m = 'ordinary', 'Ordinary', 'Weighted'),
    ''
FROM (UNPIVOT sites ON ordinary, weighted INTO NAME m VALUE d)
ORDER BY m;

CREATE VIEW decision_counts AS
SELECT
    scenario,
    count(*) total,
    countif(decision = 'weighted') weighted,
    countif(decision = 'counts') counts,
    countif(decision = 'capped') capped,
    countif(vetoes > 0) veto
FROM guard_decisions
GROUP BY scenario;

CREATE VIEW plot_guard_decisions AS
SELECT
    list_position(['weighted', 'counts', 'capped', 'veto'], k) - 1,
    scen(scenario) - 1,
    (v * 2 / total)::varchar,
    num(v)
FROM (UNPIVOT decision_counts ON weighted, counts, capped, veto INTO NAME k VALUE v);

CREATE VIEW plot_capped_mass AS
SELECT
    mass,
    dense_rank() OVER (ORDER BY seed, sender) - 1 + if(m = 'positives', -.1, .1),
    if(m = 'positives', 'Before', 'After'),
    ''
FROM (UNPIVOT sparse_support ON positives, applied_mass INTO NAME m VALUE mass)
WHERE decision = 'capped'
ORDER BY m DESC;

CREATE VIEW labels_capped_mass AS
SELECT seed || ' / ' || armname(sender)
FROM sparse_support
WHERE decision = 'capped'
GROUP BY seed, sender
ORDER BY seed, sender;

CREATE VIEW plot_matched_scarcity_1 AS
SELECT
    100 * (excluded_coverage - scarce_coverage),
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 1
    + (seed - avg(seed) OVER (PARTITION BY recipient)) * 0.137,
    '',
    ''
FROM mirai_exclusion;

CREATE VIEW plot_matched_scarcity_2 AS
SELECT
    100 * (excluded_fpr - scarce_fpr),
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 1
    + (seed - avg(seed) OVER (PARTITION BY recipient)) * 0.137,
    '',
    ''
FROM mirai_exclusion;

CREATE VIEW paired_order AS
SELECT
    *,
    reverse_fpr AS reversed_rate
FROM order_sensitivity;

CREATE VIEW plot_order_sensitivity_1 AS
SELECT
    100 * v,
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 2
    + (seed - avg(seed) OVER (PARTITION BY recipient)) * 0.17,
    if(m = 'fpr', 'Sampled', 'Reversed'),
    (if(m = 'fpr', 100 * reversed_rate, 100 * v))::varchar
FROM (UNPIVOT paired_order ON fpr, reverse_fpr INTO NAME m VALUE v)
WHERE scenario = 'standard'
ORDER BY m;

CREATE VIEW plot_order_sensitivity_2 AS
SELECT
    100 * v,
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 1
    + (seed - avg(seed) OVER (PARTITION BY recipient)) * 0.17,
    if(m = 'fpr', 'Sampled', 'Reversed'),
    (if(m = 'fpr', 100 * reversed_rate, 100 * v))::varchar
FROM (UNPIVOT paired_order ON fpr, reverse_fpr INTO NAME m VALUE v)
WHERE scenario = 'excluded'
ORDER BY m;

CREATE VIEW plot_order_sensitivity_3 AS
SELECT
    100 * v,
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 1
    + (seed - avg(seed) OVER (PARTITION BY recipient)) * 0.17,
    if(m = 'fpr', 'Sampled', 'Reversed'),
    (if(m = 'fpr', 100 * reversed_rate, 100 * v))::varchar
FROM (UNPIVOT paired_order ON fpr, reverse_fpr INTO NAME m VALUE v)
WHERE scenario = 'scarce'
ORDER BY m;

CREATE VIEW plot_source_faults AS
SELECT
    v * 100,
    dense_rank() OVER (ORDER BY kind, rate) - 1 + if(m = 'screened_coverage', -.1, .1),
    if(m = 'screened_coverage', 'Screened', 'Ungated'),
    ''
FROM (UNPIVOT source_faults ON ungated_coverage, screened_coverage INTO NAME m VALUE v)
ORDER BY m;

CREATE VIEW plot_calibration_policies_1 AS
SELECT
    avg(v) * 100,
    list_position(['prefix', 'resettable', 'raw'], scoring) - 1 + if(m = 'coverage', -.1, .1),
    if(m = 'coverage', 'Tail', 'Marginal'),
    ''
FROM (UNPIVOT policies ON coverage, marginal_coverage INTO NAME m VALUE v)
WHERE profile = 'guarded-residual'
GROUP BY scoring, m
ORDER BY m;

CREATE VIEW plot_calibration_policies_2 AS
SELECT
    avg(v) * 100,
    list_position(['prefix', 'resettable', 'raw'], scoring) - 1 + if(m = 'fpr', -.1, .1),
    if(m = 'fpr', 'Tail', 'Marginal'),
    ''
FROM (UNPIVOT policies ON fpr, marginal_fpr INTO NAME m VALUE v)
WHERE profile = 'guarded-residual'
GROUP BY scoring, m
ORDER BY m;

CREATE VIEW plot_calibration_size_1 AS
SELECT
    samples,
    avg(coverage) * 100,
    scenario_name(scenario),
    ''
FROM
    (
        SELECT *
        FROM sensitivity
        QUALIFY
            max(samples) OVER (PARTITION BY scenario, seed, recipient)
            = (SELECT max(samples) FROM sensitivity)
    )
GROUP BY scenario, samples
ORDER BY scen(scenario), samples;

CREATE VIEW plot_calibration_size_2 AS
SELECT
    samples,
    avg(fpr) * 100,
    scenario_name(scenario),
    ''
FROM
    (
        SELECT *
        FROM sensitivity
        QUALIFY
            max(samples) OVER (PARTITION BY scenario, seed, recipient)
            = (SELECT max(samples) FROM sensitivity)
    )
GROUP BY scenario, samples
ORDER BY scen(scenario), samples;

CREATE VIEW plot_holdout_performance_1 AS
SELECT
    100 * v,
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 1
    + if(m = 'coverage', .14, -.14)
    + ((row_number() OVER (PARTITION BY recipient, m ORDER BY holdout) - 1) * .05),
    if(m = 'coverage', 'Tail', 'Rank'),
    ''
FROM (UNPIVOT eligibility ON matched_coverage, coverage INTO NAME m VALUE v)
WHERE study = 'family'
ORDER BY m;

CREATE VIEW plot_holdout_performance_2 AS
SELECT
    100 * v,
    list_position(['arm', 'mips', 'mipsel', 'x86'], recipient)
    - 1
    + if(m = 'coverage', .14, -.14)
    + ((row_number() OVER (PARTITION BY recipient, m ORDER BY holdout) - 1) * .05),
    if(m = 'coverage', 'Tail', 'Rank'),
    ''
FROM (UNPIVOT eligibility ON matched_coverage, coverage INTO NAME m VALUE v)
WHERE study = 'cluster'
ORDER BY m;

CREATE VIEW plot_threshold_curves AS
WITH ranks AS (
    SELECT
        scenario,
        recipient,
        seed,
        score,
        sum((benign = 0)::int) OVER w AS tp,
        sum(benign) OVER w AS fp,
        sum((benign = 0)::int) OVER u AS pos,
        sum(benign) OVER u AS neg
    FROM detector_scores
    WHERE scenario IN ('standard', 'excluded', 'scarce') WINDOW
        w AS (PARTITION BY scenario, recipient, seed ORDER BY score DESC),
        u AS (PARTITION BY scenario, recipient, seed)
),

r AS (
    SELECT
        scenario,
        recipient,
        seed,
        ceil(100 * fp / neg) AS i,
        max(tp / pos) tpr
    FROM ranks
    GROUP BY ALL
),

grid AS (
    SELECT DISTINCT
        scenario,
        recipient,
        seed,
        i
    FROM ranks CROSS JOIN range(101) t (i)
),

points AS (
    SELECT
        scenario,
        recipient,
        seed,
        i,
        coalesce(max(tpr) OVER (PARTITION BY scenario, recipient, seed ORDER BY i), 0) tpr
    FROM grid LEFT JOIN r USING (scenario, recipient, seed, i)
)

SELECT
    i,
    100 * avg(tpr),
    scenario_name(scenario),
    ''
FROM points
GROUP BY scenario, i
ORDER BY scen(scenario), i;

CREATE VIEW plot_representation_tradeoff_1 AS
SELECT
    release / 1000,
    coverage * 100,
    modelname(method),
    ''
FROM matched_baselines
WHERE "case" = 'clean'
ORDER BY model_order(method);

CREATE VIEW plot_representation_tradeoff_2 AS
SELECT
    release / 1000,
    fpr * 100,
    modelname(method),
    ''
FROM matched_baselines
WHERE "case" = 'clean'
ORDER BY model_order(method);

CREATE VIEW plot_communication AS
SELECT
    total_bytes / 1000,
    model_order(method) - 1,
    '',
    ''
FROM matched_baselines
WHERE "case" = 'clean';

CREATE VIEW plot_byte_breakdown_1 AS
SELECT
    avg(v),
    list_position(['upload', 'donor', 'masks', 'control'], m) - 1,
    '',
    ''
FROM (UNPIVOT detector_representation ON upload, donor, masks, control INTO NAME m VALUE v)
WHERE scenario = 'standard'
GROUP BY m;

CREATE VIEW plot_byte_breakdown_2 AS
SELECT
    avg(v),
    list_position(['codes', 'bitmap', 'feature_indices', 'header_and_scale'], m) - 1,
    '',
    ''
FROM
    (
        UNPIVOT detector_representation ON codes,
        bitmap,
        feature_indices,
        header_and_scale INTO NAME m VALUE v
    )
WHERE scenario = 'standard'
GROUP BY m;

CREATE VIEW plot_inference_resources_1 AS
SELECT
    median_batch_us_per_window,
    list_position(['standard', 'excluded', 'scarce'], scenario)
    - 1
    + .4 * (percent_rank() OVER (PARTITION BY scenario ORDER BY recipient, seed) - .5),
    '',
    ''
FROM runtime_measurements;

CREATE VIEW plot_inference_resources_2 AS
SELECT
    peak_traced_bytes / 1048576,
    list_position(['standard', 'excluded', 'scarce'], scenario)
    - 1
    + .4 * (percent_rank() OVER (PARTITION BY scenario ORDER BY recipient, seed) - .5),
    '',
    ''
FROM runtime_measurements;

CREATE VIEW plot_control_rounds_1 AS
SELECT
    step,
    100 * avg(coverage),
    modelname(method),
    ''
FROM round_metrics
WHERE "case" = 'clean'
GROUP BY method, step
ORDER BY model_order(method), step;

CREATE VIEW plot_control_rounds_2 AS
SELECT
    step,
    100 * avg(fpr),
    modelname(method),
    ''
FROM round_metrics
WHERE "case" = 'clean'
GROUP BY method, step
ORDER BY model_order(method), step;
