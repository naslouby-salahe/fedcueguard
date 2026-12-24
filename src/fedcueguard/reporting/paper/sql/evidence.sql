-- The unit of a fit is one method on one recipient, seed and mask.
CREATE TEMP TABLE experiment AS
SELECT *
FROM read_json_auto('outputs/reports/programs.json', maximum_object_size = 134217728);

CREATE TEMP TABLE population AS
SELECT p.*
FROM
    (SELECT unnest(population) p FROM experiment
    );

CREATE TEMP TABLE program_fits AS
SELECT
    f.condition."case" AS "case",
    f.condition.fault AS fault,
    f.condition.rate AS rate,
    f.condition.repeat AS repeat,
    f.rotation.recipient AS recipient,
    f.rotation.seed AS seed,
    f.method,
    f.calibration_runs AS cal,
    f.positive_runs AS positive,
    f.benign_runs AS negative,
    f.coverage,
    f.fpr,
    f.first_window_hit,
    f.any_hit,
    f.reverse_coverage,
    f.reverse_fpr,
    f.detector_bytes AS release,
    f.training_bytes,
    f.detector_sha256 AS sha256,
    f.evidence.threshold AS threshold,
    round(f.benign_runs * f.fpr)::INT AS false_alarms,
    round(f.positive_runs * f.any_hit)::INT AS detected,
    'prefix' AS scoring,
    f.training.masks AS masks,
    f.training.donor AS donor,
    f.training.upload AS upload,
    f.training.control AS control,
    if(f.method = 'guarded-residual', f.training.decision.mode, NULL) AS decision,
    concat(recipient, '-', seed) AS rotation,
    getvariable('layout') AS layout,
    'population_tail' AS calibration_policy,
    f.training AS trace,
    f.evidence AS evidence,
    f.timing AS timing,
    idx
FROM (
    SELECT
        unnest(fits) f,
        generate_subscripts(fits, 1) idx
    FROM experiment
);

CREATE TEMP TABLE guarded AS
SELECT
    *,
    CASE WHEN fault = 'clean' THEN "case" ELSE fault || round(rate * 100)::INT END AS scenario
FROM program_fits
WHERE method = 'guarded-residual';

CREATE TEMP TABLE cohorts AS
SELECT
    a.* EXCLUDE (num),
    c.* EXCLUDE (num)
FROM (
    SELECT
        "case",
        recipient,
        seed,
        row_number() OVER (ORDER BY idx) num
    FROM guarded
    WHERE fault = 'clean'
) a
JOIN (
    SELECT
        unnest(cohorts) c,
        generate_subscripts(cohorts, 1) num
    FROM experiment
) b USING (num),
    LATERAL (
        SELECT
            b.c.names AS names,
            b.c.families AS families,
            b.c.lengths AS lengths,
            b.c.benign AS benign,
            b.num AS num
    ) c;

CREATE TEMP TABLE baseline_fits AS
SELECT
    f."case" AS "case",
    f.method,
    g.recipient,
    g.seed,
    f.coverage,
    f.fpr,
    f.release,
    f.wire,
    round(f.fpr * g.negative)::INT AS false_alarms,
    round(f.evidence.any_hit * g.positive)::INT AS detected,
    f.donor,
    f.wire + f.donor AS total_bytes,
    g.cal,
    g.positive,
    g.negative,
    g.rate,
    g.repeat,
    f.evidence.threshold AS threshold,
    f.evidence.first_rate AS first_window_hit,
    f.evidence.any_hit AS any_hit,
    'prefix' AS scoring,
    if(f.method = 'forest', 1, rounds) AS rounds,
    'population_tail' AS calibration_policy,
    g.rotation,
    f.checkpoints AS checkpoints,
    f.evidence AS evidence
FROM (
    SELECT
        unnest(fits) f,
        rounds
    FROM read_json_auto('outputs/reports/baselines.json', maximum_object_size = 134217728)
) b
JOIN guarded g
    ON
        f.rotation.seed = g.seed
        AND f.rotation.recipient = g.recipient
        AND g.repeat = 0
        AND g.scenario = CASE f."case"
            WHEN 'clean' THEN 'standard'
            WHEN 'excluded' THEN 'excluded'
            ELSE 'iid10'
        END;

CREATE TEMP TABLE matched AS
SELECT
    "case",
    method,
    recipient,
    seed,
    coverage,
    fpr,
    release,
    total_bytes,
    first_window_hit,
    any_hit,
    donor,
    wire
FROM baseline_fits
UNION ALL
SELECT
    CASE scenario WHEN 'standard' THEN 'clean' ELSE scenario END,
    'guarded',
    recipient,
    seed,
    coverage,
    fpr,
    release,
    training_bytes,
    first_window_hit,
    any_hit,
    donor,
    training_bytes - donor
FROM guarded
WHERE repeat = 0 AND scenario IN ('standard', 'iid10', 'excluded');

