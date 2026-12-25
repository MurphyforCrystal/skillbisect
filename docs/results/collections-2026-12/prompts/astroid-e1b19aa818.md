# Inferring numpy-heavy code is very slow and uses a lot of memory

Linting files that use numpy heavily is very expensive. Astropy's `test_quantity.py` takes about 60 s and 267 MB. The `ndarray` class is rebuilt from source on every inference, thousands of times per file:

```python
import numpy
numpy.ndarray  #@
numpy.ndarray  #@
```

Each line currently infers to a different `ClassDef`. Both should give the same object until `AstroidManager().clear_cache()`, after which a new one is built.

**Requirements**

- Add `astroid.builder._extract_constant_node(code: str)`. It extracts a node like `extract_node` does for a single node, but the same code returns the same node, until `clear_cache()`. Different code returns a different node.
- Analysed code must not modify these shared trees. For example, after analysing `apple = numpy.ndarray((1, 2)); apple.shape = (1,); apple.color = "red"`, including when the array comes from another module:
  - `color` must not appear in the class's `instance_attrs`.
  - `numpy.ndarray((2, 2)).shape` must not pick up the assigned tuple.
- Similarly, `Basket.flavor = "sweet"`, where `Basket` is another module's alias of `numpy.ndarray`, must not add `flavor` to the class's `locals`.
- With `transform = inference_tip(fn)`, all nodes passed to `transform(node)` should share one identical inference wrapper, not get one each. `transform(node, other_fn)` must still use `other_fn`.

Memory should also be reduced elsewhere where nodes carry avoidable per-node caches. Inference results, including constraint narrowing (guards in an `if` body must not affect its `else`), must not regress.
