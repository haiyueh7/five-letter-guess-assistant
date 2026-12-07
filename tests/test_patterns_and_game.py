"""PatternTable agrees with the scalar rule; GameState filtering keeps exactly the consistent answers."""

import random

import numpy as np
import pytest

from guess_assistant.feedback import Feedback, compute_code
from guess_assistant.game import GameState, InconsistentFeedbackError
from guess_assistant.patterns import PatternTable


def test_table_equals_scalar_rule_on_small_vocab(trap_vocab, trap_table):
    assert np.array_equal(trap_table.matrix, PatternTable.build_python(trap_vocab))


def test_table_equals_scalar_rule_on_real_sample(real_vocab, real_table):
    rng = random.Random(1)
    repeated = [w for w in real_vocab.guesses if len(set(w)) < 5]  # any repeated letter, e.g. "geese"
    guesses = rng.sample(real_vocab.guesses, 300) + rng.sample(repeated, 200)
    for guess in guesses:
        for answer in rng.sample(real_vocab.answers, 40):
            assert real_table.code(guess, answer) == compute_code(guess, answer), (guess, answer)


def test_table_is_read_only(real_table):
    with pytest.raises(ValueError):
        real_table.matrix[0, 0] = 0


def test_filter_never_removes_the_true_answer(real_vocab, real_table):
    rng = random.Random(2)
    for answer in rng.sample(real_vocab.answers, 300):
        state = GameState.new(real_vocab)
        for guess in rng.sample(real_vocab.guesses, 3):
            state = state.apply(guess, Feedback.between(guess, answer), real_table)
            assert answer in state.candidate_words


def test_filter_keeps_only_consistent_candidates(real_vocab, real_table):
    state = GameState.new(real_vocab)
    history = [("geese", "those"), ("tares", "those")]
    for guess, answer in history:
        state = state.apply(guess, Feedback.between(guess, answer), real_table)
    # Every survivor is consistent with all feedback...
    for word in state.candidate_words:
        for guess, answer in history:
            assert compute_code(guess, word) == compute_code(guess, answer)
    # ...and every consistent answer survived.
    consistent = [w for w in real_vocab.answers
                  if all(compute_code(g, w) == compute_code(g, a) for g, a in history)]
    assert state.candidate_words == consistent


def test_filter_with_and_without_table_agree(real_vocab, real_table):
    state = GameState.new(real_vocab)
    fb = Feedback.between("slate", "point")
    assert state.apply("slate", fb, real_table).candidate_words == state.apply("slate", fb).candidate_words


def test_apply_does_not_mutate_previous_state(real_vocab, real_table):
    start = GameState.new(real_vocab)
    after = start.apply("crane", Feedback.from_string("bbbbb"), real_table)
    assert len(start) == len(real_vocab.answers)
    assert len(after) < len(start)
    assert start.history == () and len(after.history) == 1


def test_inconsistent_feedback_raises(real_vocab, real_table):
    state = GameState.new(real_vocab).apply("crane", Feedback.from_string("ggggg"), real_table)
    assert state.is_solved and state.candidate_words == ["crane"]
    with pytest.raises(InconsistentFeedbackError):
        state.apply("slate", Feedback.from_string("ggggg"), real_table)


def test_unknown_guess_rejected(real_vocab):
    with pytest.raises(ValueError):
        GameState.new(real_vocab).apply("qqqqq", Feedback.from_string("bbbbb"))
