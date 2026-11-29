"""Single command-line entry point for the scraper."""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path

from .config import (
    DEFAULT_CACHE_STATE_PATH,
    DEFAULT_FILES_DIR,
    DEFAULT_STATE_PATH,
    WEB_SCRAPER_DIR,
    get_upload_password,
    get_worker_url,
    load_local_env,
)
from .scraper import Scraper
from .sources import fetch_page, source_urls
from .state import (
    FileSeenState,
    SeenState,
    WorkerSeenState,
    canonicalize_urls,
)
from .worker import WorkerClient, WorkerError

logger = logging.getLogger(__name__)


def _worker_client(args: argparse.Namespace) -> WorkerClient:
    return WorkerClient(
        args.worker_url or get_worker_url(),
        args.password or get_upload_password(),
    )


def _add_worker_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--worker-url",
        "-w",
        default=None,
        help="Worker base URL (default: PUBLIC_WORKER_URL or api.my-lab.ro)",
    )
    parser.add_argument(
        "--password",
        "-p",
        default=None,
        help="Worker upload password (default: UPLOAD_PASSWORD)",
    )


def _require_password(client: WorkerClient) -> bool:
    if client.password:
        return True
    logger.error(
        "Missing upload password. Set UPLOAD_PASSWORD or pass --password."
    )
    return False


def cmd_scrape(args: argparse.Namespace) -> int:
    if args.deploy and not args.upload:
        logger.error("--deploy requires --upload.")
        return 1
    if args.deploy and args.dry_run:
        logger.error("--deploy cannot be combined with --dry-run.")
        return 1

    client = _worker_client(args)
    use_worker_state = args.state == "worker" or (
        args.state == "auto" and args.upload and not args.dry_run
    )
    if use_worker_state and not _require_password(client):
        return 1
    if (
        args.upload
        and not args.dry_run
        and not use_worker_state
        and not _require_password(client)
    ):
        return 1

    current_year = datetime.now().year
    years = args.year or [current_year, current_year + 1]
    years = list(dict.fromkeys(years))
    force_archive = {"auto": None, "force": True, "no": False}[args.archive]

    state: SeenState
    if use_worker_state:
        state = WorkerSeenState(client, seed_file=DEFAULT_STATE_PATH)
    else:
        state = FileSeenState(args.state_file)
    state.load()

    total_found = total_skipped = total_processed = total_files = 0
    total_failures = 0

    for year in years:
        logger.info("Scraping year %s", year)
        stats = Scraper(
            client,
            state,
            year,
            upload=args.upload,
            dry_run=args.dry_run,
            force_archive=force_archive,
            via_worker=args.via_worker,
            files_dir=args.files_dir,
        ).run()

        total_found += stats.archives_found
        total_skipped += stats.archives_skipped
        total_processed += stats.archives_processed
        total_files += stats.files_stored
        total_failures += stats.failures

        logger.info(
            "Year %s: %s found, %s new, %s processed, %s file(s), %s failure(s)",
            year,
            stats.archives_found,
            stats.archives_new,
            stats.archives_processed,
            stats.files_stored,
            stats.failures,
        )

    if args.dry_run:
        logger.info(
            "Dry run: %s archive(s) would be processed (%s already seen).",
            total_found - total_skipped,
            total_skipped,
        )
    else:
        logger.info(
            "Done: %s archive(s) processed, %s file(s) stored, %s failure(s).",
            total_processed,
            total_files,
            total_failures,
        )

    if args.deploy and not client.trigger_deploy():
        total_failures += 1

    return 1 if total_failures else 0


def _collect_pdfs(inputs: list[str]) -> list[Path]:
    paths: list[Path] = []
    for item in inputs:
        path = Path(item).expanduser().resolve()
        if path.is_file():
            if path.suffix.lower() != ".pdf":
                logger.warning("Skipping non-PDF file: %s", path)
                continue
            paths.append(path)
        elif path.is_dir():
            paths.extend(
                sorted(
                    candidate
                    for candidate in path.rglob("*")
                    if candidate.is_file()
                    and candidate.suffix.lower() == ".pdf"
                )
            )
        else:
            raise ValueError(f"Path not found: {path}")
    return sorted(set(paths))


