-- Bind in order: exact database, table LIKE pattern, column LIKE pattern.
-- DBC column type codes are native. Keep them in the export for owner review.
SELECT TOP 500 'teradata' AS engine, TRIM(c.DatabaseName) AS schema_name,
       TRIM(c.TableName) AS table_name, TRIM(c.ColumnName) AS column_name,
       TRIM(c.ColumnType) AS data_type, c.Nullable AS is_nullable,
       c.ColumnId AS ordinal_position, c.ColumnLength AS byte_length,
       c.DecimalTotalDigits AS numeric_precision,
       c.DecimalFractionalDigits AS numeric_scale
FROM DBC.ColumnsV AS c
WHERE c.DatabaseName = ?
  AND UPPER(c.TableName) LIKE UPPER(CAST(? AS VARCHAR(128))) ESCAPE '!'
  AND UPPER(c.ColumnName) LIKE UPPER(CAST(? AS VARCHAR(128))) ESCAPE '!'
ORDER BY c.TableName, c.ColumnId
