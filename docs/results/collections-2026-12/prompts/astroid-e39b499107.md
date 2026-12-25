# Names imported in an enum class body are not treated as enum members

At runtime, a name bound by an import inside an enum body becomes a member, just like an assigned name. astroid infers it as the plain imported object, and leaves it out of `__members__`.

```python
import enum

class LogLevel(enum.IntEnum):
    from logging import CRITICAL as CRITICAL_LEVEL, DEBUG

LogLevel.DEBUG        # now: Const 10; expected: instance with pytype ".LogLevel.DEBUG"
LogLevel.__members__  # expected keys, in order: "CRITICAL_LEVEL", "DEBUG"
```

`LogLevel.DEBUG.value` should infer to `10`, and `LogLevel.CRITICAL_LEVEL.value` to `50`.

This applies to both `from x import y` and `import x`, with or without `as`. For example, with `import json as JSON` in an `Enum` body, `JSON` is a member whose `value` infers to the module.

Imported descriptors must **not** become members, matching `Enum` at runtime. This covers functions, lambdas, and classes that define or inherit `__get__`, `__set__` or `__delete__`. Other imported classes are members.

```python
class Color(enum.Enum):
    from os.path import join
    from functools import cached_property
    from collections import OrderedDict
    RED = 1
```

Here `__members__` should contain only `OrderedDict` and `RED`. `Color.join` should still infer to an unbound method named `join`, and `Color.join("a", "b")` should still be inferable without raising `InferenceError`.
