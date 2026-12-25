# BigQuery: `VECTOR_SEARCH` isn't qualified as a table-valued function

With `dialect="bigquery"`, the optimizer mishandles queries like these:

```sql
SELECT * FROM VECTOR_SEARCH(TABLE d.base, 'emb', TABLE d.q, top_k => 5);
SELECT base.id, distance FROM VECTOR_SEARCH(TABLE d.base, 'emb', query_value => [1.0]) AS v JOIN t ON t.id = v.base.id;
```

**Expected**

- It acts as a table source with output columns `query`, `base`, `distance` (no `query` with `query_value =>`). `SELECT *` expands to these, and `distance` is typed `DOUBLE`.
- `base.id` resolves as struct field access.
- Unaliased searches get a generated alias, including when other unaliased sources follow. Explicit aliases and column aliases are honoured.
- Joins (including parenthesized), `PIVOT`/`UNPIVOT`, other table modifiers and comments are preserved. Pivots get aliases. Inside `PIVOT`, struct references resolve against its own input, even if a joined source has that column.
- The function itself needs no catalog/schema lookup.
- Round-trips keep all arguments, including `lexical_search_columns`, `lexical_search_query_value`, `max_distance` and parenthesized query subqueries.
- Unknown named arguments, or unexpected positional ones, raise a parse error.
- Databricks/Spark-family `VECTOR_SEARCH`: Databricks should treat it as an ordinary function, not BigQuery's.

**Related BigQuery pivot bugs**

- `UNPIVOT` outputs value columns *before* the name column: `product, sales, quarter`, not `product, quarter, sales`.
- Integer `PIVOT` values should yield columns `_1`, `minus_1` (for -1), or `<agg_alias>_1` with an aggregate alias.
