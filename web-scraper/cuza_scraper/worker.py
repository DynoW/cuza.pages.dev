"""HTTP client for the cuza-worker API."""

from __future__ import annotations

import base64
import logging
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

UPLOAD_CHUNK_SIZE = 20


class WorkerError(RuntimeError):
    """Raised when the worker returns an unexpected response."""


def build_auth_header(password: str) -> dict[str, str]:
    token = base64.b64encode(f"scraper:{password}".encode("utf-8")).decode(
        "utf-8"
    )
    return {"Authorization": f"Bearer {token}"}


def create_session(
    total_retries: int = 3, backoff_factor: float = 0.5
) -> requests.Session:
    retry = Retry(
        total=total_retries,
        read=total_retries,
        connect=total_retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=frozenset(["GET", "POST", "PUT"]),
        raise_on_status=False,
    )

    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


class WorkerClient:
    """Small wrapper around the worker routes the scraper needs."""

    def __init__(
        self,
        base_url: str,
        password: str,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.password = password
        self.session = session or create_session()

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def ping(self) -> str:
        response = self.session.get(self._url("/ping"), timeout=20)
        response.raise_for_status()
        return response.text.strip()

    def structure(self) -> dict[str, list[str]]:
        response = self.session.get(self._url("/structure"), timeout=30)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise WorkerError("/structure did not return an object")
        return payload

    def fetch_source(self, url: str, stream: bool = False) -> requests.Response:
        """Fetch a source URL through the worker's allowlisted /fetch proxy."""
        return self.session.get(
            self._url("/fetch"),
            params={"url": url},
            headers=build_auth_header(self.password),
            timeout=120,
            stream=stream,
        )

    def probe_batch(self) -> tuple[bool, str]:
        """Check whether POST /upload-batch exists without sending a file."""
        try:
            response = self.session.post(
                self._url("/upload-batch"), timeout=20
            )
        except requests.RequestException as error:
            return False, str(error)

        if response.status_code == 404:
            return False, "404 (route missing)"
        if response.status_code >= 500:
            return False, f"{response.status_code} (worker error)"
        return True, f"{response.status_code} (route present)"

    def upload_batch(self, uploads: list[tuple[Path, str]]) -> list[bool]:
        """Upload (path, key) pairs in chunks; one result per input entry."""
        results: list[bool] = []
        for start in range(0, len(uploads), UPLOAD_CHUNK_SIZE):
            chunk = uploads[start : start + UPLOAD_CHUNK_SIZE]
            results.extend(self._upload_chunk(chunk))
        return results

    def _upload_chunk(self, uploads: list[tuple[Path, str]]) -> list[bool]:
        handles = []
        try:
            files = []
            data = []
            for path, key in uploads:
                handle = path.open("rb")
                handles.append(handle)
                files.append(("file", (path.name, handle, "application/pdf")))
                data.append(("key", key))

            response = self.session.post(
                self._url("/upload-batch"),
                headers=build_auth_header(self.password),
                files=files,
                data=data,
                timeout=300,
            )

            if not response.ok:
                logger.error(
                    "Batch upload failed (%s): %s",
                    response.status_code,
                    response.text,
                )
                return [False] * len(uploads)

            try:
                count = response.json().get("count", len(uploads))
            except ValueError:
                logger.error(
                    "Batch upload returned invalid JSON: %s",
                    response.text[:200],
                )
                return [False] * len(uploads)

            logger.info("Batch uploaded %s file(s)", count)
            return [True] * len(uploads)
        except (requests.RequestException, OSError) as error:
            logger.error("Batch upload error: %s", error)
            return [False] * len(uploads)
        finally:
            for handle in handles:
                handle.close()

    def trigger_deploy(self) -> bool:
        try:
            response = self.session.post(
                self._url("/trigger-deploy"),
                headers=build_auth_header(self.password),
                timeout=120,
            )
        except requests.RequestException as error:
            logger.error("Deploy trigger error: %s", error)
            return False

        if response.ok:
            logger.info("Deploy triggered successfully")
            return True

        logger.error(
            "Deploy trigger failed (%s): %s",
            response.status_code,
            response.text,
        )
        return False

    def get_seen_urls(self) -> list[str]:
        response = self.session.get(
            self._url("/state/seen-urls"),
            headers=build_auth_header(self.password),
            timeout=30,
        )
        if response.status_code == 404:
            raise WorkerError(
                "Worker does not expose /state/seen-urls. Deploy the worker "
                "from main first."
            )
        if not response.ok:
            raise WorkerError(
                f"Seen-URL read failed ({response.status_code}): {response.text}"
            )

        try:
            payload = response.json()
        except ValueError as error:
            raise WorkerError(
                f"Seen-URL read returned invalid JSON: {response.text}"
            ) from error

        urls = payload.get("urls") if isinstance(payload, dict) else None
        if not isinstance(urls, list):
            raise WorkerError("Seen-URL read returned an unexpected payload")
        return [url for url in urls if isinstance(url, str)]

    def put_seen_urls(self, urls: list[str]) -> None:
        response = self.session.put(
            self._url("/state/seen-urls"),
            headers=build_auth_header(self.password),
            json={"urls": urls},
            timeout=60,
        )
        if not response.ok:
            raise WorkerError(
                f"Seen-URL write failed ({response.status_code}): {response.text}"
            )

    def cleanup_index(self, dry_run: bool = False) -> dict:
        endpoint = self._url("/cleanup-index")
        if dry_run:
            endpoint = f"{endpoint}?dryRun=true"

        response = self.session.post(
            endpoint,
            headers=build_auth_header(self.password),
            timeout=300,
        )
        if not response.ok:
            raise WorkerError(
                f"Cleanup failed ({response.status_code}): {response.text}"
            )

        try:
            return response.json()
        except ValueError as error:
            raise WorkerError(
                f"Cleanup returned invalid JSON: {response.text}"
            ) from error
