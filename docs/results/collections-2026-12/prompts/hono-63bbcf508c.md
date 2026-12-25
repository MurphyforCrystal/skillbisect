# TrieRouter doesn't match suffix wildcard routes like `/assets*`

A route whose last segment ends in `*`, such as `/assets*`, isn't treated as a wildcard by `TrieRouter`. This also affects `Hono` apps when the default router falls back to it:

```ts
const app = new Hono()
const sub = new Hono()
sub.post('/items', (c) => c.text('items'))
sub.post('/:slug', (c) => c.text('slug'))
app.route('/api', sub)
app.get('/assets*', (c) => c.text('asset'))

await app.request('/assets/app.js') // now: 404; expected: 200 "asset"
// app.router.name is 'SmartRouter + TrieRouter'
```

## Expected behavior

A trailing `*` attached to text in the final segment should match any path continuing from that prefix:

- `/assets*` matches `/assets`, `/assets-v2` and `/assets/app.js`, but not `/asset`.
- The prefix is literal, including regex characters: `/file.+*` matches `/file.+js`, but not `/fileZZjs`.
- Matching must not depend on registration order. For example, registering `/assets*/x` and then `/assets*` must still let `/assets/app.js` match `/assets*`. Only the `/assets*` handler should be returned for that path.
- These matches add no params.

Existing behavior for standalone `*` segments, named and regex params, optional params, and handler ordering by registration should stay the same.
