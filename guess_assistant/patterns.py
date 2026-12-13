"""PatternTable: the feedback code of every (guess, answer) pair, computed once.

Both strategies and the candidate filter ask the same question many times:
"what feedback would guess g produce if the answer were a?" Computing it on
demand costs O(L) Python work per pair. The expected-information strategy asks
it for every guess against every remaining candidate on every turn, so with
G = 5,156 guesses and A = 2,581 answers the first turn alone needs about 13.3
million evaluations.

The table stores the answer as a ``uint8`` matrix of shape (G, A), about 13 MB.
It is built with NumPy, one guess row at a time, vectorised over all answers,
and follows exactly the same green-then-yellow rule as ``feedback.compute_colours``.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from .feedback import GREEN, WORD_LENGTH, YELLOW, compute_code
from .vocabulary import Vocabulary

_POWERS = np.array([3 ** i for i in range(WORD_LENGTH)], dtype=np.int32)


def _encode(words: Sequence[str]) -> np.ndarray:
    """Return an (n, L) array of letter indices 0-25."""
    if not words:
        return np.zeros((0, WORD_LENGTH), dtype=np.int8)
    return (np.frombuffer("".join(words).encode("ascii"), dtype=np.uint8) - ord("a")).reshape(
        len(words), WORD_LENGTH
    ).astype(np.int8)


def letter_counts(answer_letters: np.ndarray) -> np.ndarray:
    """(n, 26) count of each letter in each answer. Computed once per answer list."""
    n = answer_letters.shape[0]
    counts = np.zeros((n, 26), dtype=np.int8)
    rows = np.arange(n)
    for i in range(WORD_LENGTH):
        np.add.at(counts, (rows, answer_letters[:, i]), 1)
    return counts


def codes_for_guess(guess: str, answer_letters: np.ndarray, answer_counts: np.ndarray | None = None) -> np.ndarray:
    """Feedback codes of ``guess`` against every answer row of ``answer_letters``.

    ``answer_letters`` is the (n, L) output of ``_encode``; ``answer_counts`` is
    ``letter_counts(answer_letters)``, passed in so a table build computes it
    once instead of once per guess. Returns an int array of length n.
    O(n * L) NumPy work.
    """
    if answer_counts is None:
        answer_counts = letter_counts(answer_letters)
    g = _encode([guess])[0]
    greens = answer_letters == g  # (n, L)
    # Letters of each answer not matched green: a green at position i always
    # uses up one copy of the guess letter g[i].
    remaining = answer_counts.copy()
    for i in range(WORD_LENGTH):
        remaining[:, g[i]] -= greens[:, i]
    yellows = np.zeros_like(greens)
    for i in range(WORD_LENGTH):
        letter = g[i]
        available = (remaining[:, letter] > 0) & ~greens[:, i]
        yellows[:, i] = available
        remaining[:, letter] -= available
    colours = greens.astype(np.int32) * GREEN + yellows.astype(np.int32) * YELLOW
    return colours @ _POWERS


class PatternTable:
    """Precomputed feedback codes for a Vocabulary.

    Invariants:
        * ``matrix.shape == (len(vocab.guesses), len(vocab.answers))``.
        * ``matrix[i, j] == compute_code(vocab.guesses[i], vocab.answers[j])``
          for every i, j (checked by the test suite against the scalar rule).
        * the table is read-only after construction.
    """

    def __init__(self, vocab: Vocabulary) -> None:
        """Build the table in O(G * A * L) vectorised work."""
        self.vocab = vocab
        answer_letters = _encode(vocab.answers)
        answer_counts = letter_counts(answer_letters)
        matrix = np.empty((len(vocab.guesses), len(vocab.answers)), dtype=np.uint8)
        for i, guess in enumerate(vocab.guesses):
            matrix[i] = codes_for_guess(guess, answer_letters, answer_counts)
        matrix.setflags(write=False)
        self.matrix = matrix

    @staticmethod
    def build_python(vocab: Vocabulary) -> np.ndarray:
        """Reference build using the scalar rule for every pair (slow; for timing and tests)."""
        matrix = np.empty((len(vocab.guesses), len(vocab.answers)), dtype=np.uint8)
        for i, guess in enumerate(vocab.guesses):
            for j, answer in enumerate(vocab.answers):
                matrix[i, j] = compute_code(guess, answer)
        return matrix

    def code(self, guess: str, answer: str) -> int:
        """Look up the feedback code of one pair in O(1)."""
        return int(self.matrix[self.vocab.guess_index[guess], self.vocab.answer_index[answer]])

    def row(self, guess: str) -> np.ndarray:
        """Codes of ``guess`` against every answer, as a read-only view."""
        return self.matrix[self.vocab.guess_index[guess]]
