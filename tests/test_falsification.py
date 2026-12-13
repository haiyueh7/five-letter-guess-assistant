"""The falsification line from SPEC.md, checked directly.

SPEC.md: "If, for any answer in the pool, filtering on the feedback a guess
produces against that answer removes the answer from the candidates, or the
recommended guess has lower expected information than an exhaustive search
over all 5,156 guesses finds, the system does not meet its spec."
"""

import random

import pytest

from guess_assistant.feedback import Feedback, compute_code
from guess_assistant.game import GameState
from guess_assistant.strategies import EntropyStrategy, entropy_reference

REPEATED_LETTER_GUESSES = ["geese", "llama", "eerie", "mamma", "sassy"]


def test_every_answer_survives_filtering(real_vocab, real_table):
    """Every answer in the pool (2,581), each with repeated-letter guesses plus two random ones.

    Feedback is computed by the scalar rule (not the table), so a bug in the
    table's vectorised build would also show up here.
    """
    rng = random.Random(6)
    start = GameState.new(real_vocab)
    for answer in real_vocab.answers:
        state = start
        for guess in REPEATED_LETTER_GUESSES + rng.sample(real_vocab.guesses, 2):
            if guess not in real_vocab.guess_index:
                continue
            state = state.apply(guess, Feedback.from_code(compute_code(guess, answer)), real_table)
        assert answer in state.candidate_words, answer


@pytest.mark.parametrize("opening,answer", [("tares", "point"), ("slate", "mount"), ("crane", "hound")])
def test_recommendation_matches_exhaustive_search(real_vocab, real_table, opening, answer):
    state = GameState.new(real_vocab).apply(opening, Feedback.between(opening, answer), real_table)
    words = state.candidate_words
    assert 2 <= len(words) <= 150  # keeps the pure-Python oracle fast
    best_possible = max(entropy_reference(g, words) for g in real_vocab.guesses)
    chosen = EntropyStrategy(real_table).choose(state)
    assert entropy_reference(chosen, words) == pytest.approx(best_possible)
