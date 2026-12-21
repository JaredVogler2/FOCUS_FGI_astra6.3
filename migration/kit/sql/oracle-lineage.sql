-- Locate accessible views and stored code referencing a known table.
-- Dependency names only. Synonyms, dynamic SQL and remote objects need owner review.
SELECT * FROM (
    SELECT DISTINCT d.owner, d.name, d.type, d.referenced_type
    FROM all_dependencies d
    WHERE d.referenced_owner = :owner AND d.referenced_name = :object_name
      AND d.owner = :consumer_owner
    ORDER BY d.type, d.name
) bounded_consumers
WHERE ROWNUM <= 100
