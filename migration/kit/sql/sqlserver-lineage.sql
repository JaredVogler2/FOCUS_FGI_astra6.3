-- Bind @schema_name, @object_name and @consumer_schema in the current database.
-- Only visible, resolved dependencies. Dynamic SQL may have no recorded reference.
SELECT DISTINCT TOP (100) s.name AS consumer_schema, o.name AS consumer_name,
       o.type_desc AS consumer_type
FROM sys.sql_expression_dependencies AS d
JOIN sys.objects AS o ON o.object_id = d.referencing_id
JOIN sys.schemas AS s ON s.schema_id = o.schema_id
JOIN sys.objects AS t ON t.object_id = d.referenced_id
JOIN sys.schemas AS ts ON ts.schema_id = t.schema_id
WHERE ts.name = @schema_name AND t.name = @object_name AND s.name = @consumer_schema
ORDER BY s.name, o.name
