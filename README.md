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

New exam papers are picked up automatically by a **Coolify scheduled task**;
GitHub Actions handles CI, worker deploys, and worker/R2 maintenance.

| Job                                                        | Where                                  | What it does                                                                               |
| ---------------------------------------------------------- | -------------------------------------- | ------------------------------------------------------------------------------------------ |
| [`ci.yml`](.github/workflows/ci.yml)                       | GitHub, every push / PR                | format, lint, type-check, build, scraper tests                                             |
| [`deploy-worker.yml`](.github/workflows/deploy-worker.yml) | GitHub, `main` + worker changes        | type-check and deploy the worker (skipped without `CLOUDFLARE_API_TOKEN`)                  |
| [`maintenance.yml`](.github/workflows/maintenance.yml)     | GitHub, weekly                         | worker-only health check, R2 index cleanup, monthly heartbeat                              |
| **Scrape PDFs**                                            | Coolify, `home2`, weekdays 15:05 local | `git pull`, install deps, scrape current + next year, upload to R2, trigger a Pages deploy |

### Why the scrape is on Coolify

`subiecte.edu.ro` refuses connections from GitHub-hosted runners and Cloudflare
Workers (connection timeouts / HTTP 522). The `home2` Coolify server can reach
it directly, so the scrape runs there as a scheduled task inside the
`cuza-scraper` container. GitHub Actions stays for everything that does not need
the source site.

### What happens when a new PDF appears

1. The Coolify task runs `git -C /app pull --ff-only`, then
   `python -m cuza_scraper scrape --upload --deploy` inside the `cuza-scraper`
   container.
2. The scraper fetches the source pages directly, extracts the PDFs, and uploads
   them in batches to the worker (`POST /upload-batch`). The worker stores them
   in R2 and updates `index.json` and `recent-changes.json`.
3. Successfully processed ZIP URLs are written to `state/seen-urls.json` in R2,
   so the same archive is never uploaded twice. Re-runs are safe and idempotent.
4. The scraper calls `/trigger-deploy`, which fires the Pages deploy hook.
   Pages rebuilds from `main`, and the new files appear under the matching
   subject/year.

### Coolify app

| Setting               | Value                                                                                                                                                  |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Project               | Sandbox                                                                                                                                                |
| App                   | `cuza-scraper`                                                                                                                                         |
| Environment           | `production`                                                                                                                                           |
| Server                | `home2`                                                                                                                                                |
| Scheduled task        | `Scrape PDFs`                                                                                                                                          |
| Schedule              | `5 15 * 3,5,6,7,8,9,10,11,12 1-5` (weekdays, 15:05 Europe/Bucharest)                                                                                   |
| Command               | `git -C /app pull --ff-only && cd /app/web-scraper && python -m pip install -q -r requirements.txt && python -m cuza_scraper scrape --upload --deploy` |
| Environment variables | `PUBLIC_WORKER_URL`, `UPLOAD_PASSWORD`                                                                                                                 |

The container stays alive with `sleep infinity`; the scheduled task runs inside
it. Logs are in **Coolify → Sandbox → cuza-scraper → Scheduled Tasks**.

### Manual runs

- **Coolify:** open the app's Scheduled Tasks and run `Scrape PDFs`, or use the
  Coolify API.
- **Local (from a network that can reach the source):**
  ```bash
  cd web-scraper
  python -m cuza_scraper doctor
  python -m cuza_scraper scrape --upload --deploy
  ```
- **Deploy Worker** can be run from the Actions tab.

### One-time setup

The repository already has the required settings, plus one optional:

| Name                   | Where                                | Purpose                   |
| ---------------------- | ------------------------------------ | ------------------------- |
| `PUBLIC_WORKER_URL`    | GitHub variable + Coolify env        | worker base URL           |
| `UPLOAD_PASSWORD`      | GitHub secret + Coolify env + worker | auth for protected routes |
| `CLOUDFLARE_API_TOKEN` | GitHub secret (optional)             | automatic worker deploys  |

The worker must expose `/upload-batch` and `/state/seen-urls` (deploy it once
with `cd cuza-worker && pnpm deploy` or **Deploy Worker**) and have
`DEPLOY_HOOK_URL` set. The Coolify app needs the same `UPLOAD_PASSWORD` as the
worker. Seen-URL state lives in R2; there is no git state file.

### Branch model

`main` is production. The Coolify task checks out `main` and `git pull`s before
each run, so a merge to `main` reaches the scraper on the next schedule. GitHub
Actions CI runs on all branches/PRs; worker deploys and maintenance are guarded
to `main`. Seen-URL state lives in R2, so branches do not conflict over it.

The maintenance workflow includes a monthly heartbeat commit, which keeps GitHub
from disabling scheduled workflows after 60 days without repository activity.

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
