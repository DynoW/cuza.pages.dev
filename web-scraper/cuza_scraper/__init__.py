"""CuzaPages PDF scraper.

The package is intentionally small: sources.py discovers archives, mapping.py
turns PDF filenames into R2 keys, worker.py talks to the Cloudflare Worker, and
state.py remembers what was already processed.
"""

__version__ = "2.0.0"
