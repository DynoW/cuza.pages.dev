"""Discovery of exam archives on subiecte.edu.ro.

Network access is isolated here so parsing can be tested with plain HTML
fixtures and no mocking framework.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING
from urllib.parse import urljoin, urlparse

import requests

if TYPE_CHECKING:
    from .worker import WorkerClient

logger = logging.getLogger(__name__)

BASE_HOST = "subiecte.edu.ro"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

_RE_IUN = re.compile(r"(?:^|[_-])iun")
_RE_IUL = re.compile(r"(?:^|[_-])iul")
_RE_AUG = re.compile(r"(?:^|[_-])aug")

# The year must be part of the ZIP filename; a directory such as /2027/ can
# still list 2026 archives.
_RE_SUBJECT_CODE = re.compile(r"(?:^|_)e_?[acd](?:_|\.)")


@dataclass(frozen=True)
class Archive:
    """One ZIP archive discovered on a source page."""

    url: str
    filename: str
    exam_type: str
    page_url: str


def normalize_url(url: str) -> str:
    """Return a scheme-independent key for a source URL."""
    return url.split("://", 1)[-1].rstrip("/")


def _fetch_page_via_worker(
    worker: "WorkerClient", url: str
) -> tuple[str, str]:
    try:
        response = worker.fetch_source(url)
        if response.ok:
            return response.text, url

        if url.startswith("https://"):
            http_url = url.replace("https://", "http://", 1)
            response = worker.fetch_source(http_url)
            if response.ok:
                logger.debug("Proxy HTTPS failed, using HTTP: %s", http_url)
                return response.text, http_url

        logger.warning(
            "Worker proxy could not fetch %s (HTTP %s)",
            url,
            response.status_code,
        )
    except requests.RequestException as error:
        logger.warning("Worker proxy error for %s: %s", url, error)

    return "", url


def source_urls(
    year: int,
    *,
    force_archive: bool | None = None,
    now_year: int | None = None,
) -> list[str]:
    """Build the three source pages for a year.

    Archive subdomains only exist for past years. Next year's model papers are
    published during the current autumn on the main domain, so future years
    must not use an archive subdomain.
    """
    now_year = now_year or datetime.now().year

    if force_archive is True:
        archive = str(year)
    elif force_archive is False:
        archive = ""
    else:
        archive = str(year) if year < now_year else ""

    host = f"subiecte{archive}.edu.ro"
    return [
        f"https://{host}/{year}/bacalaureat/modeledesubiecte/probescrise/",
        f"https://{host}/{year}/simulare/simulare_bac_XII/",
        f"https://{host}/{year}/bacalaureat/Subiecte_si_bareme/",
    ]


def fetch_page(
    session: requests.Session,
    url: str,
    worker: "WorkerClient | None" = None,
) -> tuple[str, str]:
    """Fetch a source page, falling back to HTTP when HTTPS fails.

    When `worker` is set, requests go through the worker's /fetch proxy because
    GitHub Actions runners cannot reach subiecte.edu.ro directly.

    Returns (html, actual_url). An empty HTML string means the page failed.
    """
    if worker is not None:
        return _fetch_page_via_worker(worker, url)

    headers = {"User-Agent": USER_AGENT}

    try:
        response = session.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        return response.text, url
    except requests.RequestException as error:
        if not url.startswith("https://"):
            logger.warning("Error fetching %s: %s", url, error)
            return "", url

        http_url = url.replace("https://", "http://", 1)
        logger.debug("HTTPS failed, trying HTTP: %s", http_url)
        try:
            response = session.get(http_url, headers=headers, timeout=30)
            response.raise_for_status()
            return response.text, http_url
        except requests.RequestException as http_error:
            logger.warning("Error fetching %s: %s", http_url, http_error)
            return "", url


def extract_zip_links(html: str, base_url: str, year: int) -> list[str]:
    """Extract exam ZIP links from a source page.

    The filters are intentionally based on the filename, not the full URL:
    a page can live under /2027/ while still listing 2026 archives.
    """
    hrefs = re.findall(r'href="([^"]+\.zip)"', html, re.IGNORECASE)
    year_text = str(year)

    links: list[str] = []
    for href in hrefs:
        link = (
            href
            if href.startswith(("http://", "https://"))
            else urljoin(base_url, href)
        )
        filename = os.path.basename(urlparse(link).path).lower()

        if year_text not in filename:
            continue
        if not _RE_SUBJECT_CODE.search(filename):
            continue
        if "minoritatea" in filename:
            continue

        links.append(link)

    return sorted(set(links))


def determine_exam_type(page_url: str, zip_filename: str = "") -> str:
    """Map a source page/archive to the folder name used in R2."""
    page_lower = page_url.lower()
    filename_lower = zip_filename.lower()

    if "rezerv" in filename_lower:
        if "speciala" in filename_lower:
            return "Sesiunea-speciala-rezerva"
        if _RE_IUN.search(filename_lower) or _RE_IUL.search(filename_lower):
            return "Sesiunea-I-rezerva"
        if _RE_AUG.search(filename_lower):
            return "Sesiunea-II-rezerva"

    if "speciala" in filename_lower:
        return "Sesiunea-speciala"
    if _RE_IUN.search(filename_lower) or _RE_IUL.search(filename_lower):
        return "Sesiunea-I"
    if _RE_AUG.search(filename_lower):
        return "Sesiunea-II"

    if "simulare" in page_lower or "sim" in filename_lower:
        if "simulare_ii" in filename_lower:
            return "-"
        return "Simulare"

    if "modeledesubiecte" in page_lower or "model" in filename_lower:
        return "Model"

    return "-"


def discover_archives(
    session: requests.Session,
    year: int,
    *,
    force_archive: bool | None = None,
    now_year: int | None = None,
    worker: "WorkerClient | None" = None,
) -> list[Archive]:
    """Fetch all source pages for a year and return unique archives."""
    archives: list[Archive] = []
    seen: set[str] = set()

    for page_url in source_urls(
        year, force_archive=force_archive, now_year=now_year
    ):
        html, actual_url = fetch_page(session, page_url, worker=worker)
        if not html:
            continue

        for zip_url in extract_zip_links(html, actual_url, year):
            key = normalize_url(zip_url)
            if key in seen:
                continue
            seen.add(key)
            filename = os.path.basename(urlparse(zip_url).path)
            archives.append(
                Archive(
                    url=zip_url,
                    filename=filename,
                    exam_type=determine_exam_type(actual_url, filename),
                    page_url=actual_url,
                )
            )

    return archives