def cmd_upload(args: argparse.Namespace) -> int:
    client = _worker_client(args)
    if not args.dry_run and not _require_password(client):
        return 1

    try:
        paths = _collect_pdfs(args.paths)
    except ValueError as error:
        logger.error("%s", error)
        return 1

    if not paths:
        logger.error("No PDF files found.")
        return 1
    if args.key and len(paths) != 1:
        logger.error("--key can only be used with exactly one file.")
        return 1

    base_dir = args.base_dir.expanduser().resolve()
    batch: list[tuple[Path, str]] = []
    for path in paths:
        if args.key:
            key = args.key
        else:
            try:
                key = path.relative_to(base_dir).as_posix()
            except ValueError:
                logger.error(
                    "%s is outside --base-dir %s; use --key.", path, base_dir
                )
                return 1
        batch.append((path, key))

    if args.dry_run:
        for path, key in batch:
            print(f"{path} -> {key}")
        return 0

    results = client.upload_batch(batch)
    success = sum(results)
    logger.info("Completed uploads: %s/%s", success, len(paths))

    if success > 0 and args.deploy and not client.trigger_deploy():
        return 1

    return 0 if success == len(paths) else 1


def cmd_cleanup(args: argparse.Namespace) -> int:
    client = _worker_client(args)
    if not _require_password(client):
        return 1

    try:
        payload = client.cleanup_index(dry_run=args.dry_run)
    except WorkerError as error:
        logger.error("%s", error)
        return 1
    except Exception:
        logger.exception("Unexpected error")
        return 1

    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_deploy(args: argparse.Namespace) -> int:
    client = _worker_client(args)
    if not _require_password(client):
        return 1
    return 0 if client.trigger_deploy() else 1


def cmd_doctor(args: argparse.Namespace) -> int:
    client = _worker_client(args)
    failures = 0

    print(f"Worker URL: {client.base_url}")
    if not client.password:
        print("Password:  missing (only needed for upload/cleanup/deploy)")

    try:
        print(f"Ping:      {client.ping()}")
    except Exception as error:
        failures += 1
        print(f"Ping:      FAILED ({error})")

    try:
        structure = client.structure()
        print(f"Structure: {len(structure)} subject(s)")
    except Exception as error:
        failures += 1
        print(f"Structure: FAILED ({error})")

    batch_ok, batch_detail = client.probe_batch()
    print(f"Batch:     {'OK' if batch_ok else 'FAILED'} ({batch_detail})")
    if not batch_ok:
        failures += 1

    if client.password:
        try:
            urls = client.get_seen_urls()
            print(f"State:     {len(urls)} URL(s)")
        except Exception as error:
            failures += 1
            print(f"State:     FAILED ({error})")
    else:
        print("State:     skipped (no password)")

    if args.via_worker and not client.password:
        failures += 1
        print("Proxy:     FAILED (--via-worker requires a password)")

    worker = client if args.via_worker else None
    current_year = datetime.now().year
    for year in (current_year, current_year + 1):
        for page in source_urls(year):
            html, _ = fetch_page(client.session, page, worker=worker)
            if html:
                print(f"Source:    OK   {page}")
            else:
                failures += 1
                print(f"Source:    FAIL {page}")

    return 1 if failures else 0


def cmd_state_import(args: argparse.Namespace) -> int:
    client = _worker_client(args)
    if not _require_password(client):
        return 1

    file_state = FileSeenState(args.file)
    file_state.load()
    if not file_state.urls:
        logger.error("No URLs found in %s", args.file)
        return 1

    client.put_seen_urls(canonicalize_urls(file_state.urls))
    logger.info("Imported %s URL(s) into R2 state.", file_state.count)
    return 0


