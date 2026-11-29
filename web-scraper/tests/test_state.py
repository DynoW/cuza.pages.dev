from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cuza_scraper.state import FileSeenState, WorkerSeenState


class FakeWorker:
    def __init__(self, urls: list[str] | None = None) -> None:
        self.urls = list(urls or [])
        self.saved: list[str] | None = None

    def get_seen_urls(self) -> list[str]:
        return list(self.urls)

    def put_seen_urls(self, urls: list[str]) -> None:
        self.saved = list(urls)
        self.urls = list(urls)


class FileStateTests(unittest.TestCase):
    def test_round_trip_prefers_https_and_deduplicates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "seen_urls.txt"
            state = FileSeenState(path)
            state.load()
            self.assertEqual(state.count, 0)

            state.add("http://example.com/a.zip")
            state.add("https://example.com/a.zip")
            state.add("http://example.com/b.zip")
            self.assertTrue(state.is_seen("https://example.com/a.zip"))
            self.assertTrue(state.is_seen("http://example.com/b.zip"))
            self.assertFalse(state.is_seen("https://example.com/c.zip"))

            state.save()
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                "http://example.com/b.zip\nhttps://example.com/a.zip\n",
            )

            reloaded = FileSeenState(path)
            reloaded.load()
            self.assertEqual(reloaded.count, 2)
            self.assertTrue(
                reloaded.is_seen("http://example.com/a.zip")
            )

    def test_missing_file_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = FileSeenState(Path(directory) / "missing.txt")
            state.load()
            self.assertEqual(state.count, 0)


class WorkerStateTests(unittest.TestCase):
    def test_loads_existing_worker_state(self) -> None:
        client = FakeWorker(["https://example.com/a.zip"])
        state = WorkerSeenState(client)
        state.load()
        self.assertEqual(state.count, 1)
        self.assertTrue(state.is_seen("http://example.com/a.zip"))

        state.save()
        self.assertIsNone(client.saved)

        state.add("http://example.com/b.zip")
        state.save()
        self.assertEqual(
            client.saved,
            ["http://example.com/b.zip", "https://example.com/a.zip"],
        )




if __name__ == "__main__":
    unittest.main()
