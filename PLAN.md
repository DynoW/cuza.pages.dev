# PLAN.md — A smaller, self-running CuzaPages

> **Goal:** make the project simple to understand, have one obvious way to do
> each thing, and require no routine manual work for new PDFs.
>
> **Scope:** tooling, CI/CD, state, and documentation. The Astro site and the
> visual design are out of scope unless a change removes real complexity.

## TL;DR

1. Replace `run.sh` (760 lines) and six manual/helper scripts with **one Python
   CLI**.
2. Split `main.py` into `mapping` / `sources` / `worker` / `state` / `cli`;
   unit-test the mapping and HTML parsing.
3. Move `seen_urls.txt` from git to **R2**, so the scrape workflow is read-only.
4. Add **one weekly maintenance workflow** for heartbeat, cleanup, and health;
   add Dependabot, `pnpm check`, and `prettier --check`.
5. Collapse branches to **`main` + short-lived feature branches**, and docs to
   **README + architecture + operations**.

## Status

| Phase                      | State                                                           |
| -------------------------- | --------------------------------------------------------------- |
| 0 — safety net and cleanup | Done                                                            |
| 1 — one CLI                | Done (`web-scraper/cuza_scraper/` + tests; old scripts removed) |
| 2 — R2 seen state          | Code done; worker deploy and first state migration pending      |
| 3 — maintenance            | Done (`maintenance.yml`, Dependabot)                            |
| 4 — branches and docs      | Docs done; branch cleanup pending                               |
| 5 — optional polish        | CORS wildcard done; worker split/tests optional                 |

`web-scraper/seen_urls.txt` is intentionally still present as the one-time
migration seed. Delete it after the first successful R2-state run.

## 1. Definition of done

- A new PDF on `subiecte.edu.ro` appears on the site with **zero human action**.
- A failed run is visible and retried automatically; there is no manual state
  cleanup.
- One command runs the scraper locally; one command deploys the worker.
- Supporting a new subject or filename format means editing **one mapping
  table** and adding **one test fixture**.
- No per-run state is committed to branches; only the monthly heartbeat, so
  `main` stays clean.
- `pnpm lint`, `pnpm check`, `pnpm build`, and the Python tests gate every
  change.
