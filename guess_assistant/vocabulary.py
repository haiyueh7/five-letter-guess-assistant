"""The Vocabulary class: which words may be guessed and which may be answers."""

from __future__ import annotations

from collections import Counter
from typing import Dict, Iterable, List, Mapping, Optional

from . import data

DEFAULT_MIN_COUNT = 2


class Vocabulary:
    """Allowed guesses, the answer pool, and corpus word counts.

    Invariants:
        * ``guesses`` is sorted, has no duplicates, and every word is five
          lowercase letters.
        * ``answers`` is sorted and is a subset of ``guesses``.
        * unless ``answers`` is given explicitly, a guess word is an answer
          exactly when its corpus count is at least ``min_count``. This keeps
          obscure words (e.g. "abbes") guessable without treating them as
          plausible hidden answers. (The Assistant's fallback passes
          ``answers=guesses`` to make every allowed word a possible answer.)
        * ``guess_index[w]`` is the position of ``w`` in ``guesses`` and
          ``answer_index[w]`` its position in ``answers``.
    """

    def __init__(
        self,
        guesses: Iterable[str],
        counts: Optional[Mapping[str, int]] = None,
        min_count: int = DEFAULT_MIN_COUNT,
        answers: Optional[Iterable[str]] = None,
    ) -> None:
        """Build a vocabulary.

        Args:
            guesses: every word the user may type.
            counts: corpus frequency per word; missing words count as 0.
            min_count: minimum corpus count for a word to be an answer.
            answers: explicit answer list (overrides ``min_count``); used in
                tests with tiny hand-built vocabularies.
        """
        self.guesses: List[str] = sorted(set(guesses))
        for word in self.guesses:
            if len(word) != 5 or not word.isascii() or not word.isalpha() or not word.islower():
                raise ValueError(f"invalid word in vocabulary: {word!r}")
        self.counts: Counter = Counter(counts or {})
        self.min_count = min_count
        if answers is None:
            self.answers = [w for w in self.guesses if self.counts[w] >= min_count]
        else:
            self.answers = sorted(set(answers))
            missing = set(self.answers) - set(self.guesses)
            if missing:
                raise ValueError(f"answers not in guesses: {sorted(missing)[:5]}")
        if not self.answers:
            raise ValueError("answer pool is empty")
        self.guess_index: Dict[str, int] = {w: i for i, w in enumerate(self.guesses)}
        self.answer_index: Dict[str, int] = {w: i for i, w in enumerate(self.answers)}

    @classmethod
    def from_files(cls, min_count: int = DEFAULT_MIN_COUNT) -> "Vocabulary":
        """Load the real word list and Gutenberg corpus from ``data/raw``."""
        return cls(data.load_word_list(), data.load_corpus_counts(), min_count=min_count)

    def is_guess(self, word: str) -> bool:
        """True if ``word`` may be guessed. O(1) dictionary lookup."""
        return word in self.guess_index

    def is_answer(self, word: str) -> bool:
        """True if ``word`` is in the answer pool. O(1) dictionary lookup."""
        return word in self.answer_index

    def frequency(self, word: str) -> int:
        """Corpus count of ``word`` (0 if it never appears)."""
        return self.counts[word]

    def __len__(self) -> int:
        return len(self.guesses)

    def __repr__(self) -> str:
        return f"Vocabulary(guesses={len(self.guesses)}, answers={len(self.answers)}, min_count={self.min_count})"
