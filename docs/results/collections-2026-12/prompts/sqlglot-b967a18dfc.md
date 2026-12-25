# Presto `AT_TIMEZONE` and `WITH_TIMEZONE` aren't translated correctly

Presto/Trino `AT_TIMEZONE` and `WITH_TIMEZONE` are treated as unknown functions and copied to other dialects. They should be understood, and round-trip unchanged in Presto/Trino.

For `SELECT CAST(AT_TIMEZONE(WITH_TIMEZONE(col, 'UTC'), 'America/Los_Angeles') AS TIMESTAMP)`, expected:

- BigQuery: `SELECT DATETIME(TIMESTAMP(col, 'UTC'), 'America/Los_Angeles')`
- DuckDB, Postgres: `SELECT CAST(CAST(col AS TIMESTAMP) AT TIME ZONE 'UTC' AT TIME ZONE 'America/Los_Angeles' AS TIMESTAMP)`

Without the cast, BigQuery should give `TIMESTAMP(DATETIME(TIMESTAMP(col, 'UTC'), 'America/Los_Angeles'))`.

Also:

- Presto's `AT_TIMEZONE`/`AT TIME ZONE` keeps the instant. When its result is in a comparison (even parenthesized), or its input is typed as zoneless (e.g. `CAST(x AS TIMESTAMP)`), BigQuery, DuckDB and Postgres should report it as unsupported and emit `AT_TIMEZONE(value, zone)`. `AT TIME ZONE` from other source dialects must not be affected.
- In BigQuery, any other supported `CAST(x AT TIME ZONE z AS <zoneless type>)` should become `DATETIME(...)`. `SAFE_CAST` and casts with `FORMAT` keep their current form.
- BigQuery `TIMESTAMP(value, zone)` should become Presto `WITH_TIMEZONE`, casting string literals, text-typed or date values to `TIMESTAMP`: `WITH_TIMEZONE(CAST('2008-12-25 15:30:00' AS TIMESTAMP), 'America/Los_Angeles')`.
- Postgres should report `WITH_TIMEZONE` as unsupported unless the zone is a literal named time zone (e.g. `WITH_TIMEZONE(ts, zone)`).
