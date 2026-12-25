# Inference doesn't narrow values through `and` / `or` conditions

Single conditions such as `x == 3`, `x is None` or `isinstance(x, int)` narrow what a name can infer to. Once they are joined with `and` or `or`, nothing is narrowed.

```python
def f(x=5):
    if isinstance(x, int) and x == 3:
        x  # now: 5, Uninferable. Expected: only Uninferable
    else:
        x  # expected: 5, Uninferable

def g(x=3):
    if x is None or isinstance(x, str):
        x  # now: 3, Uninferable. Expected: only Uninferable
    else:
        x  # expected: 3, Uninferable
```

Expected behaviour:

- All the existing kinds of constraint should work as operands, with any number of operands and any nesting (e.g. `a and (b or c)`, `a or b and c`).
- The `else` branch should follow the negation: `not (a and b)` means either fails, and `not (a or b)` means both fail.
- `Uninferable` results are always kept.
- If an operand is a supported check whose outcome can't be determined (e.g. `isinstance(x, classinfo)` with an unknown `classinfo`), stay conservative. With `x=3`, both branches of `isinstance(x, classinfo) and x == 3`, or of `isinstance(x, classinfo) or x == 5`, should still include `3`.
- If any operand doesn't constrain the variable at all (e.g. `y` in `not x and y` or `not x or y`), ignore the **whole** boolean expression for `x`. This includes nested cases: in `x is not None and (not x and y)`, even the `x is not None` part must not narrow anything, so a module-level `x = None` still infers as `None` inside that `if`.
