-- Bind @schema_name, @object_pattern and @column_pattern in one authorized database.
-- Use a parameterized command. The catalog includes visible tables and views.
SELECT TOP (500) 'sqlserver' AS engine, s.name AS schema_name,
       o.name AS table_name, c.name AS column_name, t.name AS data_type,
       CASE WHEN c.is_nullable = 1 THEN 'Y' ELSE 'N' END AS is_nullable,
       c.column_id AS ordinal_position, c.max_length AS byte_length,
       c.precision AS numeric_precision, c.scale AS numeric_scale
FROM sys.objects AS o
JOIN sys.schemas AS s ON s.schema_id = o.schema_id
JOIN sys.columns AS c ON c.object_id = o.object_id
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
WHERE s.name = @schema_name AND o.type IN ('U', 'V') AND o.is_ms_shipped = 0
  AND o.name LIKE @object_pattern ESCAPE '!'
  AND c.name LIKE @column_pattern ESCAPE '!'
ORDER BY o.name, c.column_id
