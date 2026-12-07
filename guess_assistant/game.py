"""GameState: what is still possible after the feedback seen so far."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np

from .feedback import Feedback, compute_code
from .patterns import PatternTable
from .vocabulary import Vocabulary


class InconsistentFeedbackError(ValueError):
    """Raised when no answer in the pool matches all the feedback given."""


@dataclass(frozen=True)
class GameState:
    """An immutable snapshot of one game.

    Attributes:
        vocab: the vocabulary being played.
        candidates: sorted indices into ``vocab.answers`` still consistent
            with every (guess, feedback) pair in ``history``.
        history: the (guess, feedback) pairs applied so far, in order.

    Invariants:
        * ``candidates`` is a sorted array of unique answer indices.
        * the true answer is never removed: for each (g, f) in history and
          each candidate index j, ``Feedback.between(g, vocab.answers[j]) == f``,
          and every answer satisfying all of history is a candidate.
        * ``candidates`` is non-empty; ``apply`` raises instead of creating an
          empty state, because that means the user typed feedback that no
          answer in the pool could produce.
    """

    vocab: Vocabulary
    candidates: np.ndarray
    history: Tuple[Tuple[str, Feedback], ...] = field(default=())

    @classmethod
    def new(cls, vocab: Vocabulary) -> "GameState":
        """A fresh game where every answer is still possible."""
        return cls(vocab, np.arange(len(vocab.answers)), ())

    def apply(self, guess: str, feedback: Feedback, table: Optional[PatternTable] = None) -> "GameState":
        """Return a new state keeping only candidates that would produce ``feedback``.

        With a PatternTable the filter is one vectorised comparison over the
        candidates' row slice, O(C). Without one it calls the scalar feedback
        rule for each candidate, O(C * L) in Python.
        """
        if not self.vocab.is_guess(guess):
            raise ValueError(f"{guess!r} is not in the guess list")
        target = feedback.code
        if table is not None:
            row = table.row(guess)
            keep = self.candidates[row[self.candidates] == target]
        else:
            answers = self.vocab.answers
            keep = np.array(
                [j for j in self.candidates if compute_code(guess, answers[j]) == target],
                dtype=self.candidates.dtype,
            )
        if keep.size == 0:
            raise InconsistentFeedbackError(
                f"no answer matches {guess} -> {feedback.to_string()} after {len(self.history)} earlier guesses"
            )
        return GameState(self.vocab, keep, self.history + ((guess, feedback),))

    @property
    def candidate_words(self) -> List[str]:
        """Remaining candidate answers as words, alphabetical."""
        return [self.vocab.answers[j] for j in self.candidates]

    @property
    def is_solved(self) -> bool:
        """True once the last feedback was all green."""
        return bool(self.history) and self.history[-1][1].is_solved

    def __len__(self) -> int:
        return int(self.candidates.size)
