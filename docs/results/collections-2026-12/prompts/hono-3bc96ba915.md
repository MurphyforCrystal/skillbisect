# Cache middleware should support `QUERY` requests

`cache()` only caches `GET`, so repeating an identical `QUERY` reruns the handler every time:

```ts
app.use('*', cache({ cacheName: 'q', wait: true }))
app.on('QUERY', '/search', async (c) => c.text(await c.req.text()))
```

The second identical request should be served from cache.

**`QUERY` requirements**

- Entries vary by body, `Content-Type`, `Content-Encoding`, `Content-Language` and `Content-Location`, in addition to the URL or `keyGenerator` result and `vary` headers (even if the generated key contains `#`).
- Handlers can still read the body.
- New option `maxQueryBodySize` (bytes, default 65536). Larger actual bodies bypass the cache, regardless of `Content-Length`; exactly the limit is cached.
- Bypass the cache (without calling `caches.open`) when the body is over the limit or unreadable, such as after `c.req.raw.text()` or `c.req.formData()`. After `c.req.text()`, caching must still work.
- Without Web Crypto, bypass `QUERY` only, and report once, when `cache()` is created: `Cache Middleware cannot cache QUERY requests because Web Crypto is not available.`

`onCacheNotAvailable` should receive the reason string, including the existing `Cache Middleware is not enabled because caches is not defined.` Logging by default and `false` to suppress still apply.

**Cache keys**

`GET`, `QUERY` and custom keys must never collide with each other or with real request URLs. Keys should look like this (here `keyGenerator` returns `dynamic-cache-key`):

```
http://localhost/.hono/cache?__hono_cache_key=dynamic-cache-key&__hono_cache_method=GET
```
