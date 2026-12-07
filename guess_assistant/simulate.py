"""Self-play: let a strategy solve hidden answers and measure how it does."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .feedback import Feedback
from .game import GameState
from .patterns import PatternTable
from .strategies import Strategy

MAX_TURNS = 20  # safety stop; every strategy here makes progress each turn
WIN_LIMIT = 6   # a game counts as a win if solved in at most this many guesses


def play(answer: str, strategy: Strategy, table: PatternTable, first_guess: Optional[str] = None) -> List[str]:
    """Play one game against ``answer`` and return the guesses made, ending with the answer.

    ``first_guess`` lets a benchmark reuse the opening move, which depends only
    on the full answer pool and so is the same for every game.
    """
    vocab = table.vocab
    if not vocab.is_answer(answer):
        raise ValueError(f"{answer!r} is not in the answer pool")
    state = GameState.new(vocab)
    guesses: List[str] = []
    for turn in range(MAX_TURNS):
        guess = first_guess if (turn == 0 and first_guess) else strategy.choose(state)
        guesses.append(guess)
        if guess == answer:
            return guesses
        state = state.apply(guess, Feedback.from_code(table.code(guess, answer)), table)
    raise RuntimeError(f"{strategy.name} did not solve {answer!r} in {MAX_TURNS} turns")


@dataclass
class BenchmarkResult:
    """Summary of a strategy over a list of answers.

    Invariants: ``sum(distribution.values()) == len(answers)``; ``mean`` is
    the average number of guesses; ``wins`` counts games solved in at most
    WIN_LIMIT guesses.
    """

    strategy: str
    answers: List[str]
    guesses_per_game: Dict[str, int]
    seconds: float
    distribution: Counter = field(default_factory=Counter)

    def __post_init__(self) -> None:
        self.distribution = Counter(self.guesses_per_game.values())

    @property
    def mean(self) -> float:
        return sum(self.guesses_per_game.values()) / len(self.guesses_per_game)

    @property
    def worst(self) -> int:
        return max(self.guesses_per_game.values())

    @property
    def wins(self) -> int:
        return sum(1 for n in self.guesses_per_game.values() if n <= WIN_LIMIT)


def benchmark(answers: Sequence[str], strategy: Strategy, table: PatternTable) -> BenchmarkResult:
    """Play every answer in ``answers`` and summarise the results."""
    start = time.perf_counter()
    opening = strategy.choose(GameState.new(table.vocab))
    results = {a: len(play(a, strategy, table, first_guess=opening)) for a in answers}
    return BenchmarkResult(strategy.name, list(answers), results, time.perf_counter() - start)
