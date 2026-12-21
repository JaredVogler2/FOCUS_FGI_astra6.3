-- One exact object. Columns align by ordinal for composite foreign keys.
SELECT * FROM (
    SELECT k.owner, k.table_name, k.constraint_name, k.constraint_type,
           k.status, k.validated, c.position, c.column_name,
           r.owner AS referenced_owner, r.table_name AS referenced_table,
           r.column_name AS referenced_column
    FROM all_constraints k
    JOIN all_cons_columns c
      ON c.owner = k.owner AND c.constraint_name = k.constraint_name
     AND c.table_name = k.table_name
    LEFT JOIN all_cons_columns r
      ON r.owner = k.r_owner AND r.constraint_name = k.r_constraint_name
     AND r.position = c.position AND k.constraint_type = 'R'
    WHERE k.owner = :owner AND k.table_name = :object_name
      AND k.constraint_type IN ('P', 'U', 'R')
    ORDER BY k.constraint_name, c.position
) bounded_keys
WHERE ROWNUM <= 200
