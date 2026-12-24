-- Fail before rendering if the cohort, seed, protocol or recorded measurements disagree.
SELECT
    if(
        count(*) = count(distinct("case", fault, rate, repeat, method, recipient, seed)),
        TRUE,
        error('Duplicate program rotation')
    )
FROM program_fits;

SELECT if(count(*) = count(distinct(recipient, seed, component)), TRUE, error('Repeated component'))
FROM split_members
JOIN population USING (name);

SELECT if(count(*) = 0, TRUE, error('Invalid score trace'))
FROM (
    SELECT
        scenario,
        recipient,
        seed,
        repeat,
        avg(hits / windows) FILTER (benign = 0) AS coverage,
        avg((score > cut)::INT) FILTER (benign = 1) AS fpr,
        avg(reverse_hits / windows) FILTER (benign = 0) AS reversed
    FROM detector_scores
    GROUP BY ALL
) a
JOIN guarded b USING (scenario, recipient, seed, repeat)
WHERE
    abs(a.coverage - b.coverage) > 1e-12
    OR abs(a.fpr - b.fpr) > 1e-12
    OR abs(a.reversed - b.reverse_coverage) > 1e-12;

SELECT if(count(*) = 0, TRUE, error('Inconsistent weight decisions'))
FROM guard_decisions
WHERE (decision = 'weighted') <> (vetoes = 0 AND strong > weak);

SELECT if(count(*) = 0, TRUE, error('Guarded controls disagree'))
FROM residuals r
JOIN
    guarded g
    USING (recipient, seed)
WHERE
    r.profile = 'guarded-residual' AND g.scenario = 'standard'
    AND (
        r.prefix.population_tail.coverage <> g.coverage
        OR r.prefix.population_tail.false_alerts <> g.fpr
        OR r.threshold <> g.evidence.threshold
    );

SELECT if(count(*) = 0, TRUE, error('Unpaired model inputs'))
FROM baseline_fits b
JOIN guarded g
    ON
        b.recipient = g.recipient AND b.seed = g.seed AND g.repeat = 0
        AND (if(b."case" = 'clean', 'standard', b."case") = g.scenario)
WHERE
    b.donor <> g.donor OR len(b.evidence.hits) <> g.positive + g.negative;

SELECT if(count(*) = 0, TRUE, error('Byte accounting mismatch'))
FROM program_fits
WHERE training_bytes <> masks + donor + upload + control;

SELECT if(count(*) = 0, TRUE, error('Unpaired baseline rotations'))
FROM (
    SELECT
        "case",
        recipient,
        seed,
        count(*) AS fits,
        count(DISTINCT method) AS methods
    FROM matched
    GROUP BY ALL
)
WHERE fits <> 6 OR methods <> 6;

SELECT
    if(
        (SELECT count(*) FROM baseline_fits)
        = (
            SELECT len(fits)
            FROM read_json_auto('outputs/reports/baselines.json', maximum_object_size = 134217728)
        ),
        TRUE,
        error('Unpaired baseline row')
    );

SELECT if(count(*) = 0, TRUE, error('Performance summaries disagree'))
FROM
    (SELECT unnest(summaries) s FROM experiment
    )
FULL JOIN performance p
    ON s."case" = p."case" AND s.rate = p.rate AND s.fault = p.fault AND s.method = p.method
WHERE
    s.fits IS DISTINCT FROM p.rows
    OR abs(s.coverage - p.coverage) > 1e-12
    OR abs(s.fpr - p.fpr) > 1e-12
    OR s.minimum_coverage <> p.min_coverage OR s.worst_fpr <> p.max_fpr;

SELECT if(count(*) = 0, TRUE, error('Inconsistent final round'))
FROM baseline_fits
WHERE
    len(checkpoints) <> rounds
    OR checkpoints[-1].coverage <> coverage
    OR checkpoints[-1].fpr <> fpr
    OR checkpoints[-1].wire <> wire;

SELECT if(count(*) = 0, TRUE, error('Mismatched recipient evidence'))
FROM (
    SELECT
        b.recipient,
        b.seed,
        b."case",
        b.method,
        b.coverage,
        b.fpr,
        b.any_hit,
        b.first_window_hit,
        avg(hits / windows) FILTER (benign = 0) AS observed,
        avg((score > cut)::INT) FILTER (benign = 1) AS alerts,
        avg((hits > 0)::INT) FILTER (benign = 0) AS detected,
        avg((initial > cut)::INT) FILTER (benign = 0) AS early
    FROM (
        SELECT
            b.*,
            unnest(evidence.maximum) AS score,
            unnest(evidence.hits) AS hits,
            unnest(evidence.first) AS initial,
            evidence.threshold AS cut,
            unnest(c.benign) AS benign,
            unnest(c.lengths) AS windows
        FROM baseline_fits b
        JOIN cohorts c
            ON
                b.recipient = c.recipient AND b.seed = c.seed
                AND c."case" = if(b."case" = 'excluded', 'excluded', 'standard')
    ) b
    GROUP BY ALL
)
WHERE
    abs(observed - coverage) > 1e-12
    OR abs(alerts - fpr) > 1e-12
    OR abs(detected - any_hit) > 1e-12
    OR abs(early - first_window_hit) > 1e-12;

SELECT if(count(*) = 0, TRUE, error('Incomplete reference comparison'))
FROM (
    SELECT
        "case",
        fault,
        rate,
        repeat,
        recipient,
        seed,
        countif(method = 'guarded-residual') AS g,
        countif(method = 'plain') AS p,
        countif(method = 'residual') AS r
    FROM program_fits
    GROUP BY ALL
)
WHERE g <> 1 OR p <> 1 OR r <> 1;

SELECT if(count(*) = 0, TRUE, error('Incorrect eligibility status'))
FROM family_support
WHERE calibrated <> (fpr IS NOT NULL) OR (calibrated AND supported = 0);
