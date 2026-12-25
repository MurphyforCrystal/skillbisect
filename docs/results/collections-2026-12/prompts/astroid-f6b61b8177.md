## `TypeVar`, `ParamSpec`, `TypeVarTuple` and `TypeAlias` nodes lack `qname()` and `pytype()`

PEP 695 type parameters and type aliases are inferred as themselves, but, unlike other inference results, they have no `qname()` or `pytype()`. Code that asks an inferred value for its type crashes with `AttributeError`.

For example, this affects `decoratornames()`, and therefore anything that checks whether a function is a property:

```python
node = astroid.extract_node("""
class Basket[T]:
    @T
    def apple(self): #@
        pass
""")
node.decoratornames()  # AttributeError; expected {"typing.TypeVar"}
```

### Expected

Both `qname()` and `pytype()` should return the name of the corresponding runtime type:

| Node | Result |
|---|---|
| `TypeVar` (`class C[T]`) | `"typing.TypeVar"` |
| `ParamSpec` (`def f[**P]()`) | `"typing.ParamSpec"` |
| `TypeVarTuple` (`def f[*Ts]()`) | `"typing.TypeVarTuple"` |
| `TypeAlias` (`type X = int`) | `"typing.TypeAliasType"` |

```python
alias = astroid.extract_node("type Basket = int")
alias.qname()   # "typing.TypeAliasType"
alias.pytype()  # "typing.TypeAliasType"
```

These nodes should still infer as themselves.

More generally, any node class that is inferred as itself should answer both `qname()` and `pytype()`.

`decoratornames()` on a function decorated with `@slice(0)` should continue to return `{"builtins.slice"}`.
