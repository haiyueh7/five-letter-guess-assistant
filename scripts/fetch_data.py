"""Download and generate the data files used by the guessing assistant.

Run from the repository root:

    python scripts/fetch_data.py

All outputs are also committed under ``data/raw/``, so this script is only
needed to reproduce them from the original sources. It does two things:

1. Downloads the SCOWL American English word list (pinned release) and its
   copyright notice, checking the word list against a recorded SHA-256 hash.
2. Writes ``data/raw/wordfreq_en_zipf.tsv``: the wordfreq Zipf frequency of
   every five-letter word in that list. This step needs the optional package
   in ``requirements-data.txt`` (``pip install -r requirements-data.txt``);
   the app and tests only read the TSV and never import wordfreq.
"""

from __future__ import annotations

import hashlib
import re
import sys
import urllib.request
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
WORDFREQ_VERSION = "3.1.1"
ZIPF_FILE = "wordfreq_en_zipf.tsv"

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


def write_zipf_table() -> bool:
    """Write the Zipf frequency of every five-letter word in en_US.txt. If wordfreq is missing, keep the committed file."""
    try:
        import wordfreq
        from importlib.metadata import version
        installed = version("wordfreq")
    except ImportError:
        print(f"wordfreq is not installed; kept the committed {ZIPF_FILE}. "
              "To regenerate it: pip install -r requirements-data.txt")
        return True
    if installed != WORDFREQ_VERSION:
        print(f"warning: wordfreq {installed} installed, data was pinned to {WORDFREQ_VERSION}")
    words = sorted({line.strip() for line in open(RAW_DIR / "en_US.txt", encoding="utf-8")
                    if re.fullmatch(r"[a-z]{5}", line.strip())})
    lines = [f"# wordfreq {installed}: zipf_frequency(word, 'en') for the five-letter words of en_US.txt",
             "# Zipf = log10(occurrences per billion words); 3.0 = once per million words.",
             "# Source: wordfreq by Robyn Speer, https://github.com/rspeer/wordfreq (data CC BY-SA 4.0).",
             "word\tzipf"]
    lines += [f"{w}\t{wordfreq.zipf_frequency(w, 'en'):.2f}" for w in words]
    (RAW_DIR / ZIPF_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{ZIPF_FILE:24s} {len(words):>9,d} words")
    return True


def main() -> int:
    """Download the sources and regenerate the Zipf table; non-zero exit on a hash mismatch."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    results = [fetch(*source) for source in SOURCES]
    results.append(write_zipf_table())
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
