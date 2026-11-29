"""Seen-URL state.

Production runs use R2 through the worker. Local runs and dry runs can use a
plain file. Both backends implement the same tiny interface.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .sources import normalize_url
from .worker import WorkerClient


class SeenState(Protocol):
    urls: set[str]

    def load(self) -> None: ...

    def is_seen(self, url: str) -> bool: ...

    def add(self, url: str) -> None: ...

    def save(self) -> None: ...

    @property
    def count(self) -> int: ...


def canonicalize_urls(urls: set[str]) -> list[str]:
    """One entry per scheme-independent key, preferring HTTPS."""
    canonical: dict[str, str] = {}
    for url in urls:
        key = normalize_url(url)
        current = canonical.get(key)
        if current is None or (
            url.startswith("https://") and not current.startswith("https://")
        ):
            canonical[key] = url
    return sorted(canonical.values())


class FileSeenState:
    """A set of source URLs stored as one URL per line."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.urls: set[str] = set()
        self._keys: set[str] = set()

    def load(self) -> None:
        if self.path.exists():
            self.urls = {
                line.strip()
                for line in self.path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            }
        else:
            self.urls = set()
        self._keys = {normalize_url(url) for url in self.urls}

    def is_seen(self, url: str) -> bool:
        return normalize_url(url) in self._keys

    def add(self, url: str) -> None:
        self.urls.add(url)
        self._keys.add(normalize_url(url))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.tmp")
        tmp.write_text(
            "".join(f"{url}\n" for url in canonicalize_urls(self.urls)),
            encoding="utf-8",
        )
        tmp.replace(self.path)

    @property
    def count(self) -> int:
        return len({normalize_url(url) for url in self.urls})


class WorkerSeenState:
    """Seen URLs stored in R2 via GET/PUT /state/seen-urls.

    When the worker state is empty and `seed_file` exists, the file is used as
    a one-time migration source. This lets the first run after deployment keep
    the old history instead of re-uploading everything.
    """

    def __init__(
        self, client: WorkerClient, seed_file: Path | None = None
    ) -> None:
        self.client = client
        self.seed_file = seed_file
        self.urls: set[str] = set()
        self._keys: set[str] = set()
        self._dirty = False

    def load(self) -> None:
        self.urls = set(self.client.get_seen_urls())

        if not self.urls and self.seed_file and self.seed_file.exists():
            seed = FileSeenState(self.seed_file)
            seed.load()
            if seed.urls:
                self.urls = set(seed.urls)
                self._dirty = True

        self._keys = {normalize_url(url) for url in self.urls}

    def is_seen(self, url: str) -> bool:
        return normalize_url(url) in self._keys

    def add(self, url: str) -> None:
        self.urls.add(url)
        self._keys.add(normalize_url(url))
        self._dirty = True

    def save(self) -> None:
        if not self._dirty:
            return
        self.client.put_seen_urls(canonicalize_urls(self.urls))
        self._dirty = False

    @property
    def count(self) -> int:
        return len({normalize_url(url) for url in self.urls})
