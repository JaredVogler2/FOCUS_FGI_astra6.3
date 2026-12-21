-- Bind exact database then table. A primary index can be nonunique.
-- Ask the data owner to confirm business keys and referential constraints.
SELECT TOP 200 DatabaseName, TableName, IndexNumber, IndexName,
       IndexType, UniqueFlag, ColumnPosition, ColumnName
FROM DBC.IndicesV
WHERE DatabaseName = ? AND TableName = ?
ORDER BY IndexNumber, ColumnPosition
