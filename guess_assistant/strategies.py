"""Guess-selection strategies.

Two strategies are compared (see SPEC.md, "DS&A decision"):

* ``FrequencyStrategy`` - the straightforward baseline. Count, for each letter,
  how many remaining candidates contain it; score each *candidate* word by the
  sum of those counts over its distinct letters; guess the best. Cost per turn
  is O(C * L): one pass to count letters, one pass to score.

* ``EntropyStrategy`` - expected information gain. For every allowed guess g,
  group the remaining candidates by the feedback g would produce (a
  pattern -> count histogram), and score g by the Shannon entropy of that
  histogram, assuming each candidate is equally likely. The guess whose
  feedback is most uncertain splits the candidates most evenly. Cost per turn
  is O(G * C) table lookups; with the PatternTable these are done by NumPy.

Ties are broken deterministically: higher score, then a word that could itself
be the answer, then alphabetical order. This makes every strategy a pure
function of the game state, which the tests rely on.
"""

from __future__ import annotations

import heapq
import math
from abc import ABC, abstractmethod
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence

import numpy as np

from .feedback import NUM_PATTERNS, compute_code
from .game import GameState
from .patterns import PatternTable

_ROUND = 9  # decimal places used when comparing float scores for ties


@dataclass(frozen=True)
class Suggestion:
    """One ranked guess.

    Invariants: ``word`` is in the vocabulary's guess list; ``is_candidate`` is
    True exactly when ``word`` is still a possible answer in the state that
    produced it.
    """

    word: str
    score: float
    is_candidate: bool


def top_k(scores: Dict[str, float], candidates: set, k: int) -> List[Suggestion]:
    """Return the k best words using a size-k heap: O(n log k) for n words.

    Order: score descending, then candidates first, then alphabetical.
    """
    best = heapq.nsmallest(
        k,
        scores.items(),
        key=lambda item: (-round(item[1], _ROUND), item[0] not in candidates, item[0]),
    )
    return [Suggestion(w, s, w in candidates) for w, s in best]


def top_k_by_sorting(scores: Dict[str, float], candidates: set, k: int) -> List[Suggestion]:
    """Same result as ``top_k`` but by sorting everything: O(n log n). Used to test ``top_k``."""
    ordered = sorted(scores.items(), key=lambda item: (-round(item[1], _ROUND), item[0] not in candidates, item[0]))
    return [Suggestion(w, s, w in candidates) for w, s in ordered[:k]]


def entropy_of_counts(counts: Iterable[int]) -> float:
    """Shannon entropy in bits of a histogram of bucket sizes."""
    counts = [c for c in counts if c > 0]
    total = sum(counts)
    if total == 0:
        return 0.0
    return -sum((c / total) * math.log2(c / total) for c in counts)


def bucket_candidates(guess: str, candidate_words: Sequence[str]) -> Dict[int, List[str]]:
    """Group candidates by the feedback code ``guess`` would produce (pure Python, dict-based)."""
    buckets: Dict[int, List[str]] = defaultdict(list)
    for word in candidate_words:
        buckets[compute_code(guess, word)].append(word)
    return dict(buckets)


def entropy_reference(guess: str, candidate_words: Sequence[str]) -> float:
    """Entropy of ``guess`` computed directly from the feedback rule; the test oracle."""
    return entropy_of_counts(len(v) for v in bucket_candidates(guess, candidate_words).values())


class Strategy(ABC):
    """A rule for choosing the next guess from a GameState."""

    name: str = "strategy"

    @abstractmethod
    def scores(self, state: GameState) -> Dict[str, float]:
        """Score every word this strategy is willing to guess; higher is better."""

    def rank(self, state: GameState, k: int = 10) -> List[Suggestion]:
        """The k best guesses for ``state``."""
        if len(state) == 1:
            only = state.candidate_words[0]
            return [Suggestion(only, 0.0, True)]
        return top_k(self.scores(state), set(state.candidate_words), k)

    def choose(self, state: GameState) -> str:
        """The single best guess for ``state``."""
        return self.rank(state, 1)[0].word


class FrequencyStrategy(Strategy):
    """Baseline: guess the candidate whose distinct letters are most common among candidates."""

    name = "frequency"

    def scores(self, state: GameState) -> Dict[str, float]:
        words = state.candidate_words
        letter_df: Counter = Counter()
        for word in words:
            letter_df.update(set(word))
        return {w: float(sum(letter_df[ch] for ch in set(w))) for w in words}


class EntropyStrategy(Strategy):
    """Expected information: guess the word whose feedback splits the candidates most evenly.

    Searches every allowed guess, not only candidates, because a non-candidate
    can split the candidates better (e.g. when five candidates differ only in
    their first letter).
    """

    name = "entropy"

    def __init__(self, table: PatternTable) -> None:
        self.table = table

    def entropies(self, state: GameState) -> np.ndarray:
        """Entropy of every guess (indexed like ``vocab.guesses``) for the current candidates.

        Builds a (G, 243) histogram with one ``np.bincount`` over the (G, C)
        slice of the pattern table: O(G * C) work and memory.
        """
        sub = self.table.matrix[:, state.candidates].astype(np.int64)
        num_guesses = sub.shape[0]
        offsets = (np.arange(num_guesses, dtype=np.int64) * NUM_PATTERNS)[:, None]
        hist = np.bincount((sub + offsets).ravel(), minlength=num_guesses * NUM_PATTERNS)
        hist = hist.reshape(num_guesses, NUM_PATTERNS).astype(np.float64)
        p = hist / len(state)
        with np.errstate(divide="ignore", invalid="ignore"):
            terms = np.where(p > 0, p * np.log2(p), 0.0)
        return -terms.sum(axis=1)

    def scores(self, state: GameState) -> Dict[str, float]:
        ent = self.entropies(state)
        return dict(zip(state.vocab.guesses, ent.tolist()))


def explain_guess(state: GameState, guess: str) -> List[tuple]:
    """How ``guess`` would split the current candidates.

    Returns ``(code, words)`` pairs sorted by bucket size, largest first, then
    by code. The bucket sizes are exactly what ``EntropyStrategy`` scores.
    """
    buckets = bucket_candidates(guess, state.candidate_words)
    return sorted(buckets.items(), key=lambda kv: (-len(kv[1]), kv[0]))