def cmd_state_export(args: argparse.Namespace) -> int:
    client = _worker_client(args)
    if not _require_password(client):
        return 1

    urls = client.get_seen_urls()
    file_state = FileSeenState(args.file)
    file_state.urls = set(urls)
    file_state.save()
    logger.info("Exported %s URL(s) to %s.", len(urls), args.file)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cuza_scraper",
        description="Scrape subiecte.edu.ro and manage the CuzaPages R2 archive.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    scrape = subparsers.add_parser(
        "scrape", help="Discover new archives and upload them."
    )
    scrape.add_argument(
        "--year",
        "-y",
        type=int,
        nargs="+",
        default=None,
        help="Year(s) to scrape (default: current and next year).",
    )
    scrape.add_argument(
        "--upload",
        "-u",
        action="store_true",
        help="Upload to R2 (default: save locally in web-scraper/files).",
    )
    scrape.add_argument(
        "--deploy",
        action="store_true",
        help="Trigger a Pages deploy after a successful upload.",
    )
    scrape.add_argument(
        "--dry-run",
        action="store_true",
        help="Only print what would be processed.",
    )
    scrape.add_argument(
        "--archive",
        choices=("auto", "force", "no"),
        default="auto",
        help="Archive subdomain: auto (past years only), force, or no.",
    )
    scrape.add_argument(
        "--via-worker",
        action="store_true",
        help=(
            "Fetch source pages and ZIPs through the worker /fetch proxy "
            "(use this on GitHub Actions)."
        ),
    )
    scrape.add_argument(
        "--state",
        choices=("auto", "file", "worker"),
        default="auto",
        help=(
            "Seen-URL backend: worker when uploading, file otherwise "
            "(default: auto)."
        ),
    )
    scrape.add_argument(
        "--files-dir",
        type=Path,
        default=DEFAULT_FILES_DIR,
        help="Local destination when --upload is not used.",
    )
    scrape.add_argument(
        "--state-file",
        type=Path,
        default=DEFAULT_CACHE_STATE_PATH,
        help="Seen-URL file for local runs (gitignored by default).",
    )
    _add_worker_args(scrape)
    scrape.set_defaults(func=cmd_scrape)

    upload = subparsers.add_parser(
        "upload", help="Upload local PDFs to R2."
    )
    upload.add_argument("paths", nargs="+", help="Files or directories.")
    upload.add_argument(
        "--base-dir",
        "-b",
        type=Path,
        default=DEFAULT_FILES_DIR,
        help="Strip this prefix to derive R2 keys.",
    )
    upload.add_argument(
        "--key",
        "-k",
        default=None,
        help="Explicit R2 key (single file only).",
    )
    upload.add_argument("--deploy", action="store_true")
    upload.add_argument("--dry-run", action="store_true")
    _add_worker_args(upload)
    upload.set_defaults(func=cmd_upload)

    cleanup = subparsers.add_parser(
        "cleanup", help="Prune stale index entries."
    )
    cleanup.add_argument("--dry-run", action="store_true")
    _add_worker_args(cleanup)
    cleanup.set_defaults(func=cmd_cleanup)

    deploy = subparsers.add_parser("deploy", help="Trigger a Pages deploy.")
    _add_worker_args(deploy)
    deploy.set_defaults(func=cmd_deploy)

    state_parser = subparsers.add_parser(
        "state", help="Import or export the durable seen-URL state."
    )
    state_sub = state_parser.add_subparsers(
        dest="state_command", required=True
    )

    state_import = state_sub.add_parser(
        "import", help="Upload a local seen-URL file to R2."
    )
    state_import.add_argument(
        "--file", type=Path, default=DEFAULT_STATE_PATH
    )
    _add_worker_args(state_import)
    state_import.set_defaults(func=cmd_state_import)

    state_export = state_sub.add_parser(
        "export", help="Write the R2 seen-URL state to a local file."
    )
    state_export.add_argument(
        "--file", type=Path, default=DEFAULT_CACHE_STATE_PATH
    )
    _add_worker_args(state_export)
    state_export.set_defaults(func=cmd_state_export)

    doctor = subparsers.add_parser(
        "doctor", help="Check the worker, source pages, and configuration."
    )
    doctor.add_argument(
        "--via-worker",
        action="store_true",
        help="Check source pages through the worker /fetch proxy.",
    )
    _add_worker_args(doctor)
    doctor.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    load_local_env(WEB_SCRAPER_DIR / ".env")
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(message)s",
    )

    try:
        return args.func(args)
    except KeyboardInterrupt:
        logger.warning("Interrupted.")
        return 130
    except WorkerError as error:
        logger.error("%s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
