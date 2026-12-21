-- Bind exact database then approved view-name LIKE pattern.
-- A list of possible reporting views only. Ask the owner for dependency evidence.
SELECT TOP 100 DatabaseName, TableName, TableKind
FROM DBC.TablesV
WHERE DatabaseName = ? AND TableKind = 'V'
  AND UPPER(TableName) LIKE UPPER(CAST(? AS VARCHAR(128))) ESCAPE '!'
ORDER BY TableName
