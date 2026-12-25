# Huge `%` format widths make inference allocate gigabytes

Inferring a tiny, possibly untrusted snippet makes astroid build the whole formatted result in memory:

```python
"%1000000000d" % 1
"%.*f" % (1000000000, 1.0)
```

**Expected:** if a width or precision in old-style formatting exceeds `1e8`, the result should infer as `Uninferable`, without building the string. This matches the existing size limits on repetition and concatenation.

This should cover:

- widths and precisions, with or without flags (e.g. `"%-1000000000s" % "x"`, `"%.1000000000f" % 1.0`)
- `*` width or precision taken from the arguments, including a large negative width (`"%*s" % (-1000000000, "x")`)
- mapping keys, including keys containing parentheses (`"%((x))1000000000s" % {"(x)": "y"}`)
- bytes templates (`b"%1000000000d" % 1`)
- augmented assignment (`x = "%1000000000d"; x %= 1`)
- direct binary-operator inference on the constant node (`infer_binary_op`), not only `.infer()` on the whole expression

**Must stay the same:** ordinary formatting still infers the exact value:

- Length modifiers still work: `"%ld" % 5` gives `"5"`.
- Large argument *values* that aren't used as a width or precision don't count: `"%*d %d" % (5, 7, 200000001)` gives `"    7 200000001"`.
