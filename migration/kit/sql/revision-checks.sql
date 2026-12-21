-- Local teaching query. Zero findings required before replay. No raw values returned.
WITH visible AS (
    SELECT * FROM staged_events WHERE recorded_at <= :cut AND observed_at <= :cut
), ranked AS (
    SELECT v.*, ROW_NUMBER() OVER (
        PARTITION BY source_id, event_id ORDER BY version DESC, recorded_at DESC
    ) AS priority FROM visible v
)
SELECT 'missing_or_invalid_revision' AS check_name, COUNT(*) AS failures
FROM staged_events
WHERE source_id IS NULL OR event_id IS NULL OR version IS NULL
   OR entity_key IS NULL OR kind IS NULL OR sequence_id IS NULL
   OR effective_at IS NULL OR recorded_at IS NULL OR observed_at IS NULL
   OR TRIM(source_id) = '' OR TRIM(event_id) = '' OR TRIM(entity_key) = '' OR TRIM(kind) = ''
   OR TYPEOF(version) <> 'integer' OR TYPEOF(sequence_id) <> 'integer'
   OR TYPEOF(effective_at) <> 'integer' OR TYPEOF(recorded_at) <> 'integer'
   OR TYPEOF(observed_at) <> 'integer'
   OR revision_action IS NULL OR revision_action NOT IN ('upsert','supersede','retract')
UNION ALL
SELECT 'duplicate_version', COUNT(*) FROM (
    SELECT source_id, event_id, version FROM visible
    GROUP BY source_id, event_id, version HAVING COUNT(*) <> 1
) duplicates
UNION ALL
SELECT 'ambiguous_order', COUNT(*) FROM (
    SELECT effective_at, sequence_id FROM ranked
    WHERE priority = 1 AND effective_at <= :cut AND revision_action <> 'retract'
    GROUP BY effective_at, sequence_id HAVING COUNT(*) <> 1
) ties
