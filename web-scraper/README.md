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

# Upload new archives to R2 and rebuild the site
python -m cuza_scraper scrape --upload --deploy

# Local save mode (writes to web-scraper/files by default)
python -m cuza_scraper scrape --year 2026 2027

# Health check
python -m cuza_scraper doctor
python -m cuza_scraper doctor --worker-only   # skip source pages (GitHub runners)

# Manual operations
python -m cuza_scraper upload ./files --base-dir ./files --deploy
python -m cuza_scraper cleanup --dry-run
python -m cuza_scraper deploy

# Backup/restore the R2 seen-URL state
python -m cuza_scraper state export --file seen_urls.backup.txt
python -m cuza_scraper state import --file seen_urls.backup.txt
```

`scrape` defaults to the current and next year. Support for the next year's
model papers matters: they are published in the autumn before the exam year.

## Scheduling

The production scrape runs as a **Coolify scheduled task** on the `home2`
server, because `subiecte.edu.ro` blocks GitHub-hosted runners. The task runs
`scrape --upload --deploy` inside the `cuza-scraper` container on weekdays at
15:05 Europe/Bucharest during exam months.

GitHub Actions handles CI, worker deploys, and worker/R2 maintenance. It does
not run the scrape.

## Configuration

| Variable            | Purpose                                   |
| ------------------- | ----------------------------------------- |
| `PUBLIC_WORKER_URL` | Worker base URL (default `api.my-lab.ro`) |
| `UPLOAD_PASSWORD`   | Password for protected worker routes      |

A local `.env` file is loaded automatically. Protected routes use
`Authorization: Bearer <base64(scraper:UPLOAD_PASSWORD)>`.

## State

Production state is in R2 at `state/seen-urls.json`; it is no longer committed
to git. Local runs use `web-scraper/.cache/seen_urls.txt` (gitignored). Failed
archives stay out of the state so the next run retries them.

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

The tests cover the filename → R2 key mapping, HTML/ZIP discovery, exam-type
detection, and seen-URL state. Add a fixture when the source names change.
