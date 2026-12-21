-- Bind @schema_name and @object_name. Composite keys retain ordering.
SELECT TOP (200) keys_found.*
FROM (
    SELECT s.name AS schema_name, o.name AS table_name, i.name AS key_name,
           CASE WHEN i.is_primary_key = 1 THEN 'PK' ELSE 'UNIQUE' END AS key_type,
           ic.key_ordinal AS key_order, c.name AS column_name,
           NULL AS referenced_schema, NULL AS referenced_table, NULL AS referenced_column,
           i.is_disabled, i.has_filter AS filtered_index
    FROM sys.objects AS o
    JOIN sys.schemas AS s ON s.schema_id = o.schema_id
    JOIN sys.indexes AS i ON i.object_id = o.object_id AND i.is_unique = 1
    JOIN sys.index_columns AS ic
      ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.key_ordinal > 0
    JOIN sys.columns AS c ON c.object_id = o.object_id AND c.column_id = ic.column_id
    WHERE s.name = @schema_name AND o.name = @object_name AND i.is_hypothetical = 0
    UNION ALL
    SELECT s.name, o.name, f.name, 'FK', fc.constraint_column_id, pc.name,
           rs.name, ro.name, rc.name, f.is_disabled, NULL
    FROM sys.foreign_keys AS f
    JOIN sys.foreign_key_columns AS fc ON fc.constraint_object_id = f.object_id
    JOIN sys.objects AS o ON o.object_id = fc.parent_object_id
    JOIN sys.schemas AS s ON s.schema_id = o.schema_id
    JOIN sys.columns AS pc ON pc.object_id = o.object_id AND pc.column_id = fc.parent_column_id
    JOIN sys.objects AS ro ON ro.object_id = fc.referenced_object_id
    JOIN sys.schemas AS rs ON rs.schema_id = ro.schema_id
    JOIN sys.columns AS rc ON rc.object_id = ro.object_id AND rc.column_id = fc.referenced_column_id
    WHERE s.name = @schema_name AND o.name = @object_name
) AS keys_found
ORDER BY keys_found.key_name, keys_found.key_order
