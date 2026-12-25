# Every call node runs 19 separate builtin-inference checks

**Now:** astroid registers a separate call transform for each of 19 builtins, so every `Call` node runs 19 predicates that repeat the same type and name checks. This slows down module transformation.

**Expected:** each `Call` node is checked once, by a single predicate and transform that handle all these builtins by name. Inference results must stay the same:

```python
bool(1)                    # Const True
dict.fromkeys(['a', 'b'])  # Dict with keys 'a', 'b'
```

The builtins are `bool`, `super`, `callable`, `property`, `getattr`, `hasattr`, `tuple`, `set`, `list`, `dict`, `frozenset`, `type`, `slice`, `isinstance`, `issubclass`, `len`, `str`, `int` and `dict.fromkeys`.

The single predicate must be importable as `_builtin_dispatch_predicate` from `astroid.brain.brain_builtin_inference`. It takes a `nodes.Call` and returns a boolean: `True` for calls that builtin inference handles, and `False` otherwise. For example, it returns `False` for:

```python
not_a_builtin(1, 2)
list.fromkeys([1, 2])
dict.values()
(lambda x: x)(1)
```

The existing exception for the standard library's `re` module must remain. There, the `type(...)` calls in `Pattern = type(...)` and `Match = type(...)` are not claimed by builtin inference (the predicate returns `False`), because the `re` support handles them.
