-- Rotation means use equal weights. Paired alerts count program appearances.
CREATE VIEW recipient_support AS
SELECT
    recipient,
    min(benign_calibration) AS cal_min,
    max(benign_calibration) AS cal_max,
    min(benign) AS benign_min,
    max(benign) AS benign_max,
    min(positive) AS malware_min,
    max(positive) AS malware_max,
    sum(mirai) AS mirai,
    sum(positive) AS malware
FROM rotation_support
GROUP BY recipient
ORDER BY recipient;

CREATE VIEW grouping AS
WITH isolated AS (
    SELECT
        *,
        row_number() OVER (
            PARTITION BY rotation, method ORDER BY programs DESC, source
        ) AS rank
    FROM isolated_labs
),

controls AS (
    SELECT
        partition AS grouping,
        method,
        statistics,
        coverage,
        any_hit,
        fpr
    FROM clean_controls
    UNION ALL
    SELECT
        'solo',
        method,
        'mixed',
        coverage,
        any_hit,
        fpr
    FROM isolated
    UNION ALL
    SELECT
        'largest',
        method,
        'mixed',
        coverage,
        any_hit,
        fpr
    FROM isolated
    WHERE rank = 1
)

SELECT
    grouping,
    method,
    statistics,
    avg(coverage) AS coverage,
    avg(any_hit) AS hit,
    avg(fpr) AS fpr
FROM controls
GROUP BY ALL
ORDER BY 1, 2, 3;

CREATE VIEW paired_gains AS
WITH points AS (
    SELECT
        rotation,
        max(coverage) FILTER (partition = 'cue' AND method = 'plain') AS cue,
        max(coverage) FILTER (partition = 'local' AND method = 'plain') AS host,
        max(coverage) FILTER (partition = 'local' AND method != 'plain') AS voted,
        max(coverage) FILTER (partition = 'peer' AND method = 'plain') AS unit,
        max(coverage) FILTER (statistics = 'share') AS frequency,
        max(coverage) FILTER (
            partition = 'peer' AND method != 'plain' AND statistics = 'mixed'
        ) AS guarded
    FROM clean_controls
    GROUP BY rotation
)

SELECT
    rotation,
    host - cue AS local_gain,
    guarded - voted AS peer_gain,
    guarded - unit AS weight_gain,
    guarded - frequency AS mixed_gain
FROM points
ORDER BY rotation;

CREATE VIEW paired_alerts AS
WITH appearances AS (
    SELECT
        unnest(c.families) AS family,
        unnest(c.lengths) AS n,
        unnest(p.evidence.hits) AS p_hits,
        unnest(g.evidence.hits) AS g_hits
    FROM guarded AS g JOIN cohorts AS c USING ("case", recipient, seed)
    JOIN program_fits AS p USING ("case", recipient, seed, fault, repeat, rate)
    WHERE g.scenario = 'standard' AND p.method = 'plain'
)

SELECT
    if(family IN ('Mirai', 'Benign'), family, 'Other malware') AS class,
    countif(p_hits > 0 AND g_hits > 0) AS both_alert,
    countif(p_hits > 0 AND g_hits = 0) AS plain_only,
    countif(p_hits = 0 AND g_hits > 0) AS guarded_only,
    countif(p_hits = 0 AND g_hits = 0) AS neither,
    avg(p_hits / n) FILTER (family != 'Benign') AS plain_coverage,
    avg(g_hits / n) FILTER (family != 'Benign') AS guarded_coverage
FROM appearances
GROUP BY 1
ORDER BY 1;

CREATE VIEW vote_trials AS
WITH fits AS (
    SELECT
        recipient,
        seed,
        fault,
        rate,
        repeat,
        method,
        decision,
        coverage,
        fpr,
        min_gap,
        median_gap,
        min_ordinary,
        median_ordinary
    FROM low_noise
    UNION ALL
    SELECT
        recipient,
        seed,
        fault,
        rate,
        repeat,
        method,
        trace.decision.mode,
        coverage,
        fpr,
        list_min(list_transform(trace.decision.sites, x -> x.weighted)),
        list_median(list_transform(trace.decision.sites, x -> x.weighted)),
        list_min(list_transform(trace.decision.sites, x -> x.ordinary)),
        list_median(list_transform(trace.decision.sites, x -> x.ordinary))
    FROM program_fits
    WHERE rate > 0
)

