# Operations

Runbook for the routine and rare tasks. Architecture lives in
[`architecture.md`](architecture.md).

## Local setup

```bash
cd web-scraper
python -m pip install -r requirements.txt
cp .env.example .env   # fill in UPLOAD_PASSWORD if you need writes
python -m cuza_scraper doctor
```

`doctor` checks the worker, the batch/state routes, the source pages, and the
seen-URL state. It needs a network that can reach the source.

## Daily work

```bash
# What would the next run do?
python -m cuza_scraper scrape --dry-run

# Upload new archives and rebuild the site (run from the source network)
python -m cuza_scraper scrape --upload --deploy

# Save a local snapshot instead
python -m cuza_scraper scrape --year 2026 2027

# Health check
python -m cuza_scraper doctor
```

## Coolify scheduled scrape

Production scraping runs on the `home2` Coolify server, not on GitHub.

| Setting               | Value                                                                                                                                                                                    |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project               | Sandbox                                                                                                                                                                                  |
| App                   | `cuza-scraper`                                                                                                                                                                           |
| Server                | `home2`                                                                                                                                                                                  |
| Scheduled task        | `Scrape PDFs`                                                                                                                                                                            |
| Schedule              | `5 15 * 3,5,6,7,8,9,10,11,12 1-5` (weekdays, 15:05 Europe/Bucharest)                                                                                                                     |
| Command               | `git -C /app pull --ff-only && cd /app/web-scraper && python -m pip install -q -r requirements.txt && python -m cuza_scraper cleanup && python -m cuza_scraper scrape --upload --deploy` |
| Environment variables | `PUBLIC_WORKER_URL`, `UPLOAD_PASSWORD`                                                                                                                                                   |

The container stays alive with `sleep infinity`; the scheduled task runs inside
it. **Coolify → Sandbox → cuza-scraper → Scheduled Tasks** shows the run history
and logs.

Manual run:

1. Open the task in Coolify and click **Run now**, or call
   `POST /api/v1/applications/<app-uuid>/scheduled-tasks/<task-uuid>/execute`.
2. Check the execution log for `Batch uploaded` and `Deploy triggered
successfully`.

Code updates: the task runs `git pull` and `pip install` before each scrape, so
a merge to `main` is picked up on the next run. No app rebuild is needed for
scraper-only changes.

## Seen-URL state

Production state is in R2 (`state/seen-urls.json`). There is no git state file.

```bash
# Inspect / back up
python -m cuza_scraper state export --file seen_urls.backup.txt

# Restore from a backup
python -m cuza_scraper state import --file seen_urls.backup.txt
```

Local runs use `web-scraper/.cache/seen_urls.txt` (gitignored). `--state
auto|file|worker` overrides the backend; `auto` uses R2 when uploading and a
file otherwise.

## Worker

Local development:

```bash
cd cuza-worker
pnpm install
pnpm dev
```

Deploy:

```bash
cd cuza-worker
pnpm deploy
```

**Workers Builds** deploys on pushes that touch `cuza-worker/**`. For a manual
fallback, run `pnpm deploy` from a machine with Wrangler auth.

After changing worker code, deploy it before changing consumers. CI and
Workers Builds both type-check the worker; the Coolify task fails with a clear
message if a route is missing.

## Secrets and configuration

| Name                | Where                                | How to rotate                                  |
| ------------------- | ------------------------------------ | ---------------------------------------------- |
| `UPLOAD_PASSWORD`   | GitHub secret + Coolify env + worker | Change all three, then run `doctor`            |
| `DEPLOY_HOOK_URL`   | worker secret                        | Recreate the Pages hook, `wrangler secret put` |
| `PUBLIC_WORKER_URL` | GitHub variable + Coolify env        | Update only if the worker domain changes       |

The worker secrets persist across `wrangler deploy`; they are not in
`wrangler.toml`.

## Open Graph images

The 1200×630 social cards are static files in `public/open-graph/`:
`index.png` for the home page and `<subject>/<page>.png` for every other page.
`src/config/seo.ts` builds the URLs. When a new subject/page appears, add a
matching PNG; there is no build-time image generator.

## Backups

R2 is the source of truth for PDFs and state. Keep the `old` branch until its
unique PDFs are verified in R2 or copied elsewhere; the
`archive/pre-r2-2026-02` tag preserves the old pre-R2 snapshot. For a second
copy, snapshot `cuza-bucket` periodically with rclone or restic.

## Rollback

- **Bad site build:** re-run the Coolify task (it calls `/trigger-deploy`), or
  use the Cloudflare dashboard to roll back a Pages deployment.
- **Bad worker deploy:** Cloudflare keeps previous versions. Use the dashboard
  or `wrangler rollback`.
- **Bad scraper state:** export the state first. Re-uploading is idempotent, so
  a missing/incorrect state only causes extra work, not data loss.
- **Bad index:** run `cleanup` (dry run first). It removes index leaves whose
  R2 objects no longer exist.

## Source site changed

Symptoms: the Coolify task log shows source failures, or a run reports that no
key could be built.

1. Capture one page and one ZIP filename in `web-scraper/tests/fixtures/` or
   directly in `tests/test_sources.py`.
2. Update `web-scraper/cuza_scraper/sources.py` if the URL/HTML shape changed.
3. Update the mapping table in `web-scraper/cuza_scraper/mapping.py` if the
   filename changed.
4. Run `python -m unittest discover -s tests -t . -v` and
   `python -m cuza_scraper scrape --dry-run`.
5. Open a PR. The Coolify task picks it up after merge.

## Troubleshooting

| Symptom                                                     | Check                                                             |
| ----------------------------------------------------------- | ----------------------------------------------------------------- |
| `Worker does not expose /upload-batch` / `/state/seen-urls` | Deploy the worker with Workers Builds or `pnpm deploy`            |
| `/trigger-deploy` returns 502                               | Worker `DEPLOY_HOOK_URL` is wrong or Cloudflare rejected the hook |
| Source pages 404 over HTTPS                                 | `doctor` falls back to HTTP; if both fail, the source moved       |
| Source times out from GitHub                                | Expected; the scrape runs on Coolify, not GitHub                  |
| `Missing upload password` in Coolify logs                   | Set `UPLOAD_PASSWORD` in the `cuza-scraper` app env and redeploy  |
| `No R2 key could be built`                                  | A new subject/filename; add a mapping + fixture                   |
| CI build has no dynamic pages                               | `GET /structure` is empty or the worker is down                   |

## Branch and schedule notes

- GitHub Actions `ci.yml` runs on every branch and PR; it is the only GitHub
  workflow.
- Workers Builds deploys the worker from `main`.
- The Coolify task pulls `main`; merges reach the scraper on the next schedule.
- `feat/*` branches run CI only; they never write production R2.
