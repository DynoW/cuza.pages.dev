# Architecture

This is the one-page explanation of how CuzaPages is wired together. If you
only read one document, read this one.

## Overview

```text
Coolify server (home2)
  └─ cuza-scraper container
       ├─ git pull + python -m cuza_scraper scrape --upload --deploy
       ├─ direct fetch ──────────────► subiecte.edu.ro
       ├─ POST /upload-batch ────────► Worker ──► R2 (PDFs, index, recent)
       ├─ GET/PUT /state/seen-urls ──► Worker ──► R2 (state/seen-urls.json)
       └─ POST /trigger-deploy ──────► Worker ──► Pages deploy hook

GitHub Actions ── CI only
Cloudflare Workers Builds ── worker deploy
Static Astro site ── GET /files, /structure ──► Worker ──► R2
```

- The **Astro site** is static. At build time it reads `/structure` and
  `/files` from the worker, then generates subject/page routes.
- The **worker** is the only process allowed to touch R2. It also serves PDFs
  and triggers the Pages build hook.
- The **scraper** is a Python CLI. It discovers archives, uploads PDFs in
  batches, and stores its seen-URL state in R2.
- The **scrape runs on the Coolify server**, because `subiecte.edu.ro` blocks
  GitHub-hosted runners and Cloudflare Workers. GitHub Actions handles CI;
  Workers Builds deploys the worker; Coolify runs the scrape and cleanup.

## R2 layout

| Object                   | Purpose                                                        |
| ------------------------ | -------------------------------------------------------------- |
| `index.json`             | Nested subject → page → year → exam-type tree; leaves are keys |
| `recent-changes.json`    | Last 100 uploads, newest first                                 |
| `state/seen-urls.json`   | `{ urls, updatedAt }` used by the scraper                      |
| `{subject}/pages/...pdf` | The exam PDFs themselves                                       |

The index is a cache: it is written on upload and reconciled by the cleanup
step in the Coolify task. Losing it only costs a rebuild/cleanup, not PDFs.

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
- Local runs use `web-scraper/.cache/seen_urls.txt`.
- There is no seen-URL file in git.

Failed archives are intentionally **not** marked seen, so the next run retries
them. Successful re-uploads are idempotent.

## Automation

| Job                | Where                         | Purpose                                                    |
| ------------------ | ----------------------------- | ---------------------------------------------------------- |
| `ci.yml`           | GitHub, push / PR             | format, lint, unit tests, type-check, build, scraper tests |
| **Workers Builds** | Cloudflare, worker changes    | install, type-check, deploy the worker                     |
| **Scrape PDFs**    | Coolify, weekdays 15:05 local | cleanup the index, scrape, upload, deploy                  |

GitHub Actions has no scheduled workflows, so no keep-alive commit is needed.

## Branch model

- `main` — production. The Coolify task checks out `main` and `git pull`s
  before each run, so merges reach the scraper on the next schedule.
- `feat/*` — short-lived branches. CI runs; nothing writes production.
- `old` — pre-R2 archive. Keep until its unique PDFs are backed up.
- Tag `archive/pre-r2-2026-02` — immutable snapshot of the old `git-version`
  branch (Astro 5, 828 PDFs). The branch itself is deleted.

## Configuration

| Name                | Where                                | Purpose                          |
| ------------------- | ------------------------------------ | -------------------------------- |
| `PUBLIC_WORKER_URL` | repo variable + Coolify env          | Worker base URL                  |
| `UPLOAD_PASSWORD`   | GitHub secret + Coolify env + worker | Bearer auth for protected routes |
| `DEPLOY_HOOK_URL`   | worker secret                        | Cloudflare Pages deploy hook     |

Protected routes use:

```text
Authorization: Bearer <base64(scraper:UPLOAD_PASSWORD)>
```

The base64 payload is UTF-8, so a non-ASCII password works from both the browser
form and the scraper. `/upload` sniffs the `%PDF-` signature instead of trusting
the browser-reported `Content-Type`.

## Failure semantics

- **Source page down:** discovery logs it; other pages continue. The Coolify
  task log is the source of truth for source failures.
- **Source unreachable from GitHub/Cloudflare:** expected; never move the
  scrape back to a GitHub-hosted runner.
- **Download or bad ZIP:** the archive stays unseen and is retried.
- **Upload failure:** the archive stays unseen; the run exits non-zero.
- **Unknown subject/format:** no key is built, the archive stays unseen, and
  the run exits non-zero so the mapping is updated.
- **Deploy hook failure:** `/trigger-deploy` returns 502; the Coolify task
  fails and the next run retries the deploy even if no new PDFs exist.
