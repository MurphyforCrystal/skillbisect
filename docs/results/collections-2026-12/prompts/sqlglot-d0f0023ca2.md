# Trino/MySQL binary hex literals and hex MD5 are mistranslated to PostgreSQL

**Binary literals.** In PostgreSQL, `x'...'` is a bit string, but sqlglot emits it for binary values:

- Trino `X'00FF'` currently gives `x'00FF'`; it should give `DECODE('00FF', 'hex')`.
- This applies to any binary hex literal written to PostgreSQL, including ones from MySQL or Dune. Odd digit counts get a leading zero: MySQL `0xF` → `DECODE('0F', 'hex')`.

**PostgreSQL input.**

- `x'00F'` must still round-trip unchanged, and type annotation should report `BIT` (Trino `X'00FF'` stays `BINARY`).
- `0xFF` and `0x_FF` are integers and should output `255`.

**MD5.** `MD5` in PostgreSQL already returns lowercase hex.

- Trino `LOWER(TO_HEX(MD5(TO_UTF8('abc'))))` should become `MD5(CONVERT_TO('abc', 'utf-8'))`.
- `LOWER(TO_HEX(MD5(X'')))` should become `MD5(DECODE('', 'hex'))`.
- `TO_HEX(MD5(X'00FF'))` should become `UPPER(MD5(DECODE('00FF', 'hex')))`.

These must give the same results with or without running `annotate_types` first.

**Trino whitespace.** Trino ignores Unicode White_Space inside hex literals, including tabs, newlines and non-breaking spaces:

- `X'0 0<tab>F<newline>F<U+00A0>'` → `x'00FF'`
- `X' '` → `x''`
- `X' FF'` is valid.

An odd number of digits after removing whitespace (`X'0 FF'`) must raise `TokenError`. So must U+001C through U+001F, which are not White_Space (e.g. `X'F\x1cF'`).
