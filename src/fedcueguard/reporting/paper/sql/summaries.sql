CREATE VIEW summary_dataset_summary AS
SELECT
    armname(architecture),
    num(programs),
    num(benign),
    num(malicious),
    num(mirai),
    num(components)
FROM dataset_summary;

CREATE VIEW summary_family_distribution AS
SELECT
    family,
    num(arm),
    num(mips),
    num(mipsel),
    num(x86),
    num(programs),
    pct(share)
FROM family_distribution;

CREATE VIEW summary_component_statistics AS
SELECT
    replace(
        replace(replace(replace(members, 'mipsel', 'MIPSel'), 'mips', 'MIPS'), 'arm', 'ARM'),
        '+',
        ' / '
    ),
    num(components),
    num(programs_total),
    median_size::varchar,
    num(largest)
FROM component_statistics;

CREATE VIEW summary_split_summary AS
SELECT
    armname(recipient),
    seed::varchar,
    num(training),
    num(adaptation),
    num(calibration),
    num(test),
    num(benign),
    num(positive),
    num(mirai)
FROM split_summary;

CREATE VIEW summary_rotation_support AS
SELECT
    armname(recipient),
    seed::varchar,
    num(benign_calibration),
    num(benign),
    num(positive),
    if(supported, 'None', shortfall)
FROM rotation_support;

CREATE VIEW summary_experimental_settings AS
SELECT
    replace(replace(parameter, '_', ' '), '.', ' / '),
    setting::varchar
FROM experimental_settings
WHERE
    parameter IN (
        'calibration.alert_rate',
        'calibration.excess_probability',
        'compact.teacher_folds',
        'compact.first_layout',
        'compact.level_bits',
        'compact.cell_bits',
        'compact.cycles',
        'contract.windows_per_program',
        'evaluation.support_minimum',
        'split.similarity',
        'residual.floor',
        'residual.logistic_c',
        'faults.repetitions',
        'calibration_curve.draws'
    )
ORDER BY 1;

CREATE VIEW summary_baseline_settings AS
SELECT
    replace(parameter, '_', ' '),
    setting::varchar
FROM baseline_settings
ORDER BY 1;

CREATE VIEW summary_protocol_comparison AS
SELECT
    protocol,
    if(protocol = 'Donor', condition, scenario_name(condition)),
    num(fits),
    num(rotations),
    num(min_cal),
    num(max_cal)
FROM protocol_comparison
ORDER BY 1, 2;

CREATE VIEW export_program_fits AS
SELECT * EXCLUDE (trace, evidence, timing, idx) FROM program_fits
ORDER BY idx;

CREATE VIEW export_baseline_fits AS
SELECT * EXCLUDE (evidence, checkpoints) FROM baseline_fits
ORDER BY 1, 2, 3, 4;

CREATE VIEW summary_performance AS
SELECT
    scenario_name(condition_id("case", fault, rate)),
    modelname(method),
    num(rows),
    pct(coverage),
    pct(min_coverage),
    pct(fpr),
    pct(max_fpr)
FROM performance
ORDER BY scen(condition_id("case", fault, rate)), method;

CREATE VIEW summary_matched_baselines AS
SELECT
    scenario_name("case"),
    modelname(method),
    num(rows),
    if(coverage = max(coverage) OVER (PARTITION BY "case"), '!', '') || pct(coverage),
    if(fpr = min(fpr) OVER (PARTITION BY "case"), '!', '') || pct(fpr),
    if(any_hit = max(any_hit) OVER (PARTITION BY "case"), '!', '') || pct(any_hit),
    num(release)
FROM matched_baselines
ORDER BY "case", model_order(method);

CREATE VIEW summary_architecture_performance AS
SELECT
    scenario_name("case"),
    modelname(method),
    coalesce(pct(max(coverage) FILTER (recipient = 'arm')), '--'),
    coalesce(pct(max(coverage) FILTER (recipient = 'mips')), '--'),
    coalesce(pct(max(coverage) FILTER (recipient = 'mipsel')), '--'),
    coalesce(pct(max(coverage) FILTER (recipient = 'x86')), '--')
FROM architecture_performance
GROUP BY "case", method
ORDER BY "case", model_order(method);

CREATE VIEW summary_performance_distribution AS
SELECT
    scenario_name("case"),
    modelname(method),
    pct(minimum),
    pct(q1),
    pct(median),
    pct(q3),
    pct(maximum),
    pct(sd)
FROM performance_distribution
WHERE metric = 'coverage'
ORDER BY "case", model_order(method);

