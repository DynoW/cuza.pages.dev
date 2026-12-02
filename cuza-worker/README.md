# Cloudflare worker for cuza.pages.dev

> SPDX-License-Identifier: AGPL-3.0-only

Test locally

```txt
pnpm install
pnpm run dev
```

Recent uploads

```txt
GET /recent-changes?limit=20
```

Returns the latest uploaded files (newest first) from both `/upload` and `/upload-batch`.
`limit` is optional and clamped between 1 and 100.

Seen-URL state

```txt
GET /state/seen-urls
PUT /state/seen-urls   {"urls": ["https://…"]}
```

The list is stored at `state/seen-urls.json` and deduplicated by URL without
the scheme. The scraper owns this state; the site does not read it.

Auth

Protected routes (`/upload`, `/upload-batch`, `/cleanup-index`, `/trigger-deploy`, `/state/seen-urls`) use:

`Authorization: Bearer <base64(username:UPLOAD_PASSWORD)>`

`GET /index` is public: it returns the same keys that `/file` already serves.

The payload is base64 of the UTF-8 bytes, so the password may contain
non-ASCII characters and `:`.

Upload validation

`/upload` sniffs the `%PDF-` signature in the first 1 KB instead of trusting the
`Content-Type` the browser reports, so a real PDF sent as
`application/octet-stream` is accepted and a renamed non-PDF is rejected.

File serving

`GET /file/:key` streams the PDF from R2 and answers `304 Not Modified` for a
matching `If-None-Match`. It sends
`Cache-Control: public, max-age=604800, stale-while-revalidate=86400, stale-if-error=31536000`,
so a PDF is served from the browser cache for a week without any request, then
revalidated (cheap 304) so a replaced file is picked up, and the cached copy is
kept as an offline fallback for a year.

Deploy trigger

`POST /trigger-deploy` fires the Cloudflare Pages hook stored in the
`DEPLOY_HOOK_URL` secret. It returns `502` when the hook rejects the request, so
CI can surface a real failure. `/upload-batch` stores files only and does not
auto-deploy; the scraper calls `/trigger-deploy` once after a successful batch.

Check and deploy

```txt
pnpm run type-check
pnpm run test
pnpm run deploy
```

**Workers Builds** deploys on pushes that touch `cuza-worker/**`; the manual
commands above are the fallback. See [`docs/architecture.md`](../docs/architecture.md)
for the full data flow.

The code is split into `src/app.ts` (route registration), `src/routes/`
(content, uploads, state), and `src/lib/` (index tree, recent changes, auth,
cleanup, deploy hook, upload validation).

(Optional) use Cloudflare bindings:

[For generating/synchronizing types based on your Worker configuration run](https://developers.cloudflare.com/workers/wrangler/commands/#types):

```txt
pnpm run cf-typegen
```

Pass the `CloudflareBindings` as generics when instantiation `Hono`:

```ts
// src/index.ts
const app = new Hono<{ Bindings: CloudflareBindings }>();
```

> Copyright (c) 2026 Daniel C. (DynoW) — https://github.com/DynoW/cuza.pages.dev
> See [LICENSE](LICENSE) for details
