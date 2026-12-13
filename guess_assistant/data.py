"""Loading and cleaning the data sources.

Three files, all committed (see ``scripts/fetch_data.py`` to regenerate):

1. ``data/raw/en_US.txt`` - the English Speller Database (SCOWL) American
   English word list, release rel-2026.02.25. One word per line. We keep lines
   that are exactly five lowercase ASCII letters, which drops proper nouns
   (capitalised), possessives and contractions (apostrophes), and accented words.
2. ``data/raw/wordfreq_en_zipf.tsv`` - the wordfreq 3.1.1 Zipf frequency of
   each of those words. wordfreq combines Wikipedia, film and TV subtitles,
   news, books, web text, Twitter and Reddit. Zipf = log10 of occurrences per
   billion words, so 3.0 means about once per million words.
3. ``data/blocklist.txt`` - a hand-curated list of profanity and slurs that
   are removed from the vocabulary (see the file header for the rule).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Set

from .feedback import WORD_LENGTH

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
WORD_LIST_PATH = RAW_DIR / "en_US.txt"
ZIPF_PATH = RAW_DIR / "wordfreq_en_zipf.tsv"
BLOCKLIST_PATH = REPO_ROOT / "data" / "blocklist.txt"

_WORD_RE = re.compile(rf"[a-z]{{{WORD_LENGTH}}}")
MAX_ZIPF = 8.0  # "the", the most common English word, is about 7.7


def load_word_list(path: Path = WORD_LIST_PATH) -> List[str]:
    """Return the sorted, de-duplicated five-letter lowercase words in ``path``."""
    with open(path, encoding="utf-8") as handle:
        words = {line.strip() for line in handle}
    return sorted(w for w in words if _WORD_RE.fullmatch(w))


def _content_lines(path: Path) -> List[str]:
    """Non-empty lines of ``path`` that are not '#' comments."""
    with open(path, encoding="utf-8") as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def load_blocklist(path: Path = BLOCKLIST_PATH) -> Set[str]:
    """Return the blocked words. Raises ValueError on a line that is not a five-letter word."""
    words = set()
    for line in _content_lines(path):
        if not _WORD_RE.fullmatch(line):
            raise ValueError(f"bad blocklist entry: {line!r}")
        words.add(line)
    return words


def load_zipf(path: Path = ZIPF_PATH) -> Dict[str, float]:
    """Return word -> Zipf frequency from the wordfreq TSV.

    Expects a ``word<TAB>zipf`` header after the comment lines. Raises
    ValueError on a malformed row, a duplicate word, or a value outside
    [0, MAX_ZIPF], so a corrupted file fails loudly instead of skewing the pool.
    """
    lines = _content_lines(path)
    if not lines or lines[0] != "word\tzipf":
        raise ValueError(f"{path.name}: missing 'word<TAB>zipf' header")
    table: Dict[str, float] = {}
    for line in lines[1:]:
        parts = line.split("\t")
        if len(parts) != 2 or not _WORD_RE.fullmatch(parts[0]):
            raise ValueError(f"{path.name}: malformed row {line!r}")
        word, value = parts[0], float(parts[1])
        if not 0.0 <= value <= MAX_ZIPF:
            raise ValueError(f"{path.name}: Zipf value out of range in {line!r}")
        if word in table:
            raise ValueError(f"{path.name}: duplicate word {word!r}")
        table[word] = value
    return table
