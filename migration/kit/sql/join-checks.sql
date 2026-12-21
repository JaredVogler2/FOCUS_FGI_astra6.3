-- Local teaching query. Staged jobs and part impacts are already as-of the same cut.
-- Count orphans and ambiguous joins before any aggregation.
WITH locators AS (
    SELECT line_number, soi, COUNT(*) AS matches
    FROM staged_jobs
    GROUP BY line_number, soi
), impact_matches AS (
    SELECT i.impact_id, COALESCE(l.matches, 0) AS matches
    FROM staged_impacts i
    LEFT JOIN locators l ON l.line_number = i.line_number AND l.soi = i.soi
)
SELECT 'duplicate_job_keys' AS check_name, COUNT(*) AS failures
FROM (
    SELECT job_key FROM staged_jobs GROUP BY job_key
    HAVING COUNT(*) <> 1 OR job_key IS NULL
) collisions
UNION ALL
SELECT 'duplicate_impact_keys', COUNT(*) FROM (
    SELECT impact_id FROM staged_impacts GROUP BY impact_id
    HAVING COUNT(*) <> 1 OR impact_id IS NULL
) duplicates
UNION ALL
SELECT 'orphan_impact', COUNT(*) FROM impact_matches WHERE matches = 0
UNION ALL
SELECT 'ambiguous_impact', COUNT(*) FROM impact_matches WHERE matches > 1
UNION ALL
SELECT 'future_actual', COUNT(*) FROM staged_impacts
WHERE actual_arrival IS NOT NULL AND
      (recorded_at IS NULL OR actual_arrival > recorded_at OR actual_arrival > :cut)
