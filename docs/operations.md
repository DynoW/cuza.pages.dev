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
seen-URL state. It is the first command to run when something looks wrong.

## Daily work

```bash
# What would the next run do?
python -m cuza_scraper scrape --dry-run

# Upload new archives and rebuild the site
python -m cuza_scraper scrape --upload --deploy

# Save a local snapshot instead
python -m cuza_scraper scrape --year 2026 2027

# Health check (add --via-worker when the source is blocked)
python -m cuza_scraper doctor
python -m cuza_scraper doctor --via-worker
```

The scheduled workflow does the upload variant automatically. The command is
useful after a failed run or when testing a mapping change.

## Seen-URL state

Production state is in R2 (`state/seen-urls.json`). `seen_urls.txt` is only a
migration seed.

```bash
# One-time migration (or restore from a backup)
python -m cuza_scraper state import --file seen_urls.txt

# Inspect / back up
python -m cuza_scraper state export --file seen_urls.backup.txt
```

After the first successful upload run with R2 state, delete
`web-scraper/seen_urls.txt` from the repository. Keep a local backup if you
want one.

`--state auto|file|worker` overrides the backend. `auto` uses R2 when
uploading and a file otherwise. The local file defaults to
`web-scraper/.cache/seen_urls.txt`, which is gitignored.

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

The `Deploy Worker` workflow does the same on `main` when
`CLOUDFLARE_API_TOKEN` is configured. If the token is absent, the workflow
skips with a warning and you must deploy manually.

After changing worker code, deploy it **before** merging a scraper change that
depends on a new route (`/upload-batch`, `/state/seen-urls`). The scrape
workflow's preflight check fails with a clear message otherwise.

## Secrets and configuration

| Name                   | Where                         | How to rotate                                     |
| ---------------------- | ----------------------------- | ------------------------------------------------- |
| `UPLOAD_PASSWORD`      | GitHub secret + worker secret | Change both, then run `doctor`                    |
| `CLOUDFLARE_API_TOKEN` | GitHub secret                 | Create a new token, update the secret, delete old |
| `DEPLOY_HOOK_URL`      | worker secret                 | Recreate the Pages hook, `wrangler secret put`    |
| `PUBLIC_WORKER_URL`    | GitHub variable               | Update only if the worker domain changes          |

The worker secrets persist across `wrangler deploy`; they are not in
`wrangler.toml`.

## Rollback

- **Bad site build:** re-run the deploy hook from Actions → Scrape PDFs, or
  `python -m cuza_scraper deploy`. Pages keeps previous deployments; use the
  Cloudflare dashboard to roll back a deployment.
- **Bad worker deploy:** Cloudflare keeps previous versions. Use the dashboard
  or `wrangler rollback`.
- **Bad scraper state:** export the state first. Re-uploading is idempotent, so
  a missing/incorrect state only causes extra work, not data loss.
- **Bad index:** run `cleanup` (dry run first). It removes index leaves whose
  R2 objects no longer exist.

## Source site changed

Symptoms: `doctor` shows source failures, or a run reports that no key could be
built.

1. Capture one page and one ZIP filename in `web-scraper/tests/fixtures/` or
   directly in `tests/test_sources.py`.
2. Update `web-scraper/cuza_scraper/sources.py` if the URL/HTML shape changed.
3. Update the mapping table in `web-scraper/cuza_scraper/mapping.py` if the
   filename changed.
4. Run `python -m unittest discover -s tests -t . -v` and
   `python -m cuza_scraper scrape --dry-run`.
5. Open a PR. The CI build and tests are the safety net.

## Troubleshooting

| Symptom                                   | Check                                                                 |
| ----------------------------------------- | --------------------------------------------------------------------- |
| `Worker does not expose /upload-batch`    | Deploy the worker from `main`; the live worker is older than the code |
| `Worker does not expose /state/seen-urls` | Same: deploy the worker                                               |
| `/trigger-deploy` returns 502             | Worker `DEPLOY_HOOK_URL` is wrong or Cloudflare rejected the hook     |
| Source pages 404 over HTTPS               | `doctor` falls back to HTTP; if both fail, the source moved           |
| `No R2 key could be built`                | A new subject/filename; add a mapping + fixture                       |
| CI build has no dynamic pages             | `GET /structure` is empty or the worker is down                       |
| Heartbeat push fails                      | `main` protection blocks Actions; allow the bot or drop the heartbeat |
| Scrape runs but no new PDFs               | Check `doctor`, then `seen_urls` state; a seen URL is skipped         |

## Branch and schedule notes

- Scheduled workflows run from the default branch (`main`). Manual dispatches
  are guarded to `main` for the scrape and worker deploy.
- The maintenance workflow runs weekly. Its heartbeat job commits only when the
  month changes (about 12 commits/year). That single commit is what keeps the
  schedules enabled.
- `dev` and `feat/*` branches run CI only; they never write production R2.
