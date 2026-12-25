# Optimizer treats `NOT NULL` columns as non-null after outer joins, changing query results

With a schema declaring columns `nullable=False`, `annotate_types` marks them `meta["nonnull"] = True` even when an outer join can fill them with NULL. `optimize` then simplifies incorrectly:

```sql
SELECT l.k FROM l LEFT JOIN r USING (k) WHERE r.flag OR NOT r.flag
```

The filter is removed, so unmatched rows are returned. Optimized queries should return the same results as the originals.

Expected:

- Columns from a null-supplying side (LEFT, RIGHT, FULL, POSITIONAL, including nested or parenthesized joins and correlated references) keep their data type, but have `nullable` unset (`None`) and no `nonnull` meta. Inner, cross and semi joins, and preserved sides, stay non-null. A correlated reference follows the source it actually resolves to.
- Re-annotating a tree after its joins change must clear stale `nonnull` on columns and enclosing expressions.
- Through CTEs and subqueries, including whole-row struct fields, only direct non-null columns and literals remain `NOT NULL`. Computed expressions (e.g. `NULLIF`, array indexing, scalar subqueries) and all set-operation outputs have `nullable` unset. ClickHouse `SELECT 1` projected through a CTE stays non-null `UInt8`.
- Schema `DataType` objects must not be mutated.

Also, `pushdown_predicates` mishandles duplicate output names:

```sql
SELECT s.a FROM (SELECT x.a, y.a, x.b FROM x CROSS JOIN y) AS s WHERE s.a = 1 AND s.b = 2
```

`s.a = 1` must not be pushed down, while `s.b = 2` still should be.