CREATE VIEW summary_worst_case_performance AS
SELECT
    scenario_name(scenario),
    pct(min(coverage)),
    armname(arg_min(recipient, coverage)),
    num(arg_min(positive, coverage)),
    pct(max(fpr)),
    armname(arg_max(recipient, fpr)),
    num(arg_max(negative, fpr))
FROM worst_case_performance
GROUP BY scenario
ORDER BY scen(scenario);

CREATE VIEW summary_paired_method_comparisons AS
SELECT
    scenario_name("case"),
    modelname(comparator),
    num(pairs),
    pct(delta_coverage),
    pct(median_delta),
    num(wins),
    num(ties),
    num(losses)
FROM paired_method_comparisons
WHERE focal = 'guarded'
ORDER BY "case", model_order(comparator);

CREATE VIEW summary_joint_detection_outcomes AS
SELECT
    scenario_name("case"),
    modelname(comparator),
    num(countif(dc >= 0 AND df <= 0 AND dc > df)),
    num(countif(dc <= 0 AND df >= 0 AND df > dc)),
    num(countif(dc * df > 0)),
    num(countif(dc = 0 AND df = 0))
FROM paired
WHERE focal = 'guarded'
GROUP BY "case", comparator
ORDER BY "case", model_order(comparator);

CREATE VIEW summary_detection_endpoints AS
SELECT
    scenario_name("case"),
    modelname(method),
    pct(first_hit),
    pct(coverage),
    pct(any_hit),
    pct(fpr)
FROM detection_endpoints
WHERE fault = 'clean'
ORDER BY 1, 2;

CREATE VIEW summary_weighting_comparison AS
SELECT
    scenario_name(condition_id("case", fault, rate)),
    num(pairs),
    num(same_plain),
    num(same_residual),
    num(wins),
    num(ties),
    num(losses),
    pct(delta_coverage)
FROM weighting_comparison
ORDER BY scen(condition_id("case", fault, rate));

CREATE VIEW summary_scoring_ablation AS
SELECT
    modelname(profile),
    scoring,
    pct(coverage),
    pct(fpr),
    pct(any_hit),
    pct(roc_auc),
    pct(average_precision)
FROM scoring_ablation;

CREATE VIEW summary_proxy_corruption AS
SELECT
    scenario_name(condition_id("case", fault, rate)),
    modelname(method),
    num(rows),
    pct(coverage),
    pct(min_coverage),
    pct(fpr),
    pct(max_fpr)
FROM proxy_corruption;

CREATE VIEW summary_corruption_repetitions AS
SELECT
    scenario_name(fault || round(rate * 100)::int),
    repeat::varchar,
    num(max(rotations)),
    pct(max(coverage) FILTER (method = 'guarded-residual')),
    pct(max(coverage) FILTER (method = 'plain')),
    pct(max(coverage) FILTER (method = 'residual'))
FROM corruption_repetitions
GROUP BY fault, rate, repeat
ORDER BY fault, rate, repeat;

CREATE VIEW summary_safeguard_recovery AS
SELECT
    scenario_name(scenario),
    num(count(*)),
    pct(avg(reference_coverage)),
    pct(avg(coverage)),
    pct(avg(gain)),
    pct(avg(alert_change))
FROM safeguard_recovery
GROUP BY scenario
ORDER BY scen(scenario);

CREATE VIEW summary_guard_decisions AS
SELECT
    scenario_name(scenario),
    num(count(*)),
    num(countif(decision = 'weighted')),
    num(countif(decision = 'counts')),
    num(countif(decision = 'capped')),
    num(countif(vetoes > 0)),
    pct(avg(realized_rate))
FROM guard_decisions
GROUP BY scenario
ORDER BY scen(scenario);

CREATE VIEW summary_source_reliability AS
SELECT
    scenario_name(scenario),
    num(count(*)),
    num(countif(vote = 'strong')),
    num(countif(vote = 'weak')),
    num(countif(vote = 'nonpositive')),
    num(countif(vote = 'constant')),
    num(countif(vote = 'empty'))
FROM sites
GROUP BY scenario
ORDER BY scen(scenario);

CREATE VIEW summary_sparse_support AS
SELECT
    armname(recipient),
    seed::varchar,
    armname(sender),
    num(programs),
    num(positives),
    num(applied_mass)
FROM sparse_support
WHERE decision = 'capped';

CREATE VIEW summary_order_sensitivity AS
SELECT
    scenario_name(scenario),
    pct(avg(coverage)),
    pct(avg(reverse_coverage)),
    pct(avg(fpr)),
    pct(avg(reverse_fpr)),
    pct(max(fpr)),
    pct(max(reverse_fpr))
