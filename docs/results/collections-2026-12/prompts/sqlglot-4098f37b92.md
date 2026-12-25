# Presto/Trino: MD5 and SHA functions generate SQL with invalid input or output types

Presto's `MD5`, `SHA1`, `SHA256` and `SHA512` only accept `VARBINARY`, but transpiled queries can pass them text:

- `SELECT MD5(name) FROM t` (Postgres) gives `LOWER(TO_HEX(MD5(name)))`. Expected: `LOWER(TO_HEX(MD5(CAST(name AS VARBINARY))))`.
- Hex-returning SHA1 (e.g. Exasol `SHA(x)`) gives `SHA1(x)`. Expected: `LOWER(TO_HEX(SHA1(CAST(x AS VARBINARY))))`.

Expected input handling for Presto and Trino:

- String literals become `TO_UTF8('abc')`, for both hex-returning and raw-digest functions. For example, Postgres `SHA256('abc')` gives `SHA256(TO_UTF8('abc'))`.
- Other text-typed inputs (declared or inferred, including via `annotate_types`) become `CAST(x AS VARBINARY)`, not `TO_UTF8(x)`, for both kinds. An inferred `VARCHAR` may really be binary at runtime.
- `CHAR`/`NCHAR` inputs need `CAST(CAST(x AS VARCHAR) AS VARBINARY)`.
- Inputs of unknown type are cast to `VARBINARY` for hex-returning functions, but left unchanged for raw-digest ones. So native Trino `MD5(x)` still round-trips.
- Known binary inputs stay unchanged.
- Parentheses around an input must not change which rule applies. They are preserved, e.g. `CAST(CAST((CAST('abc' AS CHAR(3))) AS VARCHAR) AS VARBINARY)`.

For example, native Trino `MD5(CONCAT(x'00', x'FF'))` stays as is without type annotation. After `annotate_types`, it becomes `MD5(CAST(CONCAT(x'00', x'FF') AS VARBINARY))`.

Unsupported SHA2 lengths should still be reported as before.
