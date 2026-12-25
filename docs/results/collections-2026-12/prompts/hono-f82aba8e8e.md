## Add a `classNameSlug` option to `createCssContext` for readable class names

Generated class names are always hashes like `css-1234567890`, which makes debugging hard. I'd like to customize them:

```ts
const { css } = createCssContext({
  id: 'x',
  classNameSlug: (hash, label, styleString) => (label ? `h-${label}` : hash),
})
css`/* hero section */ color: red;` // class "h-hero-section" instead of "css-…"
```

**Requirements**

- Works in both the server `createCssContext` and the `jsx/dom` one.
- Applies to `css`, `cx`, `keyframes` and `viewTransition`, including references to those names in other styles.
- `hash` is the default `css-…` name. `label` is the CSS comment label, trimmed, with whitespace runs replaced by `-` (empty if none). `styleString` is the minified CSS.
- A returned value is valid only if it matches `^-?[_a-zA-Z][_a-zA-Z0-9-]*$`. So `name!` and `1hero` are invalid.
- For keyframes, `default`, `inherit`, `initial`, `none`, `revert`, `revert-layer` and `unset` (any case) are also invalid.
- Invalid values fall back to the hash and call a new optional `onInvalidSlug(slug)` option with the returned string. Without it, `console.warn` logs `Invalid slug: <slug>`.
- An empty string silently falls back to the hash.
- Export the types `ClassNameSlug` and `OnInvalidSlug` from the CSS helper.
- Without `classNameSlug`, output must be exactly as before.
