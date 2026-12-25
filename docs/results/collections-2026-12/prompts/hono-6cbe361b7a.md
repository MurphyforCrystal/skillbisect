# JSX elements and objects used as attribute values are not escaped

Some non-string attribute values are inserted without escaping, so user input can break out of the attribute:

```tsx
<div title={<span data-label={'x onmouseover=alert(1)//'}>label</span>}>outer</div>
```

**Expected**, with the whole rendered value escaped:

```html
<div title="&lt;span data-label=&quot;x onmouseover=alert(1)//&quot;&gt;label&lt;/span&gt;">outer</div>
```

This must apply to normal JSX and precompiled JSX (`jsxAttr`/`jsxTemplate`), including:

- elements, async components and templates, direct or promised
- the string from awaiting an async element's `toString()`
- promised plain objects, and asynchronous `toString()` results

`raw()` and `html` values (even promised) stay trusted. Rendered JSX used as children stays unescaped. When an element is used as an attribute, its streaming callbacks must not run or add output to the stream; as a child, they still must.

`jsxAttr` should also match normal JSX rendering:

- Boolean attributes: `jsxAttr('disabled', false)` gives an empty string; `true` gives `disabled=""`. Others, such as `data-flag`, keep `"false"`.
- Functions: omit for `on*` and `ref`. For `action`/`formaction`, use the function's attached permalink (escaped) if present, as `<form>` does, otherwise omit. Other keys throw `Invalid prop 'title' of type 'function'...`.

In both renderers:

- `shadowrootclonable`, `shadowrootdelegatesfocus` and `shadowrootserializable` should be boolean attributes.
- `style={null}` or `undefined` should omit the attribute.