FROM order_sensitivity
GROUP BY scenario
ORDER BY scen(scenario);

CREATE VIEW summary_source_faults AS
SELECT
    replace(kind, '_', ' '),
    pct(rate),
    pct(ungated_coverage),
    pct(screened_coverage),
    pct(fallback_rate)
FROM source_faults;

CREATE VIEW summary_calibration_policies AS
SELECT
    modelname(profile),
    scoring,
    pct(avg(marginal_coverage)),
    pct(avg(marginal_fpr)),
    pct(avg(coverage)),
    pct(avg(fpr))
FROM policies
GROUP BY profile, scoring
ORDER BY profile, scoring;

CREATE VIEW summary_calibration_sensitivity AS
SELECT
    scenario_name(scenario),
    num(samples),
    num(max(draws)),
    num(count(*)),
    pct(avg(coverage)),
    pct(avg(fpr))
FROM sensitivity
GROUP BY scenario, samples
ORDER BY scen(scenario), samples;

CREATE VIEW summary_family_support AS
SELECT
    family,
    armname(recipient),
    num(calibration),
    num(positive),
    num(negative),
    if(status = 'eligible', 'Eligible', if(supported = 1, 'No tail', 'Shortfall')),
    coalesce(pct(matched_coverage), '--'),
    coalesce(pct(coverage), '--'),
    coalesce(pct(fpr), '--')
FROM family_support;

CREATE VIEW summary_cluster_holdouts AS
SELECT
    fold,
    armname(recipient),
    num(calibration),
    num(positive),
    num(negative),
    if(status = 'eligible', 'Eligible', if(supported = 1, 'No tail', 'Shortfall')),
    coalesce(pct(matched_coverage), '--'),
    coalesce(pct(coverage), '--'),
    coalesce(pct(fpr), '--')
FROM cluster_holdouts;

CREATE VIEW summary_mirai_exclusion AS
SELECT
    armname(recipient),
    num(count(*)),
    pct(avg(excluded_coverage)),
    pct(avg(scarce_coverage)),
    pct(avg(excluded_fpr)),
    pct(avg(scarce_fpr))
FROM mirai_exclusion
GROUP BY recipient
ORDER BY recipient;

CREATE VIEW summary_reference_models AS
SELECT
    study,
    strategy_label(strategy),
    num(count(*)),
    pct(min(coverage)),
    pct(median(coverage)),
    pct(max(coverage)),
    pct(median(fpr))
FROM reference_models
GROUP BY study, strategy
ORDER BY 1, 2;

CREATE VIEW summary_communication_costs AS
SELECT
    modelname(method),
    num(avg(donor)),
    num(avg(model_exchange)),
    num(avg(total_bytes)),
    num(avg(release))
FROM communication_costs
WHERE "case" = 'clean'
GROUP BY method
ORDER BY model_order(method);

CREATE VIEW summary_detector_representation AS
SELECT
    scenario_name(scenario),
    num(avg(feature_indices)),
    num(avg(bitmap)),
    num(avg(codes)),
    num(avg(header_and_scale)),
    num(avg(release))
FROM detector_representation
GROUP BY scenario
ORDER BY scen(scenario);

CREATE VIEW summary_runtime_measurements AS
SELECT
    scenario_name(scenario),
    num(count(*)),
    num(max(repeats)),
    num(avg(windows)),
    printf('%.3f', avg(median_batch_us_per_window)),
    printf('%.2f', avg(peak_traced_bytes) / 1048576)
FROM runtime_measurements
GROUP BY scenario
ORDER BY scen(scenario);

CREATE VIEW summary_round_metrics AS
SELECT
    scenario_name("case"),
    modelname(method),
    num(max(step)),
    pct(arg_min(cov, step)),
    pct(arg_max(cov, step)),
    pct(arg_min(alerts, step)),
    pct(arg_max(alerts, step))
FROM (SELECT
    "case",
    method,
    step,
    avg(coverage) cov,
    avg(fpr) alerts
FROM round_metrics
GROUP BY ALL)
GROUP BY "case", method
ORDER BY "case", model_order(method);

CREATE VIEW summary_weighting_by_target AS
SELECT
    scenario_name(scenario),
    armname(recipient),
    num(pairs),
    num(wins),
    num(ties),
    num(losses),
    pct(delta_coverage),
    pct(delta_fpr)
FROM weighting_by_target
WHERE method = 'plain' AND scenario IN ('standard', 'excluded', 'scarce')
ORDER BY scen(scenario), recipient;
