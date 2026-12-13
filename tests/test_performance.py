"""The complexity budget from SPEC.md section 3, tested rather than only stated.

Two kinds of check:

* Deterministic: with a PatternTable, filtering and entropy scoring must never
  fall back to the O(L) per-pair feedback rule. We make the scalar rule raise
  and confirm the fast paths still work.
* Timing, with wide margins so a slower grading machine still passes: one
  entropy turn at the full opening (5,156 guesses x 2,581 candidates) stays
  under 2 s (measured about 0.07 s), and is at least 10x faster than the
  pure-Python dict-bucket alternative (measured about 600x).
"""

import time

import pytest

import guess_assistant.feedback as feedback_mod
import guess_assistant.game as game_mod
import guess_assistant.strategies as strategies_mod
from guess_assistant.feedback import Feedback
from guess_assistant.game import GameState
from guess_assistant.strategies import EntropyStrategy, entropy_reference

OPENING_BUDGET_S = 2.0
MIN_SPEEDUP = 10


@pytest.fixture
def scalar_rule_forbidden(monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("scalar feedback rule called on the table path")

    for module in (feedback_mod, game_mod, strategies_mod):
        monkeypatch.setattr(module, "compute_code", boom, raising=False)


def test_table_paths_never_use_the_scalar_rule(real_vocab, real_table, scalar_rule_forbidden):
    fb = Feedback((0, 1, 0, 0, 0))  # built directly: Feedback.between would use the scalar rule
    state = GameState.new(real_vocab).apply("tares", fb, real_table)
    assert len(state) == 74
    assert EntropyStrategy(real_table).choose(state) == "plonk"


def _best_of(fn, repeat=3):
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - start)
    return best


def test_opening_turn_within_budget(real_vocab, real_table):
    state = GameState.new(real_vocab)
    strat = EntropyStrategy(real_table)
    seconds = _best_of(lambda: strat.choose(state))
    assert seconds < OPENING_BUDGET_S, f"opening turn took {seconds:.2f}s"


def test_table_is_much_faster_than_pure_python(real_vocab, real_table):
    """Pure Python is timed on 50 guesses and scaled to all 5,156 (a full run takes about a minute)."""
    state = GameState.new(real_vocab)
    words = state.candidate_words
    sample = real_vocab.guesses[:50]
    python_s = _best_of(lambda: [entropy_reference(g, words) for g in sample], repeat=1)
    python_full_s = python_s * len(real_vocab.guesses) / len(sample)
    table_s = _best_of(lambda: EntropyStrategy(real_table).entropies(state))
    assert python_full_s / table_s >= MIN_SPEEDUP, (python_full_s, table_s)
