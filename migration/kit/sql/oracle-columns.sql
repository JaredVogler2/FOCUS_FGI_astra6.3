-- Bind :owner exactly and :object_pattern, :column_pattern as approved LIKE patterns.
-- Example values DEMO, DEMO_WORK%, %. Metadata only. Broader results need smaller scopes.
SELECT * FROM (
    SELECT 'oracle' AS "engine", c.owner AS "schema_name",
           c.table_name AS "table_name", c.column_name AS "column_name",
           c.data_type AS "data_type", c.nullable AS "is_nullable",
           c.column_id AS "ordinal_position", c.data_length AS "byte_length",
           c.data_precision AS "numeric_precision", c.data_scale AS "numeric_scale"
    FROM all_tab_columns c
    WHERE c.owner = :owner
      AND UPPER(c.table_name) LIKE UPPER(:object_pattern) ESCAPE '!'
      AND UPPER(c.column_name) LIKE UPPER(:column_pattern) ESCAPE '!'
    ORDER BY c.table_name, c.column_id
) bounded_columns
WHERE ROWNUM <= 500