SELECT
    recipient,
    seed,
    fault,
    rate,
    repeat,
    decision = 'weighted' AS accepted,
    min_gap > 0 AS veto_only,
    median_gap > 0.5 AS majority_only,
    min_ordinary > 0 AND median_ordinary > 0.5 AS ordinary,
    min_ordinary > 0 AND median_ordinary > 0.8 AS strict,
    max(coverage) FILTER (method = 'plain') AS plain_cov,
    max(fpr) FILTER (method = 'plain') AS plain_fpr,
    max(coverage) FILTER (method = 'residual') AS weighted_cov,
    max(fpr) FILTER (method = 'residual') AS weighted_fpr,
    max(coverage) FILTER (method = 'guarded-residual') AS guarded_cov,
    max(fpr) FILTER (method = 'guarded-residual') AS guarded_fpr
FROM fits
GROUP BY ALL
ORDER BY fault, rate, recipient, seed, repeat;

CREATE VIEW vote_sensitivity AS
SELECT
    fault,
    rate,
    count(*) AS trials,
    countif(accepted) AS full_vote,
    countif(majority_only) AS majority,
    countif(veto_only) AS veto,
    countif(ordinary) AS ordinary_vote,
    avg(plain_cov) AS plain_cov,
    avg(plain_fpr) AS plain_fpr,
    avg(weighted_cov) AS weighted_cov,
    avg(weighted_fpr) AS weighted_fpr,
    avg(if(ordinary, weighted_cov, plain_cov)) AS ordinary_cov,
    avg(if(ordinary, weighted_fpr, plain_fpr)) AS ordinary_fpr,
    avg(if(strict, weighted_cov, plain_cov)) AS strict_cov,
    avg(if(strict, weighted_fpr, plain_fpr)) AS strict_fpr,
    avg(guarded_cov) AS guarded_cov,
    avg(guarded_fpr) AS guarded_fpr
FROM vote_trials
GROUP BY fault, rate
ORDER BY fault, rate;

CREATE VIEW frozen_transfer AS
SELECT
    "group",
    method,
    avg(coverage) AS coverage,
    avg(detected / malware) AS hit,
    avg(alerts / benign) AS fpr,
    sum(malware + benign) AS appearances
FROM transfer
GROUP BY ALL
ORDER BY 1, 2;

CREATE VIEW communication_performance AS
WITH checkpoints AS (
    SELECT
        method,
        step,
        training_bytes,
        coverage,
        fpr
    FROM round_metrics
    WHERE "case" = 'clean' AND step IN (1, 5, 10, 25, 50)
    UNION ALL
    SELECT
        method,
        1,
        total_bytes,
        coverage,
        fpr
    FROM baseline_fits
    WHERE "case" = 'clean' AND method = 'forest'
    UNION ALL
    SELECT
        method,
        1,
        training_bytes,
        coverage,
        fpr
    FROM guarded
    WHERE scenario = 'standard'
)

SELECT
    method,
    step,
    avg(training_bytes) / 1000 AS kb,
    avg(coverage) AS coverage,
    avg(fpr) AS fpr
FROM checkpoints
GROUP BY method, step
ORDER BY 1, 2;

CREATE VIEW detectors AS
WITH fits AS (
    SELECT
        method,
        "case",
        coverage,
        fpr,
        any_hit,
        false_alarms,
        release
    FROM baseline_fits
    UNION ALL
    SELECT
        'trees_' || s.trees,
        s."case",
        s.coverage,
        s.fpr,
        s.detected / b.positive,
        s.alerts,
        s.bytes
    FROM small_forests AS s
    JOIN baseline_fits AS b
        USING ("case", rotation)
    WHERE b.method = 'forest'
    UNION ALL
    SELECT
        method,
        if(scenario = 'standard', 'clean', scenario),
        coverage,
        fpr,
        any_hit,
        false_alarms,
        release
    FROM guarded
    WHERE scenario IN ('standard', 'excluded') OR (scenario = 'iid10' AND repeat = 0)
    UNION ALL
    SELECT
        'uncapped',
        "case",
        coverage,
        fpr,
        any_hit,
        NULL,
        NULL
    FROM uncapped
    WHERE "case" = 'excluded'
)

SELECT
    method,
    "case",
    avg(coverage) AS coverage,
    avg(fpr) AS fpr,
    avg(any_hit) AS hit,
    median(coverage) AS median_coverage,
    sum(false_alarms) AS alerts,
    avg(release) AS bytes
FROM fits
GROUP BY ALL
ORDER BY 1, 2;
