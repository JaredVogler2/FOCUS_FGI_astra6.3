-- Local teaching query against a proposed staging contract in SQLite.
-- Bind :cut as an integer UTC epoch minute. Never point this at an inferred table.
-- First select the newest available revision of EACH event, then test effectivity.
-- Before running, reject ambiguous versions using revision-checks.sql.
WITH visible AS (
    SELECT h.*,
           ROW_NUMBER() OVER (
               PARTITION BY source_id, event_id
               ORDER BY version DESC, recorded_at DESC
           ) AS revision_rank
    FROM staged_events h
    WHERE recorded_at <= :cut AND observed_at <= :cut
)
SELECT source_id, event_id, entity_key, kind, event_value,
       effective_at, recorded_at, sequence_id, version
FROM visible
WHERE revision_rank = 1
  AND revision_action <> 'retract'
  AND effective_at <= :cut
ORDER BY effective_at, sequence_id
