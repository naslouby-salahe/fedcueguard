CREATE VIEW external_results AS
SELECT e.* FROM (SELECT unnest(rows) e FROM external_reports)
ORDER BY 1, 3, 2, 4;

CREATE VIEW external_protocols AS
SELECT
    dataset,
    site_count,
    split.recipient AS recipient,
    split.calibration AS calibration,
    split.test_benign AS benign,
    split.test_positive AS positive,
    split.repeated_positive AS repeated,
    'adapter-specific replay' AS protocol
FROM (
    SELECT
        dataset,
        site_count,
        unnest(splits) AS split
    FROM external_reports
)
ORDER BY 1, 3;

CREATE VIEW summary_external_protocols AS
SELECT
    dataset_label(dataset),
    num(max(site_count)),
    num(min(calibration)),
    num(max(calibration)),
    num(sum(benign)),
    num(sum(positive)),
    num(sum(repeated))
FROM external_protocols
GROUP BY dataset
ORDER BY 1;

CREATE VIEW summary_external_results AS
SELECT
    dataset_label(dataset),
    replace(supervision, '_', ' '),
    num(count(*)),
    num(count(tail_coverage)),
    coalesce(pct(min(tail_coverage)), '--'),
    coalesce(pct(max(tail_coverage)), '--'),
    coalesce(pct(median(tail_false_alerts)), '--')
FROM external_results
GROUP BY dataset, supervision
ORDER BY 1, 2;

CREATE VIEW plot_external_diagnostics_1 AS
SELECT
    100 * median(tail_coverage),
    row_number() OVER (ORDER BY dataset, supervision) - 1,
    '',
    (100 * min(tail_coverage)) || '|' || (100 * max(tail_coverage))
FROM external_results
GROUP BY dataset, supervision
HAVING count(tail_coverage) > 0;

CREATE VIEW labels_external_diagnostics AS
SELECT
    dataset_label(dataset)
    || if(dataset = 'ton_iot', if(supervision = 'traffic', ' (traffic)', ' (host)'), '')
FROM external_results
GROUP BY dataset, supervision
HAVING count(tail_coverage) > 0
ORDER BY dataset, supervision;

CREATE VIEW plot_external_diagnostics_2 AS
SELECT
    100 * median(tail_false_alerts),
    row_number() OVER (ORDER BY dataset, supervision) - 1,
    '',
    (100 * min(tail_false_alerts)) || '|' || (100 * max(tail_false_alerts))
FROM external_results
GROUP BY dataset, supervision
HAVING count(tail_false_alerts) > 0;

CREATE VIEW external_comparison AS
SELECT
    dataset,
    cue,
    supervision,
    model,
    matched_sites,
    matched_coverage,
    tail_coverage,
    tail_false_alerts
FROM external_results
WHERE
    model IN ('compact_three_cycle_float32', 'compact_adaptive')
    AND (cue = 'multicue_maxz' OR dataset = 'ton_iot')
ORDER BY dataset, cue, supervision, model;
