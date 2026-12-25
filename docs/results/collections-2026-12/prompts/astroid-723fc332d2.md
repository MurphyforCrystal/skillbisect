# `block_range()` should treat `else` as its own block

`block_range(lineno)` is inconsistent across compound statements. A clause header often returns only its own line, or a range unrelated to its block. This stops tools such as pylint from applying a disable to just one block, including `else`.

It should behave consistently for `if`, `for`, `while`, `try` and `try`/`except*`: a clause header returns `(lineno, last line of that clause's block)`.

```python
while x:     # 1
    pass     # 2
else:        # 3
    pass     # 4
```

Expected: `block_range(1) == (1, 2)`, `(2) == (2, 2)`, `(3) == (3, 4)`, `(4) == (4, 4)`. Currently line 1 gives `(1, 1)`.

```python
if 1:          # 1
    print()    # 2
elif (         # 3
    2          # 4
    and 3      # 5
):             # 6
    print()    # 7
else:          # 8
    # comment  # 9
    raise      # 10
```

On the `if` node, expected results are:

- 1 → `(1, 2)`
- 3, 4, 5, 6 → `(n, 7)`
- 8 → `(8, 10)`, and 9 → `(9, 10)`
- 2, 7, 10 → `(n, n)`

For `try` statements, the `try:`, `except SomeError:`, `else:` and `finally:` lines should each extend to the end of their own block. Currently they return `(n, n)`. Lines inside those one-statement blocks still return `(n, n)`.

What must stay the same:

- A `lineno` before the statement returns `(lineno, statement's last line)`.
- `Module.block_range()` is unaffected.

Please add a ChangeLog entry.
