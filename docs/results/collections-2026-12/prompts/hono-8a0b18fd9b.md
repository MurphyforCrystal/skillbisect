# RegExpRouter: report unsupported paths in `add()`, and fix related matching bugs

`RegExpRouter` accepts conflicting routes and only throws `UnsupportedPathError` at the first `match()`. The offending `add()` call should throw it instead.

```ts
router.add('GET', '/reg-exp/router', 'foo')
router.add('GET', '/reg-exp/:id', 'bar') // should throw here
```

This applies in either registration order, and to cases such as:

- `/:user/entries` + `/entry/:name`
- `/:type/:id` + `/:class/:id`
- `/:id/:action` + `/posts/:id`
- `/:id/:action{create|update}` + `/:id/:action{delete}`
- `/foo/:capture{ba(r|z)}` on its own

Conflicts are per method. `ALL` routes conflict with method-specific ones, but `GET /reg-exp/router` and `POST /reg-exp/:id` must both work.

Expected behavior, regardless of registration order:

- `/a` + `/:x{a}` throws.
- `/foo/bar` + `/:y{b}` both work, as do `/foo/:p` + `/:x{a}`.
- `/a/c` + `/:x{a}/b`: `/a/b` matches with `x = 'a'`.
- `/:x{.}` (a lone regexp metacharacter) throws.
- `/w/*/x` + `/w/:id/y`: `/w/123/y` gives `id = '123'` (currently the value can be lost).
- `/a*` + `/a/*`: for `/a`, the `/a*` handler comes first.
- `/api/:x` + `/api/*`: `/api/foo` returns both, `:x` first.
- `/v1/name:activate` + `/v1/name2`: both are plain static paths.

Other matching behavior should stay the same.
