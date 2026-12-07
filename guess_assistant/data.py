"""Loading and cleaning the raw data sources.

Two sources, both stored under ``data/raw/`` (see ``scripts/fetch_data.py``):

1. The English Speller Database (SCOWL) American English word list
   ``en_US.txt``, release rel-2026.02.25. One word per line. We keep lines that
   are exactly five lowercase ASCII letters, which drops proper nouns
   (capitalised), possessives and contractions (apostrophes), and accented words.
2. Five public-domain novels from Project Gutenberg (``pg*.txt``). We cut each
   file to the text between the ``*** START OF`` and ``*** END OF`` markers so
   that Gutenberg's licence boilerplate is not counted, lowercase it, and count
   runs of ASCII letters as tokens.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Iterable, List

from .feedback import WORD_LENGTH

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
WORD_LIST_PATH = RAW_DIR / "en_US.txt"
CORPUS_GLOB = "pg*.txt"

_WORD_RE = re.compile(rf"[a-z]{{{WORD_LENGTH}}}")
_TOKEN_RE = re.compile(r"[a-z]+")
START_MARKER = "*** START OF"
END_MARKER = "*** END OF"


def load_word_list(path: Path = WORD_LIST_PATH) -> List[str]:
    """Return the sorted, de-duplicated five-letter lowercase words in ``path``."""
    with open(path, encoding="utf-8") as handle:
        words = {line.strip() for line in handle}
    return sorted(w for w in words if _WORD_RE.fullmatch(w))


def strip_gutenberg_boilerplate(text: str) -> str:
    """Return only the book body between the Gutenberg START and END markers.

    Raises ValueError if either marker is missing, because counting the licence
    text would silently distort word frequencies.
    """
    start = text.find(START_MARKER)
    end = text.find(END_MARKER)
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Gutenberg start/end markers not found")
    body_start = text.find("\n", start) + 1
    return text[body_start:end]


def count_tokens(texts: Iterable[str]) -> Counter:
    """Count lowercase alphabetic tokens across ``texts``."""
    counts: Counter = Counter()
    for text in texts:
        counts.update(_TOKEN_RE.findall(text.lower()))
    return counts


def corpus_paths(raw_dir: Path = RAW_DIR) -> List[Path]:
    """Return the Gutenberg files in ``raw_dir``, sorted by name."""
    return sorted(raw_dir.glob(CORPUS_GLOB))


def load_corpus_counts(paths: Iterable[Path] | None = None) -> Counter:
    """Return token counts over the bodies of the given Gutenberg files."""
    paths = corpus_paths() if paths is None else list(paths)
    if not paths:
        raise FileNotFoundError(f"no {CORPUS_GLOB} files in {RAW_DIR}; run scripts/fetch_data.py")
    bodies = []
    for path in paths:
        with open(path, encoding="utf-8-sig") as handle:
            bodies.append(strip_gutenberg_boilerplate(handle.read()))
    return count_tokens(bodies)
