# Crash when inferring `__get__` on a `functools.partial` object

Inferring code that binds a partial object through the descriptor protocol crashes astroid instead of returning a result:

```python
import astroid

bound, result = astroid.extract_node("""
from functools import partial

def test(x):
    return x

p = partial(test, x=1)
a = p.__get__({})
a #@
a() #@
""")
next(bound.infer())
next(result.infer())
```

**Expected:**

- `a` infers to an `astroid.BoundMethod` whose underlying function (`inferred._proxied._proxied`) is still an `astroid.objects.PartialFunction`.
- `a()` infers to a `Const` with value `1`. The arguments and keywords pre-filled by `partial` must survive the binding, including those accumulated from nested partials.

**Related problem:** the inferred partial object reports wrong end positions. `end_lineno` and `end_col_offset` are both `0`. They should match those of the wrapped function, just as `lineno` and `col_offset` already do.

For example, here the inferred value of `p` should have `lineno == 3`, `col_offset == 0`, `end_lineno == 5` and `end_col_offset == 16`:

```python
from functools import partial

def test(a, b):
    """Docstring"""
    return a + b
p = partial(test, 1)
```

(The snippet starts with a blank line, as in a triple-quoted string.)

Existing inference of ordinary partial calls, and of `__get__` on regular functions, should keep working as it does now.
