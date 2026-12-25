# Wildcard routes miss requests and skip middleware

Wildcard matching is inconsistent across routers, and `RegExpRouter` can drop middleware or lose its params.

```ts
router.add('GET', '/v1/:a/*', mw)
router.add('GET', '/v1/*/b', h)
// GET /v1/x/b: both should run, in registration order; mw gets { a: 'x' }

router.add('GET', '/x*/*', h2) // should match /x, /xz, /xz/y, /x/y/z
```

Expected in all routers:

- Every matching route applies, in registration order, with only its own params (unnamed `*` adds none). This holds for dynamic and static paths, `ALL` and specific methods, and overlapping wildcards such as `/x/a*` with `/x/a/*`, `/p/x*/*` with `/p/x`, or `/:a/b/*` with `/:aaaaaaa/*`.
- `/foo/*/*` matches `/foo/x`, `/foo/x/`, `/foo/x/y/z`, but not `/foo`, `/foo/`, `/foo//`, `/foo//bar`.
- `/x*/y*/*` matches `/x*/y`, `/x*/y/z`, `/x*/y*`, once per registration. The same handler registered on two overlapping routes is returned twice.
- In `LinearRouter`, a non-segment-ending `*` is literal: `/x*y` and `/x*y/*` match `/x*y`.

`PreparedRegExpRouter` must capture middleware params on static paths. For `/prefix/:x{a}/*` plus `/prefix/a/static`, matching the latter gives:

```ts
[[[mw, { x: 1 }], [h, {}]], ['/prefix/a/static', 'a']]
// POST: [[], ['/prefix/a/static', 'a']]
```

`buildInitParams` stores that stash (a plain array, cut after the last referenced capture) in the static map; the relocate entry is `[[[2, '/prefix/a/static'], { x: 1 }]]`. `serializeInitParams` must round-trip `undefined` captures (currently `null`).
