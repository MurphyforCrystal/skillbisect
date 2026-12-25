## `qualify_columns` doesn't expand GROUP BY positions inside ROLLUP, CUBE or GROUPING SETS

`SELECT a, b, SUM(b) FROM x GROUP BY ROLLUP (1, 2)` keeps the integers. It should become `ROLLUP (x.a, x.b)`. Likewise, `GROUP BY 1, ROLLUP (2), CUBE (1, 2)` and `GROUPING SETS ((1, 2), (1), ())` should be fully expanded, allowing unused projections to be pruned afterwards.

Engines disagree on less simple cases, so **all nested numbers must stay as written** if any of these apply:

- A column also appears directly in GROUP BY or in a grouping: `ROLLUP (a, 1)`.
- A nested number is anywhere other than directly in ROLLUP/CUBE/GROUPING SETS, or in a tuple/parentheses directly within GROUPING SETS: `CUBE ((1, 2), 1)`, ClickHouse `ROLLUP ((a, 0))`.
- A number is out of range (including 0).
- Any projection up to the highest position isn't a plain column: expressions, constants, stars, DuckDB `MIN(COLUMNS(*))`. With no schema, `SELECT t.*, t.a AS z FROM t GROUP BY ROLLUP (1, 2)` must not raise.
- Two different positions name the same column, ignoring quoting (`x."a"` and `x.a`).
- Any position couldn't be expanded as a plain top-level one (e.g. BigQuery `SELECT t.id AS t ... FROM tbl AS t`).

Top-level positions still expand as before, even when nested ones stay: `ROLLUP (1), 2` becomes `ROLLUP (1), x.a`. Top-level parenthesized numbers, such as `GROUP BY (1), (2)`, stay unchanged.

Hive reads GROUP BY numbers as values by default, so it must keep all of them, including `GROUP BY 1`. Spark2, Spark and Databricks still treat them as positions. Expose this as a boolean dialect setting, `GROUP_BY_POSITIONS`.
