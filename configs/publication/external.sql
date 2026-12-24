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
