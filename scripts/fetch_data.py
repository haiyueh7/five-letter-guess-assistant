"""Download the raw data files used by the guessing assistant.

Run from the repository root:

    python scripts/fetch_data.py

The files are also committed under ``data/raw/``, so this script is only
needed to reproduce them from the original sources. Each download is checked
against a recorded SHA-256 hash when one is known; a mismatch is reported but
the file is still saved so the user can inspect it.
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

# (file name, URL, expected sha256 or None)
SOURCES = [
    (
        "en_US.txt",
        "https://raw.githubusercontent.com/en-wl/wordlist-diff/rel-2026.02.25/en_US.txt",
        "4ff7e0b6d86763e1e042ffd746e94cdf4432618702deac303a1669e2a838db04",
    ),
    (
        "WORDLIST_COPYRIGHT.txt",
        "https://raw.githubusercontent.com/en-wl/wordlist-diff/rel-2026.02.25/Copyright",
        None,
    ),
    # Project Gutenberg public-domain novels used to estimate word frequency.
    ("pg1661.txt", "https://www.gutenberg.org/cache/epub/1661/pg1661.txt", None),
    ("pg1342.txt", "https://www.gutenberg.org/cache/epub/1342/pg1342.txt", None),
    ("pg2701.txt", "https://www.gutenberg.org/cache/epub/2701/pg2701.txt", None),
    ("pg84.txt", "https://www.gutenberg.org/cache/epub/84/pg84.txt", None),
    ("pg98.txt", "https://www.gutenberg.org/cache/epub/98/pg98.txt", None),
]


def fetch(name: str, url: str, expected: str | None) -> bool:
    """Download one file into RAW_DIR. Return True if the hash matched or was unknown."""
    request = urllib.request.Request(url, headers={"User-Agent": "si507-guess-assistant/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = response.read()
    (RAW_DIR / name).write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    ok = expected is None or digest == expected
    status = "ok" if ok else f"HASH MISMATCH (got {digest})"
    print(f"{name:24s} {len(payload):>9,d} bytes  {status}")
    return ok


def main() -> int:
    """Download every source; return a non-zero exit code on any hash mismatch."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    results = [fetch(*source) for source in SOURCES]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
