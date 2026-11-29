# PLAN.md — Simplified, self-running CuzaPages

> **Status:** implemented. The scrape runs as a **Coolify scheduled task** on
> `home2`; GitHub Actions handles CI, worker deploys, and worker/R2
> maintenance. See [`docs/architecture.md`](docs/architecture.md) for the
> current design and [`docs/operations.md`](docs/operations.md) for the
> runbook.

## Goal

Make the project simple to understand, have one obvious way to do each thing,
and require no routine manual work for new PDFs.

## Final architecture

```text
Coolify (home2) ── cuza-scraper container
  ├─ git pull + python -m cuza_scraper scrape --upload --deploy
  ├─ direct fetch ──► subiecte.edu.ro
  ├─ POST /upload-batch / GET/PUT /state/seen-urls ──► Worker ──► R2
  └─ POST /trigger-deploy ──► Pages deploy hook

GitHub Actions ── CI, worker deploy, worker-only maintenance
Astro site ── GET /files, /structure ──► Worker ──► R2
```

- **One CLI:** `web-scraper/cuza_scraper/` with `mapping`, `sources`,
  `scraper`, `worker`, `state`, `config`, `cli`.
- **One state store:** R2 `state/seen-urls.json`; no seen-URL file in git.
- **One schedule:** Coolify scheduled task `Scrape PDFs` (weekdays, 15:05
  Europe/Bucharest during exam months).
- **Three GitHub workflows:** `ci.yml`, `maintenance.yml`, optional
  `deploy-worker.yml`.
- **Two docs:** `architecture.md`, `operations.md`; short package READMEs.

## What was completed

| Item            | Result                                                                              |
| --------------- | ----------------------------------------------------------------------------------- |
| Scraper tooling | `run.sh` (760 lines) and six helper scripts replaced by one CLI and focused modules |
| Tests           | 22 stdlib `unittest` cases for mapping, discovery, exam types, and seen state       |
| Seen state      | Moved to R2; local fallback in `web-scraper/.cache/`                                |
| R2 freshness    | First successful run stored 9 archives / 44 new 2027 model files                    |
| CI              | Format, lint, `astro check`, build, scraper tests                                   |
| Maintenance     | Weekly worker-only health, index cleanup, monthly heartbeat                         |
| Dependencies    | Dependabot for pnpm, GitHub Actions, pip; current action majors                     |
| Docs            | README + architecture + operations; dead files removed                              |
| CORS            | `*.cuza.pages.dev` and localhost accepted                                           |
| Local preview   | Uses `pnpm dev` / `wrangler dev`; no shim                                           |

## Why the scrape is not on GitHub Actions

`subiecte.edu.ro` returns connection timeouts / HTTP 522 from GitHub-hosted
runners and from Cloudflare Workers (US and EU locations). The `home2` server
reaches it directly. A worker `/fetch` proxy and a European Durable Object were
tested and removed because both still received 522. The Coolify task is the
supported path; do not move the scrape back to a GitHub-hosted runner.

## Remaining / optional

- **Branch cleanup:** delete the merged remote `upload-bulk` and
  `fix/source-proxy` branches; decide whether `dev` is still needed; archive and
  delete `git-version` and `old`.
- **Worker deploy:** optionally use Cloudflare Workers Builds (Git integration)
  to remove `deploy-worker.yml` and the `CLOUDFLARE_API_TOKEN` secret.
- **Worker code:** the `app.ts` split is optional; keep it as one readable file
  unless it grows.
- **Backups:** enable R2 versioning or a monthly `rclone` snapshot if the source
  archive might disappear.

## Maintenance reality

The irreducible tasks:

- Coolify server power/OS/updates and the Cloudflare account/DNS.
- Rotating `UPLOAD_PASSWORD` / `CLOUDFLARE_API_TOKEN` if compromised.
- Updating the mapping when the source changes a filename or page structure.
- Major dependency upgrades and content/course updates.

Everything routine is automated: the Coolify task scrapes and deploys, GitHub
CI gates changes, the maintenance workflow cleans the index and keeps schedules
alive, and Dependabot opens dependency PRs.
