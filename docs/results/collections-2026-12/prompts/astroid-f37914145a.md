# `numpy.dtypes` classes such as `StringDType` can't be inferred

NumPy creates the DType classes at import time, so astroid can't infer them, and pylint reports false `no-member` errors:

```python
import numpy as np
np.dtypes.StringDType  # should infer to a class

from numpy.dtypes import StringDType
StringDType()  # should infer to an instance of numpy.dtypes.StringDType
```

Each name should infer to exactly one class of that name, inheriting from `numpy.dtype`. This should work even for aliases.

Each class needs its own `__init__`, not `numpy.dtype`'s `(obj, align, copy)`:

- `BytesDType`, `StrDType`: `(self, size, /)`
- `VoidDType`: `(self, length, /)`
- `DateTime64DType`, `TimeDelta64DType`: `(self, unit, /)`
- `StringDType`: `(self, *, na_object=None, coerce=True)`; instances have inferable `na_object` and `coerce` attributes
- All others: `(self)`

Please provide this in a new module, `astroid/brain/brain_numpy_dtypes.py`, exporting `DTYPE_CLASS_NAMES`, a tuple of these strings:

- `BoolDType`, `ObjectDType`, `BytesDType`, `StrDType`, `VoidDType`, `StringDType`
- `ByteDType`, `UByteDType`, `ShortDType`, `UShortDType`, `IntDType`, `UIntDType`, `LongDType`, `ULongDType`, `LongLongDType`, `ULongLongDType`
- `Int8DType`, `UInt8DType`, `Int16DType`, `UInt16DType`, `Int32DType`, `UInt32DType`, `Int64DType`, `UInt64DType`
- `Float16DType`, `Float32DType`, `Float64DType`, `LongDoubleDType`
- `Complex64DType`, `Complex128DType`, `CLongDoubleDType`
- `DateTime64DType`, `TimeDelta64DType`
