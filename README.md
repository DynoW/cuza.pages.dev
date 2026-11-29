# CuzaPages

> The largest archive for the Romanian baccalaureate exam and UPB admission — by students, for students.

**Live site:** [cuza.pages.dev](https://cuza.pages.dev)

## Overview

CuzaPages is an open-source study platform that aggregates courses, past exam papers, and notes for Romanian high school students preparing for the baccalaureate (`bac`) and the Politehnica University of Bucharest admission exam (`admitere UPB`). The site covers multiple subjects including Physics, Mathematics, Computer Science, Romanian language, and more.

## Tech Stack

| Layer           | Technology                                     |
| --------------- | ---------------------------------------------- |
| Framework       | [Astro](https://astro.build) v7                |
| Styling         | [Tailwind CSS](https://tailwindcss.com) v4     |
| UI components   | [React](https://react.dev) v19                 |
| Diagrams        | [Excalidraw](https://excalidraw.com)           |
| Backend / API   | [Hono](https://hono.dev) on Cloudflare Workers |
| File storage    | Cloudflare R2                                  |
| Hosting         | Cloudflare Pages                               |
| Package manager | [pnpm](https://pnpm.io) 11                     |

## Project Structure

```
cuza.pages.dev/
├── src/
│   ├── components/     # Astro & React components
│   ├── content/info/   # Course markdown files
│   ├── layouts/        # Page layouts
│   └── pages/          # File-based routes
├── public/             # Static assets (fonts, images)
├── cuza-worker/        # Cloudflare Worker (file upload / R2 API)
├── web-scraper/        # Python CLI, mapping, tests
│   ├── cuza_scraper/
│   └── tests/
├── docs/               # architecture + operations runbook
└── .github/workflows/  # CI, scrape, maintenance
```

Start with [`docs/architecture.md`](docs/architecture.md) for the data flow and
[`docs/operations.md`](docs/operations.md) for the runbook.

## Getting Started

### Prerequisites

- [Node.js](https://nodejs.org) 22+
- [pnpm](https://pnpm.io) 11+

### Install & run locally

```bash
pnpm install
pnpm dev
```

The site will be available at `http://localhost:4321`.

### Build for production

```bash
pnpm build
pnpm preview   # serve the built output locally
```

### Local preview

`pnpm dev` uses the live worker API, which is the simplest way to preview the
real archive. To preview the worker itself, run `wrangler dev` in `cuza-worker/`
and point the site at it:

```bash
PUBLIC_WORKER_URL=http://127.0.0.1:8787 pnpm dev
```

### Cloudflare Worker (backend)

```bash
cd cuza-worker
pnpm install
pnpm dev       # local development
pnpm deploy    # deploy to Cloudflare Workers
```

## Automation (CI/CD)

New exam papers are picked up automatically by GitHub Actions; no manual
scraping is required once the one-time setup below is done.

| Workflow                                                   | Trigger                                           | What it does                                                                                                                               |
| ---------------------------------------------------------- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| [`ci.yml`](.github/workflows/ci.yml)                       | every push / PR                                   | lints the site, verifies the worker API, builds the site, and runs the scraper tests                                                       |
| [`watchtower.yml`](.github/workflows/watchtower.yml)       | schedule + manual                                 | scrapes `subiecte.edu.ro` for the current and next year, uploads new PDFs to R2, updates seen-URL state in R2, and triggers a Pages deploy |
| [`deploy-worker.yml`](.github/workflows/deploy-worker.yml) | push to `main` touching `cuza-worker/**` + manual | type-checks and deploys the worker (skipped when `CLOUDFLARE_API_TOKEN` is missing)                                                        |
| [`maintenance.yml`](.github/workflows/maintenance.yml)     | weekly + manual                                   | runs the doctor health check, reconciles the R2 index, and commits a monthly heartbeat                                                     |

### What happens when a new PDF appears

1. The scheduled `watchtower` run finds a new ZIP on `subiecte.edu.ro`.
   GitHub-hosted runners are blocked by the source, so it fetches through the
   worker's authenticated `/fetch` proxy.
2. The scraper CLI (`python -m cuza_scraper`) extracts the PDFs and uploads
   them in batches to the
   worker (`POST /upload-batch`), which stores them in R2 and updates
   `index.json` and `recent-changes.json`.
3. The successfully processed ZIP URLs are written to
   `state/seen-urls.json` in R2 through the worker, so the same archive is
   never uploaded twice. Re-runs are safe and idempotent.
4. The workflow calls the worker's `/trigger-deploy` endpoint, which fires the
   Cloudflare Pages deploy hook. Pages rebuilds the static site from `main`, and
   the new files appear under the matching subject/year. The deploy is requested
   on every run, so a transient deploy-hook failure is retried on the next
   schedule without re-uploading anything.

The scrape job runs from the default branch only (`main`). Scheduled GitHub
Actions workflows always execute the version of the workflow on the default
branch; manual dispatches are guarded to `main` as well because they write to
production R2.

### One-time setup

The repository already has the required settings, plus one optional (set them
in **Settings → Secrets and variables → Actions**):

| Name                   | Type                        | Value                                                   |
| ---------------------- | --------------------------- | ------------------------------------------------------- |
| `PUBLIC_WORKER_URL`    | repository variable         | `https://api.my-lab.ro`                                 |
| `UPLOAD_PASSWORD`      | repository secret           | worker upload password                                  |
| `CLOUDFLARE_API_TOKEN` | repository secret, optional | enables automatic worker deploys (Workers Scripts:Edit) |

Before the first scheduled run:

1. Merge the branch that contains the batch upload endpoint
   (`POST /upload-batch`, currently `upload-bulk`) into `main`. Older `main`
   revisions only expose `/upload`.
2. Deploy the worker once (`cd cuza-worker && pnpm deploy`) so
   `/upload-batch` is live, or add a `CLOUDFLARE_API_TOKEN` secret and let
   `Deploy Worker` do it.
3. Make sure the worker has the `DEPLOY_HOOK_URL` secret set to the Cloudflare
   Pages deploy hook URL. Without it, files upload but Pages is not rebuilt.
4. Run **Actions → Scrape PDFs → Run workflow** on `main` once and check the
   log.
5. The first upload run seeds R2 state from `web-scraper/seen_urls.txt` if
   R2 is empty. After that run succeeds you can delete the file; see
   `web-scraper/README.md`.

### Manual runs

- **Scrape PDFs** accepts an optional space-separated list of years
  (`2025 2026`), and flags for archive handling and deploy. Leave the
  years empty to scrape the current and next year (next year's model papers are
  published in the autumn).
- Local equivalent:
  ```bash
  cd web-scraper
  python -m cuza_scraper scrape --upload --deploy
  # or explicitly include next year's model papers:
  python -m cuza_scraper scrape --year 2026 2027 --upload --deploy
  ```
- **Deploy Worker** can be run manually from the Actions tab.

### Branch model

`main` is production: scheduled scraping, R2 state and worker deploys all
target it. `dev` and feature branches only run the CI workflow (and can get
Cloudflare Pages preview deployments if the Pages project is connected to the
repository); they never write to the production R2 bucket. Seen-URL state lives
in R2, so branches do not conflict over it.

The maintenance workflow includes a monthly heartbeat commit, which keeps
GitHub from disabling scheduled workflows after 60 days without repository
activity.

Dependabot opens grouped dependency updates; CI gates them. See
[PLAN.md](PLAN.md) for the remaining simplification roadmap (runner cleanup,
tests, and documentation consolidation).

## Contributing

See [CONTRIBUTE.md](CONTRIBUTE.md) for a full step-by-step guide on how to fork the repo, make changes, and open a pull request.

### Quick summary

1. Fork and clone the repository.
2. Create or edit course files in `src/content/info/`.
3. Add static assets (images, fonts) to `public/`. Exam PDFs are stored on Cloudflare R2 — use the `web-scraper` or the upload page to add files.
4. Open a pull request and wait for review.

For questions or feature requests, open a [GitHub Issue](https://github.com/DynoW/cuza.pages.dev/issues).

## License

The site and Cloudflare Worker are licensed under the [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0). Any fork deployed as a public web service must also publish its source code under AGPL-3.0.

The `web-scraper/` utility is independently licensed under the [MIT License](web-scraper/LICENSE).

Exam PDFs served on the site are produced by the Romanian Ministry of Education and are not covered by either license.