CREATE TEMP TABLE generalization AS
SELECT *
FROM read_json_auto('outputs/reports/generalization.json');

CREATE TEMP TABLE residuals AS
SELECT
    f.rotation.seed AS seed,
    f.rotation.recipient AS recipient,
    f.profile,
    f.fit.metrics AS prefix,
    f.window_metrics AS raw,
    f.resettable_metrics AS resettable,
    f.threshold,
    f.window_threshold,
    f.restart_aware_threshold
FROM (SELECT unnest(fits) f FROM read_json_auto('outputs/reports/residual.json'));

CREATE TEMP TABLE policies AS
SELECT
    seed,
    recipient,
    profile,
    scoring,
    measure.ranking.roc_auc AS auc,
    measure.ranking.average_precision AS ap,
    measure.population_tail.coverage AS coverage,
    measure.population_tail.false_alerts AS fpr,
    measure.population_tail.any_hit AS any_hit,
    measure.marginal.coverage AS marginal_coverage,
    measure.marginal.false_alerts AS marginal_fpr,
    measure.marginal.any_hit AS marginal_hit
FROM (UNPIVOT residuals ON prefix, raw, resettable INTO NAME scoring VALUE measure);

CREATE TEMP TABLE pairing AS
SELECT
    g.scenario,
    g.recipient,
    g.seed,
    g.repeat,
    g.rate,
    g.fault,
    g."case",
    p.method,
    g.coverage - p.coverage AS dc,
    g.fpr - p.fpr AS df,
    g.sha256 = p.sha256 AS identical,
    g.coverage,
    g.fpr,
    p.coverage AS reference_coverage,
    p.fpr AS reference_fpr
FROM guarded g JOIN program_fits p USING ("case", fault, rate, repeat, recipient, seed)
WHERE p.method != 'guarded-residual';

CREATE TEMP TABLE paired AS
SELECT
    m."case",
    m.recipient,
    m.seed,
    m.method AS focal,
    b.method AS comparator,
    m.coverage - b.coverage AS dc,
    m.fpr - b.fpr AS df
FROM matched m JOIN matched b USING ("case", recipient, seed)
WHERE m.method <> b.method;

CREATE TEMP TABLE population_groups AS
SELECT
    component,
    count(*) AS programs,
    count(DISTINCT architecture) AS architectures,
    string_agg(DISTINCT architecture, '+' ORDER BY architecture) AS members
FROM population
GROUP BY component;

CREATE TEMP TABLE manifest_roles AS
SELECT
    m.rotation.recipient AS recipient,
    m.rotation.seed AS seed,
    unnest(map_entries(map_from_entries(
        [
            struct_pack(key := 'arm', value := m.roles.arm),
            struct_pack(key := 'mips', value := m.roles.mips),
            struct_pack(key := 'mipsel', value := m.roles.mipsel),
            struct_pack(key := 'x86', value := m.roles.x86),
            struct_pack(key := 'test', value := m.roles.test),
            struct_pack(key := 'adapt', value := m.roles.adapt),
            struct_pack(key := 'calibration', value := m.roles.calibration)
        ]
    ))) AS role
FROM (SELECT unnest(manifests) m FROM read_json_auto('outputs/reports/splits.json'));

CREATE TEMP TABLE split_members AS
SELECT
    recipient,
    seed,
    role.key AS part,
    unnest(role.value) AS name
FROM manifest_roles;

CREATE TEMP TABLE general_rows AS
SELECT
    'family' AS study,
    f.family AS holdout,
    f.recipient,
    f.calibration_runs AS calibration,
    f.positive_runs AS positive,
    f.benign_runs AS negative,
    f.supported,
    f.matched_coverage,
    f.tail_coverage AS coverage,
    f.false_alerts AS fpr
FROM (SELECT unnest(lofo_rows) f FROM generalization)
UNION ALL
SELECT
    'cluster',
    f.fold::VARCHAR,
    f.recipient,
    f.calibration_runs,
    f.positive_runs,
    f.benign_runs,
    f.supported,
    f.matched_coverage,
    f.tail_coverage,
    f.false_alerts
FROM (SELECT unnest(cluster_rows) f FROM generalization);

CREATE TEMP TABLE eligibility AS
SELECT
    *,
    coverage IS NOT NULL AS calibrated,
    CASE
        WHEN supported = 0
            THEN
                concat_ws(
                    ' + ',
                    if(positive < getvariable('minimum'), 'positive', NULL),
                    if(negative < getvariable('minimum'), 'benign', NULL),
                    if(calibration < getvariable('minimum'), 'calibration', NULL)
                )
        WHEN coverage IS NULL THEN 'tail unavailable'
        ELSE 'eligible'
    END AS status,
    'donor' AS protocol
FROM general_rows;

