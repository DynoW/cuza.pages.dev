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

Source proxy

```txt
GET /fetch?url=https://subiecte.edu.ro/...
```

Authenticated, allowlisted to `subiecte.edu.ro` and `subiecte<year>.edu.ro`.
The scraper uses it from GitHub Actions, whose runners cannot reach the source
directly. It streams the upstream response and preserves the status code.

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

Deploy trigger

`POST /trigger-deploy` fires the Cloudflare Pages hook stored in the
`DEPLOY_HOOK_URL` secret. It returns `502` when the hook rejects the request, so
CI can surface a real failure. `/upload-batch` stores files only and does not
auto-deploy; the scraper calls `/trigger-deploy` once after a successful batch.

Deploy

```txt
pnpm run deploy
```

See [`docs/architecture.md`](../docs/architecture.md) for the full data flow.

On `main`, `.github/workflows/deploy-worker.yml` type-checks and deploys the
worker automatically when `cuza-worker/**` changes and the
`CLOUDFLARE_API_TOKEN` repository secret is configured.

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
