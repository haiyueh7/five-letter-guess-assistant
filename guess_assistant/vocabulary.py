"""The Vocabulary class: which words may be guessed and which may be answers."""

from __future__ import annotations

from typing import Dict, Iterable, List, Mapping, Optional

from . import data

# Zipf 3.0 = about once per million words, the conventional boundary between
# low- and high-frequency words (van Heuven et al., 2014).
DEFAULT_MIN_ZIPF = 3.0


class Vocabulary:
    """Allowed guesses, the answer pool, and word frequencies.

    Invariants:
        * ``guesses`` is sorted, has no duplicates, and every word is five
          lowercase letters.
        * ``answers`` is sorted and is a subset of ``guesses``.
        * unless ``answers`` is given explicitly, a guess word is an answer
          exactly when its Zipf frequency is at least ``min_zipf``. This keeps
          rare words (e.g. "abaft") guessable without treating them as likely
          hidden answers. (The Assistant's fallback passes ``answers=guesses``
          to make every allowed word a possible answer.)
        * ``guess_index[w]`` is the position of ``w`` in ``guesses`` and
          ``answer_index[w]`` its position in ``answers``.
    """

    def __init__(
        self,
        guesses: Iterable[str],
        zipf: Optional[Mapping[str, float]] = None,
        min_zipf: float = DEFAULT_MIN_ZIPF,
        answers: Optional[Iterable[str]] = None,
    ) -> None:
        """Build a vocabulary.

        Args:
            guesses: every word the user may type.
            zipf: Zipf frequency per word; missing words count as 0.
            min_zipf: minimum Zipf frequency for a word to be an answer.
            answers: explicit answer list (overrides ``min_zipf``); used in
                tests with tiny hand-built vocabularies and by the fallback.
        """
        self.guesses: List[str] = sorted(set(guesses))
        for word in self.guesses:
            if len(word) != 5 or not word.isascii() or not word.isalpha() or not word.islower():
                raise ValueError(f"invalid word in vocabulary: {word!r}")
        self.zipf: Dict[str, float] = dict(zipf or {})
        self.min_zipf = min_zipf
        if answers is None:
            self.answers = [w for w in self.guesses if self.frequency(w) >= min_zipf]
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
    def from_files(cls, min_zipf: float = DEFAULT_MIN_ZIPF) -> "Vocabulary":
        """Load the word list, drop blocked words, and attach wordfreq Zipf frequencies."""
        blocked = data.load_blocklist()
        guesses = [w for w in data.load_word_list() if w not in blocked]
        return cls(guesses, data.load_zipf(), min_zipf=min_zipf)

    def is_guess(self, word: str) -> bool:
        """True if ``word`` may be guessed. O(1) dictionary lookup."""
        return word in self.guess_index

    def is_answer(self, word: str) -> bool:
        """True if ``word`` is in the answer pool. O(1) dictionary lookup."""
        return word in self.answer_index

    def frequency(self, word: str) -> float:
        """Zipf frequency of ``word`` (0.0 if unknown)."""
        return self.zipf.get(word, 0.0)

    def __len__(self) -> int:
        return len(self.guesses)

    def __repr__(self) -> str:
        return f"Vocabulary(guesses={len(self.guesses)}, answers={len(self.answers)}, min_zipf={self.min_zipf})"