CREATE TEMP TABLE sites AS
SELECT
    scenario,
    recipient,
    seed,
    repeat,
    decision,
    list_filter(['arm', 'mips', 'mipsel', 'x86'], lab -> lab <> recipient)[i] AS sender,
    s.positive AS positives,
    s.size AS programs,
    s.ordinary AS ordinary,
    s.weighted AS weighted,
    s.positive_mass AS positive_mass,
    s.negative_mass AS negative_mass,
    s.max_weight AS max_weight,
    s.vote AS vote,
    flips[i] AS flips,
    flips[i] / s.size AS realized,
    CASE decision
        WHEN 'weighted' THEN s.positive_mass
        WHEN 'capped' THEN least(s.positive, getvariable('cap'))
        ELSE s.positive
    END AS applied_mass
FROM (
    SELECT
        scenario,
        recipient,
        seed,
        repeat,
        decision,
        trace.flips AS flips,
        unnest(trace.decision.sites) s,
        generate_subscripts(trace.decision.sites, 1) i
    FROM guarded
);

CREATE TEMP TABLE detector_scores AS
SELECT
    g.scenario,
    g.recipient,
    g.seed,
    g.repeat,
    g.evidence.threshold AS cut,
    unnest(g.evidence.maximum) AS score,
    unnest(c.benign) AS benign,
    unnest(g.evidence.hits) AS hits,
    unnest(c.lengths) AS windows,
    unnest(g.evidence.reverse_hits) AS reverse_hits
FROM guarded g JOIN cohorts c USING ("case", recipient, seed);

CREATE TEMP TABLE sensitivity AS
SELECT
    scenario,
    recipient,
    seed,
    r.samples AS samples,
    r.draws AS draws,
    r.coverage AS coverage,
    r.fpr AS fpr
FROM (
    SELECT
        scenario,
        recipient,
        seed,
        unnest(evidence.replay) r
    FROM guarded
);

CREATE MACRO armname(a) AS CASE a
    WHEN 'mips' THEN 'MIPS'
    WHEN 'mipsel' THEN 'MIPSel'
    WHEN 'arm' THEN 'ARM'
    ELSE 'x86'
END;

CREATE MACRO modelname(m) AS CASE m
    WHEN 'guarded-residual' THEN 'FedCueGuard'
    WHEN 'guarded' THEN 'FedCueGuard'
    WHEN 'traffic' THEN 'Traffic'
    WHEN 'forest' THEN 'Forests'
    WHEN 'sentinel' THEN 'Sentinel*'
    WHEN 'fedmd' THEN 'FedMD*'
    WHEN 'fedavg' THEN 'FedAvg'
    WHEN 'fedprox' THEN 'FedProx'
    WHEN 'residual' THEN 'Residual'
    WHEN 'traffic-soft' THEN 'Distilled'
    WHEN 'plain' THEN 'Counts'
    ELSE m
END;

CREATE MACRO scenario_name(a) AS CASE a
    WHEN 'clean' THEN 'Clean'
    WHEN 'standard' THEN 'Clean'
    WHEN 'excluded' THEN 'Mirai out'
    WHEN 'scarce' THEN 'Scarce'
    WHEN 'iid10' THEN 'IID 10%'
    WHEN 'iid20' THEN 'IID 20%'
    WHEN 'cluster10' THEN 'Block 10%'
    WHEN 'cluster20' THEN 'Block 20%'
    ELSE error('Unknown condition')
END;

CREATE MACRO pct(v) AS printf('%.2f', 100 * v);

CREATE MACRO num(v) AS printf('%,d', round(v)::BIGINT);

CREATE MACRO model_order(m) AS list_position(
    ['guarded', 'forest', 'fedavg', 'fedprox', 'fedmd', 'sentinel'], m
);

CREATE MACRO scen(a) AS list_position(
    ['standard', 'iid10', 'iid20', 'cluster10', 'cluster20', 'excluded', 'scarce'], a
);

CREATE MACRO condition_id(a, b, c) AS if(b = 'clean', a, b || round(100 * c)::INT);

CREATE MACRO dataset_label(d) AS CASE d
    WHEN 'cic_iot_2023' THEN 'CIC-IoT-2023'
    WHEN 'cic_iot_diad_2024' THEN 'CIC-IoT-DIAD'
    WHEN 'ciciomt_2024' THEN 'CICIoMT2024'
    WHEN 'edge_iiotset' THEN 'Edge-IIoTset'
    WHEN 'gotham_2025' THEN 'Gotham 2025'
    WHEN 'hitl_iot' THEN 'HITL-IoT'
    WHEN 'n_baiot' THEN 'N-BaIoT'
    WHEN 'ton_iot' THEN 'TON-IoT'
    ELSE error('Unknown dataset')
END;

CREATE MACRO strategy_label(s) AS CASE s
    WHEN 'all48' THEN 'All 48'
    WHEN 'localfit' THEN 'Local fit'
    WHEN 'avg' THEN 'Average'
    WHEN 'privateavg' THEN 'Private avg.'
    WHEN 'fed' THEN 'Federated'
    ELSE upper(left(s, 1)) || s[2:]
END;