- The repo has **one CLI**, **three workflows** (four only if the worker cannot
  use Cloudflare's Git integration), and **two substantive docs**.
- A new contributor can explain the data flow after reading one page.

## 2. Principles

1. **One source of truth.** One scraper entry point, one state store, one deploy
   path, one mapping table, one doc per audience.
2. **Delete before adding.** A commented-out workflow or unused script is a
   maintenance cost, not a backup. Git history is the backup.
3. **Automate the routine, not the exceptional.** Scraping, cleanup, health
   checks, and dependency updates should be automatic. Manual overrides stay as
   small CLI flags.
4. **Keep the moving parts boring.** GitHub Actions + Cloudflare R2 + one Python
   CLI. No database, queue, or extra service unless it removes more code than it
   adds.
5. **Test the fragile part.** HTML parsing and filename → R2 key mapping are
   what break when the Ministry changes something. Give those table-driven
   tests; let type-check and the site build cover the rest.
6. **No branch-local state.** State that must survive a run belongs in R2, not
   in a committed file.

## 3. Where the project is today

### Automation baseline (already implemented, uncommitted on `upload-bulk`)

- `watchtower.yml`: scheduled scrape, batch upload, Pages deploy.
- `ci.yml`: lint + build + Python checks on every push/PR.
- `deploy-worker.yml`: optional worker CD.
- Worker `/trigger-deploy` returns `502` when the Pages hook fails.
- Scraper handles current + next year, HTTP/HTTPS changes, and retries failed
  archives.

**Before starting this plan:** commit/merge that baseline into `main`, deploy
the worker, and run the workflow once. The live worker still returns `404` for
`/upload-batch`, so the first run fails its preflight check until the worker is
deployed.

### Audit

| Area          | Today                                                                                           | Problem                                                                                                    | Decision                                                                               |
| ------------- | ----------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| Scraper entry | `run.sh` (760 lines) + 7 Python scripts                                                         | Interactive wrapper duplicates argparse; most scripts are thin worker calls; hard to test                  | Replace with one `python -m cuza_scraper` CLI; delete the wrapper                      |
| Scraper code  | `main.py` (633 lines)                                                                           | I/O, parsing, mapping, and upload in one class                                                             | Split into `sources`, `mapping`, `worker`, `state`, `cli`                              |
| Seen state    | `web-scraper/seen_urls.txt` committed by CI                                                     | Branch conflicts, bot push permissions, union merge, heartbeat commits, state commits whenever a PDF lands | Move to R2 (`state/seen-urls.json`); keep a local file fallback                        |
| Unused files  | `web-scraper/filenames/`, `filestructure.md`, `local_preview_api.py`, `download_from_worker.py` | No callers; docs drift                                                                                     | Delete; fold useful rules into `docs/architecture.md`                                  |
| Workflows     | 3 automation workflows + manual scripts                                                         | State commits and the heartbeat live inside the scrape workflow                                            | Scrape becomes read-only; a weekly maintenance workflow owns the rest                  |
| Type-check    | `pnpm check` is broken (missing `@astrojs/check` and `typescript`)                              | CI never type-checks the site                                                                              | Add the two dev deps and run `pnpm check` in CI                                        |
| Ignores       | `.gitignore` has `*ignore*`                                                                     | Blocks adding `.prettierignore` / `.eslintignore`; surprising side effects                                 | Remove it; add explicit ignores and a `.prettierignore`                                |
| Docs          | 4 READMEs + `CONTRIBUTE.md` + `filestructure.md`                                                | Overlapping setup/automation details; constant drift                                                       | README = overview; `docs/architecture.md`; `docs/operations.md`; short package READMEs |
| Branches      | `main`, `dev`, `upload-bulk`, `git-version`, `old`                                              | Long-lived branches drift; production target is unclear                                                    | `main` + short-lived `feat/*`; archive/delete the rest                                 |
| Tests         | none for the scraper                                                                            | Mapping and HTML changes are unverified                                                                    | Add stdlib `unittest` fixtures; run in CI                                              |
| Maintenance   | manual index cleanup, manual dependency updates, no health check                                | Routine work falls on the maintainer                                                                       | Monthly cleanup + health check + Dependabot                                            |

### Key decisions

- **State in R2, not git.** It removes branch conflicts, bot commits, and
  branch-protection exceptions. Losing the state only causes re-uploads, never
  data loss.
- **One CLI, no interactive wrapper.** Flags are testable and work in CI; the
  menu is not used by automation.
- **Split by responsibility, not by layer.** A handful of small modules in one package;
  no framework, no plugin system.
- **Keep the `index.json` cache.** Deriving the structure from R2 on every
  request is slower and costs more list operations; a monthly reconciliation
  keeps the cache honest.
- **Keep GitHub Actions as the scheduler.** No new service. A monthly heartbeat
  commit is the price for GitHub's 60-day inactivity rule.

## 4. Target shape

```text
cuza.pages.dev/
├── src/ public/ ...              # Astro site (unchanged)
├── cuza-worker/                  # Hono worker + R2
├── web-scraper/
│   ├── cuza_scraper/
│   │   ├── __main__.py
│   │   ├── cli.py                # scrape | upload | cleanup | deploy | state
│   │   ├── config.py             # env + path defaults
│   │   ├── mapping.py            # filename -> subject / subcategory / R2 key
│   │   ├── scraper.py            # one year of archives -> stored PDFs
│   │   ├── sources.py            # fetch + parse subiecte.edu.ro
│   │   ├── state.py              # seen URLs (R2, local fallback)
│   │   └── worker.py             # worker HTTP client
│   ├── tests/
│   └── requirements.txt
├── docs/
│   ├── architecture.md           # data flow, R2 layout, index/state, workflows
│   └── operations.md             # runbook, rotation, rollback, troubleshooting
├── .github/workflows/
│   ├── ci.yml
│   ├── watchtower.yml
│   └── maintenance.yml
├── README.md
├── CONTRIBUTE.md
└── PLAN.md
```

Deleted: `run.sh`, `main.py`, `utils.py`, `upload_local_files.py`,
`cleanup_index.py`, `download_from_worker.py`, `trigger_deploy.py`,
`local_preview_api.py`, `web-scraper/filenames/`, `web-scraper/seen_urls.txt`,
`filestructure.md`.

## 5. Roadmap

Each phase is one small PR. Do not mix a refactor with a behavior change.

### Phase 0 — Safety net and cleanup

No behavior change. This makes the next phases safe.

- [ ] Remove `*ignore*` from `.gitignore`; add explicit ignores for `.pnpm-store`,
      `.npm-cache`, and editor temp files. Track `.python-version` and
      `.node-version` (they are configuration, not build output).
- [ ] Add `.prettierignore` (`dist/`, `.astro/`, `node_modules/`,
      `pnpm-lock.yaml`, `web-scraper/venv/`, `web-scraper/files*`, `.wrangler/`).
- [ ] Add `.node-version` (Node 22 LTS) and `.python-version` (3.12); point CI
      at those files instead of duplicating versions in YAML.
- [ ] Add `@astrojs/check` and `typescript` (v6, matching the worker) to
      `devDependencies`; run `pnpm check` in CI.
- [ ] Add `format:check` (`prettier --check .`) and run it in CI.
- [ ] Delete tracked dead files: `web-scraper/filenames/`, `filestructure.md`.
      Fold the useful path rules into `docs/architecture.md`.
- [ ] Delete local-only clutter: `web-scraper/venv/`, `web-scraper/files-*`,
      `web-scraper/temp/`, and `.kilo/` (all ignored; not a code change).
- [ ] Add the `docs/` skeleton with a short architecture outline.
- [ ] **Done when:** CI is green, `pnpm check` and `pnpm format:check` work,
      `git ls-files` has no dead scripts, and ignores behave as documented.

### Phase 1 — One CLI, no shell wrapper

This is the biggest readability win. The behavior stays the same.

- [ ] Create `web-scraper/cuza_scraper/` with a `mapping.py` for the pure
      subject/subcategory tables, filename cleanup, `build_r2_key`, and
      `build_upload_keys`.
- [ ] Add `sources.py` for `fetch_page`, `extract_links`, and
      `determine_exam_type`, with network code isolated from parsing.
- [ ] Add `worker.py` for `upload_batch`, `trigger_deploy`, `cleanup_index`, and
      the state calls; it replaces `utils.py`.
- [ ] Add `state.py` for loading/saving seen URLs with a worker backend and a
      local file fallback.
- [ ] Add `cli.py` / `__main__.py` with `scrape`, `upload`, `cleanup`, `deploy`,
      `state import|export`, and `doctor`.
- [ ] Add `scrape --dry-run`: fetch pages, print what would be uploaded, make
      no downloads or state changes.
- [ ] Add `doctor`: check `PUBLIC_WORKER_URL`, `/ping`, `/upload-batch`, source
      pages, and the state backend. One command to diagnose a broken run.
- [ ] Delete `run.sh`, `upload_local_files.py`, `cleanup_index.py`,
      `trigger_deploy.py`, `download_from_worker.py`, `local_preview_api.py`,
      and `utils.py`.
- [ ] Remove the local preview shim. Preview with `pnpm dev` against the live
      API, or run `wrangler dev` and point `PUBLIC_WORKER_URL` at it.
- [ ] Update the workflows to `python -m cuza_scraper scrape --upload --deploy`.
- [ ] Update docs to one command per task; remove the interactive menu docs.
- [ ] **Done when:** the dry run prints the same archives as the old script,
      a full scrape has parity, `run.sh` and the thin scripts are gone, and CI
      is green.

### Phase 2 — Move seen-URL state to R2

This removes the per-run bot commit, the merge logic, the union attribute, and
the branch-protection exception for the state commit. The scrape workflow
becomes read-only.

- [ ] Add `GET /state/seen-urls` (auth) returning
      `{ urls: string[], updatedAt: string }`.
- [ ] Add `PUT /state/seen-urls` (auth) that validates the list and stores
      `state/seen-urls.json` in R2. Deploy the worker before switching the
      scraper over.
- [ ] Scraper uses the worker state when `--upload` is set; local runs fall back
      to a gitignored `web-scraper/.cache/seen_urls.txt`.
- [ ] Add `state import web-scraper/seen_urls.txt` for the one-time migration;
      verify the count before deleting the file.
- [ ] Delete `web-scraper/seen_urls.txt` and the `merge=union` line in
      `.gitattributes`.
- [ ] Simplify `watchtower.yml`: read-only checkout, no git config, no commit,
      no merge, no `contents: write`.
- [ ] Move the heartbeat to `maintenance.yml` (Phase 3), keeping the current
      heartbeat in place until then. A monthly commit is still needed to stop
      GitHub from disabling scheduled workflows after 60 days of repository
      inactivity.
- [ ] **Done when:** a run with no new PDFs makes no commits; a run with new
      PDFs updates R2 state and deploys; the scrape workflow has no write
      permission; the schedule stays enabled.

### Phase 3 — Automate maintenance

One new workflow, one new config file. This is what makes the project
"0 maintenance" in practice.

- [ ] Add `maintenance.yml` with a weekly schedule (Mondays).
- [ ] Add a health job: site `https://cuza.pages.dev` returns 200, worker
      `/ping` returns `Pong`, `/structure` is non-empty, and the source pages
      return 200.
- [ ] Add a cleanup job: `POST /cleanup-index?dryRun=true`, log the stats, then
      apply the cleanup.
- [ ] Add a heartbeat job: commit `.github/scraper-heartbeat` only when the
      month changes (≈12 commits/year) so GitHub keeps the schedules enabled.
- [ ] Add `.github/dependabot.yml` for pnpm (weekly, grouped minor/patch),
      GitHub Actions (weekly), and pip (monthly).
- [ ] Enable required status checks on `main` (CI). If the heartbeat commits to
      `main`, allow the Actions bot to bypass protection for that one workflow.
- [ ] Optional: use **Cloudflare Workers Builds** (Git integration) for
      `cuza-worker/` and delete `deploy-worker.yml` + `CLOUDFLARE_API_TOKEN`.
      This removes one workflow and one secret. If that is not set up, keep the
      workflow.
- [ ] Optional: a single failure notification secret (ntfy/Discord webhook) for
      the scrape and maintenance jobs. Default to GitHub's built-in failure
      notifications if no webhook is configured.
- [ ] **Done when:** a broken deploy or dead source page creates a visible
      failure; index cleanup is automatic; dependency PRs arrive on a schedule
      and are gated by CI; no routine manual command is required.

### Phase 4 — Branches and docs

- [ ] Merge `upload-bulk` into `main`; delete the branch.
- [ ] Archive and delete `git-version` and `old` (tags first).
- [ ] Decide `dev`: keep it only if Cloudflare Pages needs a long-lived preview
      branch; otherwise delete it and rely on PR preview deployments. Document
      the choice.
- [ ] Protect `main`: require CI, squash merges, no direct pushes except the
      heartbeat workflow.
- [ ] Rewrite `README.md` as the overview: live link, 3-command quick start,
      automation summary, and links.
- [ ] Write `docs/architecture.md`: data flow, R2 layout, `index.json`,
      `recent-changes.json`, seen state, workflows, branch model, secrets.
- [ ] Write `docs/operations.md`: runbook for a manual scrape, dry run, state
      import/export, worker deploy, secret rotation, rollback, troubleshooting,
      and "what to do when the source site changes."
- [ ] Trim `CONTRIBUTE.md` to fork → branch → PR and content conventions.
- [ ] Shorten `web-scraper/README.md` and `cuza-worker/README.md` to pointers to
      the docs and the one local command each.
- [ ] **Done when:** one architecture doc and one runbook are authoritative;
      READMEs do not duplicate command lists; the branch list is `main` plus
      short-lived feature branches.

### Phase 5 — Optional polish (only if it removes complexity)

- [ ] Allow `https://*.cuza.pages.dev` and `http://localhost:4321` in the worker
      CORS policy so preview URLs do not need editing.
- [ ] Split `cuza-worker/src/app.ts` (≈716 lines) only if it improves
      comprehension: `index.ts` (middleware), `routes/` (files, upload, state,
      deploy), `lib/` (index store, auth). Keep files under ~150 lines; do not
      add layers for their own sake.
- [ ] Add `node:test` tests for the pure index helpers if the split makes them
      exportable. Otherwise rely on `tsc` + the site build.
- [ ] Enable R2 object versioning or a monthly `rclone` backup if the source
      archive is at risk of disappearing. Do not build a custom backup service.
- [ ] Remove any dependency that is no longer used; keep the Excalidraw/OG
      features if they are still part of the site.

## 6. Zero-maintenance checklist

- [ ] New PDF: no human action.
- [ ] New subject/filename variant: one mapping table entry + one test fixture.
- [ ] Failed run: visible in Actions, retried next run, no manual state cleanup.
- [ ] No bot commits on every run and no branch conflicts.
- [ ] No dead scripts; one CLI and one `--dry-run`.
- [ ] One-command local run; one-command `doctor`.
- [ ] Worker and site deploys automated (or one click).
- [ ] Dependencies updated by a bot; CI gates them.
- [ ] Health check catches site, worker, and source-page failures.
- [ ] Secrets and rotation steps documented.
- [ ] Branch list: `main` + short-lived features.
- [ ] Docs: architecture + operations, no duplicated setup guides.

## 7. What "0 maintenance" actually means

These are the irreducible external tasks; everything else should be automated:

- Cloudflare account, billing, DNS, and the Pages project.
- Rotating `UPLOAD_PASSWORD` / `CLOUDFLARE_API_TOKEN` if compromised.
- Adjusting the mapping when `subiecte.edu.ro` changes its filenames or HTML.
- Major dependency upgrades that need a code change.
- Course/notes content.

## 8. Success metrics

- Scraper: ~2,000 lines across 8 scripts → **~1,500 lines across one package
  and one CLI, plus ~590 lines of tests**. The win is the single entry point,
  the focused modules, and the safety net, not raw line count.
- Manual steps per new PDF: **0**.
- Automation commits: **≈12/year** (heartbeat) instead of a state commit
  whenever a PDF lands.
- Time to add a subject: **under 10 minutes**.
- Time to recover from a failed run: **re-run the workflow**; no state surgery.
- Workflows: **3** (CI, scrape, maintenance), or 4 if the worker keeps its
  GitHub deploy workflow.
- Docs: **2 substantive docs** + short READMEs.

## 9. Non-goals

- Rewriting the site or worker in another framework.
- Adding a database, queue, or separate service.
- Multi-tenant or multi-site support.
- Changing the visual design or the content format.
- Removing R2, the upload page, or Cloudflare Pages.
- Over-splitting the code into many packages for its own sake.

## 10. Risks and sequencing

- **State migration:** back up the old `seen_urls.txt`, import it, verify the
  count, and keep a local fallback. Losing the state only causes re-uploads,
  not data loss.
- **Script removal:** update the workflow and docs in the same PR; git history
  keeps the old versions. The maintainer is the only user of the manual tools.
- **Worker endpoints:** deploy the worker before switching the scraper. Test
  with `wrangler dev` or the staging worker first.
- **Branch cleanup:** ensure no open PRs; tag archived branches before deleting.
- **Schedule disable:** keep the monthly heartbeat; do not remove it just
  because the scrape workflow no longer commits.
- **CI and the live API:** the site build needs `/structure`. This is
  intentional; the health check makes an outage visible. Do not replace it with
  a stale fixture.
- **Source blocks GitHub runners:** the first GitHub Actions scrape timed out
  connecting to `subiecte.edu.ro`. The worker `/fetch` proxy solves it without a
  new service; the workflow uses `--via-worker`. Keep `/fetch` authenticated and
  host-allowlisted.

## 11. First three actions

1. Commit/merge the baseline from `upload-bulk`; deploy the worker; run the
   scrape workflow once.
2. Do Phase 0 (tests, ignores, `pnpm check`, delete dead files). This is a small,
   low-risk PR.
3. Do Phase 1 (one CLI) and then Phase 2 (state in R2). Those two changes remove
   most of the code and all of the routine manual work.
