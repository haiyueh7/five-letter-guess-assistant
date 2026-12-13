"""The fallback to every allowed word when the answer pool is ruled out.

The motivating case is a real puzzle (December 11, 2026). After "tares" (all
gray) and "could" (C and L yellow), the answer pool still holds "flick" and
"lynch". After "flick" (L, I yellow, C green), the only allowed words left are
"milch" (Zipf 2.16) and "zilch" (Zipf 2.47), both below the pool threshold of
3.0, so the answer pool alone has no candidate.
"""

import random

import pytest

from guess_assistant.assistant import Assistant, expanded_vocabulary
from guess_assistant.feedback import Feedback, compute_code
from guess_assistant.game import InconsistentFeedbackError
from guess_assistant.patterns import PatternTable
from guess_assistant.vocabulary import Vocabulary


def fb(text):
    return Feedback.from_string(text)


REAL_GAME = [("tares", fb("bbbbb")), ("could", fb("ybbyb")), ("flick", fb("byygb"))]


@pytest.fixture(scope="module")
def assistant(real_vocab, real_table):
    return Assistant(real_vocab, real_table)


def test_real_game_falls_back_and_finds_the_answer(assistant):
    analysis = assistant.analyse(REAL_GAME)
    assert analysis.expanded
    assert analysis.state.candidate_words == ["milch", "zilch"]
    assert analysis.strategy().choose(analysis.state) in {"milch", "zilch"}


def test_fallback_candidates_are_exactly_the_consistent_allowed_words(assistant, real_vocab):
    expected = [w for w in real_vocab.guesses
                if all(compute_code(g, w) == f.code for g, f in REAL_GAME)]
    analysis = assistant.analyse(REAL_GAME)
    assert analysis.expanded
    assert analysis.state.candidate_words == expected == ["milch", "zilch"]


def test_pool_words_are_preferred_before_falling_back(assistant):
    """After two guesses the pool still fits, so the rarer filch/milch/zilch are not offered yet."""
    analysis = assistant.analyse(REAL_GAME[:2])
    assert not analysis.expanded
    assert analysis.state.candidate_words == ["flick", "lynch"]


def test_no_fallback_while_the_pool_still_fits(assistant, real_table):
    analysis = assistant.analyse([("tares", fb("bybbb"))])
    assert not analysis.expanded
    assert analysis.table is real_table
    assert len(analysis.state) == 74


def test_pool_answers_are_never_pushed_into_fallback(assistant, real_vocab):
    """For a real pool answer, correct feedback must never trigger the fallback."""
    rng = random.Random(8)
    for answer in rng.sample(real_vocab.answers, 100):
        history = [(g, Feedback.between(g, answer)) for g in rng.sample(real_vocab.guesses, 3)]
        analysis = assistant.analyse(history)
        assert not analysis.expanded
        assert answer in analysis.state.candidate_words


def test_impossible_feedback_still_raises(assistant):
    with pytest.raises(InconsistentFeedbackError):
        assistant.analyse([("crane", fb("ggggg")), ("slate", fb("ggggg"))])


def test_expanded_table_is_built_lazily_and_once():
    vocab = Vocabulary(["batch", "catch", "chomp", "zzzzz"], answers=["batch", "catch"])
    a = Assistant(vocab, PatternTable(vocab))
    a.analyse([("chomp", Feedback.between("chomp", "catch"))])  # a pool word fits: no fallback
    assert not a.expanded_built
    hidden = [("batch", Feedback.between("batch", "zzzzz"))]  # rules out both pool words
    first = a.analyse(hidden)
    assert first.expanded and a.expanded_built
    assert first.state.candidate_words == ["zzzzz"]
    table = a.expanded()[1]
    assert a.analyse(hidden).table is table  # reused, not rebuilt


def test_expanded_vocabulary_invariants(real_vocab):
    full = expanded_vocabulary(real_vocab)
    assert full.answers == full.guesses == real_vocab.guesses
    assert full.frequency("zilch") == real_vocab.frequency("zilch") == 2.47
    assert full.is_answer("zilch") and not real_vocab.is_answer("zilch")
