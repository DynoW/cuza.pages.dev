# Architecture

This is the one-page explanation of how CuzaPages is wired together. If you
only read one document, read this one.

## Overview

```text
subiecte.edu.ro
      │  HTTPS, falling back to HTTP
      ▼
GitHub Actions ── python -m cuza_scraper scrape ──► Cloudflare Worker (Hono)
      │                                                   │
      │  POST /upload-batch                               ├── R2: PDFs
      │  GET/PUT /state/seen-urls                         ├── R2: index.json
      │  POST /trigger-deploy                            ├── R2: recent-changes.json
      │                                                   └── R2: state/seen-urls.json
      ▼                                                        │
Cloudflare Pages deploy hook ◄────────────────────────────────┘
      │
      ▼
Static Astro site ── GET /files, /structure ──► Worker ──► R2
```

- The **Astro site** is static. At build time it reads `/structure` and
  `/files` from the worker, then generates subject/page routes.
- The **worker** is the only process allowed to touch R2. It also serves PDFs
  and triggers the Pages build hook.
- The **scraper** is a Python CLI. It discovers archives, uploads PDFs in
  batches, and stores its own seen-URL state in R2.
- **GitHub Actions** runs the scraper on a schedule, checks PRs, and performs
  maintenance.

## R2 layout

| Object                   | Purpose                                                        |
| ------------------------ | -------------------------------------------------------------- |
| `index.json`             | Nested subject → page → year → exam-type tree; leaves are keys |
| `recent-changes.json`    | Last 100 uploads, newest first                                 |
| `state/seen-urls.json`   | `{ urls, updatedAt }` used by the scraper                      |
| `{subject}/pages/...pdf` | The exam PDFs themselves                                       |

The index is a cache: it is written on upload and reconciled weekly by the
maintenance workflow. Losing it only costs a rebuild/cleanup, not PDFs.

## Path rules

### Scraper-created keys

```text
{subject}/pages/{subcategory}/{year}/{exam-type}/{filename}
```

- `subject` comes from `web-scraper/cuza_scraper/mapping.py`.
- `subcategory` is `bac` unless the filename matches a known variant
  (`real`, `uman`, `mate-info`, `tehnologic`, `anorganica`, `organica`, …).
- `exam-type` is `Model`, `Simulare`, `Sesiunea-I`, `Sesiunea-II`,
  `Sesiunea-speciala`, or one of the reserve variants.
- Bareme for informatics are copied to the matching C and Pascal
  subcategories when both variants exist in the same archive.

### Site lookups

`cuza-worker/src/app.ts` resolves the (subject, page) pair to an index path:

| Subject/page                | Index path                 |
| --------------------------- | -------------------------- |
| `admitere` + `fizica`       | `admitere/fizica/admitere` |
| `admitere` + `fizica/extra` | `admitere/fizica/extra`    |
| any subject + `extra`       | `{subject}/extra`          |
| any other subject/page      | `{subject}/pages/{page}`   |

The `extra` tree is returned alongside every page response by `/files`, which
is why the UI can show extra materials without a second request.

## Seen-URL state

Source URLs are compared **without the scheme**:

```text
http://subiecte.edu.ro/…/a.zip  ==  https://subiecte.edu.ro/…/a.zip
```

That matters because `subiecte.edu.ro` serves some pages only over HTTP while
others work over HTTPS. The worker stores one canonical entry per archive,
preferring HTTPS when both schemes are present.

State lives at `state/seen-urls.json` in R2:

- `GET /state/seen-urls` (auth) returns `{ urls, updatedAt }`.
- `PUT /state/seen-urls` (auth) replaces the list with `{ urls }`.
- `web-scraper/seen_urls.txt` is a one-time seed. If R2 state is empty and the
  file exists, the first upload run imports it. After that run you can delete
  the file.

Failed archives are intentionally **not** marked seen, so the next run retries
them. Successful re-uploads are idempotent.

## Workflows

| Workflow            | Trigger                                | Purpose                                           |
| ------------------- | -------------------------------------- | ------------------------------------------------- |
| `ci.yml`            | push / PR                              | format, lint, type-check, build, scraper tests    |
| `watchtower.yml`    | schedule + manual (main only)          | scrape, upload, deploy                            |
| `maintenance.yml`   | weekly + manual                        | health check, index cleanup, monthly heartbeat    |
| `deploy-worker.yml` | push to main touching `cuza-worker/**` | type-check and deploy the worker (optional token) |

The scrape workflow is read-only in git. The only automated commit is the
monthly heartbeat in `maintenance.yml`, which keeps GitHub from disabling
schedules after 60 days without repository activity.

## Branch model

- `main` — production. Scheduled scraping, R2 state, and worker deploys target
  it.
- `feat/*` — short-lived branches. CI runs; nothing writes production.
- `dev` — optional. Keep only if the Pages project needs a long-lived preview
  branch; otherwise use PR previews.
- `git-version`, `old` — archived; delete after tagging.

## Configuration

| Name                   | Where              | Purpose                          |
| ---------------------- | ------------------ | -------------------------------- |
| `PUBLIC_WORKER_URL`    | repo variable      | Worker base URL                  |
| `UPLOAD_PASSWORD`      | repo secret        | Bearer auth for protected routes |
| `CLOUDFLARE_API_TOKEN` | repo secret (opt.) | Worker deploy workflow           |
| `DEPLOY_HOOK_URL`      | worker secret      | Cloudflare Pages deploy hook     |

Protected routes use:

```text
Authorization: Bearer <base64(scraper:UPLOAD_PASSWORD)>
```

## Failure semantics

- **Source page down:** discovery logs it; other pages continue. A completely
  dead source is caught by the maintenance health check.
- **Download or bad ZIP:** the archive stays unseen and is retried.
- **Upload failure:** the archive stays unseen; the run exits non-zero.
- **Unknown subject/format:** no key is built, the archive stays unseen, and
  the run exits non-zero so the mapping is updated.
- **Deploy hook failure:** `/trigger-deploy` returns 502; the workflow fails
  and the next scheduled run retries the deploy even if no new PDFs exist.
