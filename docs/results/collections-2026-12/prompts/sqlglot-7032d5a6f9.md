# SQL generation ignores or clobbers source types when there is no schema

When transpiling, output can depend on types that are evident from the query or already annotated. Generation doesn't use them reliably: it can overwrite existing types or miss what a literal or inline subquery implies.

**Expected:** infer missing types without a schema, never overwrite known ones, and don't re-run inference when the needed type is already known (e.g. a qualified, annotated `ROUND(n, 1)` on a DOUBLE column, written to Postgres).

```
spark -> duckdb
SELECT a[size(a)-1] AS v FROM (SELECT array(10,20) AS a) t
=> SELECT a[(ARRAY_LENGTH(a) - 1) + 1] AS v FROM (SELECT [10, 20] AS a) AS t

duckdb -> trino
SELECT struct_pack(a := 1, b := 'abc').a
=> SELECT CAST(ROW(1, 'abc') AS ROW(a INTEGER, b VARCHAR)).a
```

The same applies to other subscripts, CONCAT, ROUND, ADD_MONTHS, date arithmetic (non-integer intervals such as Spark `FLOOR(..)*30` still need a BIGINT cast in Trino), and `TIMESTAMP(x)` (an UNKNOWN type counts as missing).

Also:

- Snowflake `REGR_VALX`/`REGR_VALY` to DuckDB should emit plain `NULL`, not `CAST(NULL AS DOUBLE)`: `CASE WHEN y IS NULL THEN NULL ELSE x END`.
- `exp.apply_index_offset` with offset 0 should return the input list itself. With a nonzero offset, it must keep existing child types.
- Trino to Postgres, `UNNEST(CAST(CAST(x AS ARRAY(JSON)) AS ARRAY(JSON)))`:
  - If `x` is `JSON_PARSE('[1]')`, produce `JSON_ARRAY_ELEMENTS(CAST(CAST('[1]' AS JSON) AS JSON))`.
  - If `x` is a native array or an untyped column, keep `UNNEST` with both casts.
