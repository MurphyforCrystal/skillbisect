# Support Python 3.15 lazy imports (PEP 810) and dict-comprehension unpacking (PEP 798)

astroid doesn't model two new Python 3.15 constructs.

**Dict unpacking in comprehensions** currently crashes while building the tree:

```python
astroid.extract_node("{**d for d in dicts}")
```

It should produce a `DictComp` shaped like the dict literal `{**d}`:

- `key` is a `nodes.DictUnpack`
- `value` is the unpacked expression (here, the `Name` `d`)

`as_string()` should return exactly `{**d for d in dicts}`. Ordinary dict comprehensions must render as before.

**Lazy imports** are currently indistinguishable from eager ones:

```python
astroid.extract_node("lazy import json")
astroid.extract_node("lazy from pathlib import Path")
```

`Import` and `ImportFrom` nodes should have a boolean `lazy` attribute: `True` for these, and `False` for ordinary imports on **every** supported Python version, including those before 3.15. `as_string()` should keep the `lazy ` prefix, returning the two lines above exactly. Name binding and inference shouldn't change.

**Starred comprehensions** from PEP 798 should also work on 3.15:

- `[*L for L in lists]`, `{*L for L in lists}` and `(*L for L in lists)` have a `Starred` node as `elt` and round-trip through `as_string()`.
- In `[*L for L in [[1, 2], [3, 4]]]`, inferring the starred node's `value` yields `[1, 2]` and `[3, 4]`.
