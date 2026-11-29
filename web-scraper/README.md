# Web scraper

One CLI for discovering new baccalaureate PDFs on `subiecte.edu.ro` and storing
them through the CuzaPages worker.

```bash
cd web-scraper
python -m pip install -r requirements.txt
python -m cuza_scraper --help
```

## Commands

```bash
# Show what is new without downloading or uploading anything
python -m cuza_scraper scrape --dry-run

# Upload new archives to R2 and rebuild the site (direct network)
python -m cuza_scraper scrape --upload --deploy

# Same, but fetch the source through the worker /fetch proxy.
# GitHub Actions runners cannot reach subiecte.edu.ro directly, so the
# scheduled workflow uses this form.
python -m cuza_scraper scrape --upload --deploy --via-worker

# Local save mode (writes to web-scraper/files by default)
python -m cuza_scraper scrape --year 2026 2027

# Diagnose configuration, worker and source pages
python -m cuza_scraper doctor

# Manual operations
python -m cuza_scraper upload ./files --base-dir ./files --deploy
python -m cuza_scraper cleanup --dry-run
python -m cuza_scraper deploy

# Move the old file-based state into R2 (one time)
python -m cuza_scraper state import --file seen_urls.txt
python -m cuza_scraper state export --file seen_urls.backup.txt
```

`scrape` defaults to the current and next year. Support for the next year's
model papers matters: they are published in the autumn before the exam year.

`--via-worker` sends page and ZIP requests through the worker's authenticated,
allowlisted `/fetch` route. Use it whenever the machine running the scraper
cannot reach `subiecte.edu.ro` directly (notably GitHub-hosted runners).

## Configuration

| Variable            | Purpose                                   |
| ------------------- | ----------------------------------------- |
| `PUBLIC_WORKER_URL` | Worker base URL (default `api.my-lab.ro`) |
| `UPLOAD_PASSWORD`   | Password for protected worker routes      |

A local `.env` file is loaded automatically. Protected routes use
`Authorization: Bearer <base64(scraper:UPLOAD_PASSWORD)>`.

## State

Production runs store the seen URLs in R2 at `state/seen-urls.json`. The worker
is the only writer; the scrape workflow no longer commits state to git.

`seen_urls.txt` is a one-time seed for the migration. When R2 state is empty,
the first upload run imports the file automatically. After that run succeeds
you can delete the file (and keep a copy if you want a backup).

Use `--state auto|file|worker` to override the backend. `auto` uses R2 when
uploading and a local file otherwise; `--dry-run` without `--upload` never
touches R2. Failed archives stay out of the state so the next scheduled run
retries them.

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

The tests cover the filename → R2 key mapping, HTML/ZIP discovery, exam-type
detection, and seen-URL canonicalization. Add a fixture when the source names
change.
