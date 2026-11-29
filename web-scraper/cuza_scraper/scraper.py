"""Scrape one year of exam archives and store the PDFs."""

from __future__ import annotations

import logging
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .config import DEFAULT_FILES_DIR, DEFAULT_TEMP_DIR, WEB_SCRAPER_DIR
from .mapping import (
    build_upload_keys,
    collect_pascal_subcategories,
    is_lro_pdf,
)
from .sources import Archive, USER_AGENT, discover_archives
from .state import SeenState
from .worker import WorkerClient

logger = logging.getLogger(__name__)


@dataclass
class ScrapeStats:
    archives_found: int = 0
    archives_skipped: int = 0
    archives_processed: int = 0
    files_stored: int = 0
    failures: int = 0

    @property
    def archives_new(self) -> int:
        return self.archives_found - self.archives_skipped


class Scraper:
    """Process the archives for a single year."""

    def __init__(
        self,
        client: WorkerClient,
        state: SeenState,
        year: int,
        *,
        upload: bool,
        dry_run: bool,
        force_archive: bool | None = None,
        via_worker: bool = False,
        files_dir: Path = DEFAULT_FILES_DIR,
        temp_dir: Path = DEFAULT_TEMP_DIR,
    ) -> None:
        self.client = client
        self.state = state
        self.year = year
        self.upload = upload
        self.dry_run = dry_run
        self.force_archive = force_archive
        self.via_worker = via_worker
        self.files_dir = files_dir
        self.temp_dir = temp_dir

    def run(self) -> ScrapeStats:
        stats = ScrapeStats()
        archives = discover_archives(
            self.client.session,
            self.year,
            force_archive=self.force_archive,
            worker=self.client if self.via_worker else None,
        )
        stats.archives_found = len(archives)

        for archive in archives:
            if self.state.is_seen(archive.url):
                stats.archives_skipped += 1
                logger.debug("Already seen: %s", archive.filename)
                continue

            if self.dry_run:
                logger.info(
                    "[dry-run] would process %s (%s)",
                    archive.filename,
                    archive.exam_type,
                )
                continue

            self._process(archive, stats)

        if not self.dry_run:
            self.state.save()

        return stats

    def _process(self, archive: Archive, stats: ScrapeStats) -> bool:
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        zip_path = self.temp_dir / archive.filename
        extract_dir = self.temp_dir / f"extract_{zip_path.stem}"

        try:
            if not self._download(archive.url, zip_path):
                return False

            stored_files, failures = self._prepare_and_store(
                zip_path, extract_dir, archive
            )

            if failures:
                stats.failures += failures
                logger.error(
                    "%s file(s) failed for %s; leaving it unseen so the next "
                    "run retries it.",
                    failures,
                    archive.filename,
                )
                return False

            if not stored_files:
                logger.warning(
                    "Nothing stored for %s (no Romanian PDFs or no mapping).",
                    archive.filename,
                )
                return False

            self.state.add(archive.url)
            stats.archives_processed += 1
            stats.files_stored += len(stored_files)
            return True
        except zipfile.BadZipFile as error:
            logger.warning("Bad ZIP %s: %s", archive.filename, error)
            return False
        except Exception:
            logger.exception("Error processing %s", archive.filename)
            stats.failures += 1
            return False
        finally:
            shutil.rmtree(extract_dir, ignore_errors=True)
            zip_path.unlink(missing_ok=True)

    def _download(self, url: str, target: Path) -> bool:
        try:
            if self.via_worker:
                response = self.client.fetch_source(url, stream=True)
                if not response.ok:
                    logger.error(
                        "Worker proxy download failed for %s (HTTP %s)",
                        url,
                        response.status_code,
                    )
                    return False
            else:
                response = self.client.session.get(
                    url,
                    headers={"User-Agent": USER_AGENT},
                    timeout=60,
                    stream=True,
                )
                response.raise_for_status()

            with target.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        handle.write(chunk)
            logger.info("Downloaded %s", target.name)
            return True
        except Exception as error:
            logger.error("Download failed for %s: %s", url, error)
            return False

    def _prepare_and_store(
        self, zip_path: Path, extract_dir: Path, archive: Archive
    ) -> tuple[set[Path], int]:
        extract_dir.mkdir(parents=True, exist_ok=True)
        pdf_paths = self._extract_pdfs(zip_path, extract_dir)
        lro_pdfs = [path for path in pdf_paths if is_lro_pdf(path.name)]
        logger.info(
            "%s: %s PDF(s), %s Romanian",
            zip_path.name,
            len(pdf_paths),
            len(lro_pdfs),
        )

        if not lro_pdfs:
            return set(), 0

        pascal_subcats = collect_pascal_subcategories(
            [path.name for path in lro_pdfs]
        )
        uploads: list[tuple[Path, str]] = []
        for pdf_path in lro_pdfs:
            uploads.extend(
                build_upload_keys(
                    pdf_path,
                    archive.exam_type,
                    str(self.year),
                    pascal_subcats=pascal_subcats,
                )
            )

        if not uploads:
            logger.error(
                "No R2 key could be built for %s; update mapping.py and add "
                "a test fixture.",
                zip_path.name,
            )
            return set(), len(lro_pdfs)

        if self.upload:
            results = self.client.upload_batch(uploads)
            if len(results) != len(uploads):
                logger.error(
                    "Worker returned %s result(s) for %s upload(s).",
                    len(results),
                    len(uploads),
                )
                return set(), len(lro_pdfs)

            failed = {
                path for (path, _), ok in zip(uploads, results) if not ok
            }
            stored = {path for path, _ in uploads} - failed
            return stored, len(failed)

        failures = 0
        stored = set()
        for pdf_path, key in uploads:
            if self._save_locally(pdf_path, key):
                stored.add(pdf_path)
            else:
                failures += 1
        return stored, failures

    def _extract_pdfs(self, zip_path: Path, extract_dir: Path) -> list[Path]:
        pdf_paths: list[Path] = []
        with zipfile.ZipFile(zip_path, "r") as archive:
            for info in archive.filelist:
                if not info.filename.lower().endswith(".pdf"):
                    continue
                if info.file_size <= 0:
                    continue
                try:
                    archive.extract(info, extract_dir)
                    path = extract_dir / info.filename
                    if path.is_file() and path.stat().st_size > 0:
                        pdf_paths.append(path)
                except Exception as error:
                    logger.warning(
                        "Error extracting %s: %s", info.filename, error
                    )
        return pdf_paths

    def _save_locally(self, source: Path, key: str) -> bool:
        try:
            target = self.files_dir / key
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            try:
                display = target.relative_to(WEB_SCRAPER_DIR)
            except ValueError:
                display = target
            logger.info("Saved locally: %s", display)
            return True
        except OSError as error:
            logger.error("Local save error: %s", error)
            return False
