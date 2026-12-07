"""Strategy correctness: entropy matches an exhaustive oracle and beats the baseline where it should."""

import random

import pytest

from guess_assistant.feedback import Feedback
from guess_assistant.game import GameState
from guess_assistant.simulate import benchmark, play
from guess_assistant.strategies import (
    EntropyStrategy,
    FrequencyStrategy,
    entropy_of_counts,
    entropy_reference,
    explain_guess,
    top_k,
    top_k_by_sorting,
)


def test_entropy_of_counts():
    assert entropy_of_counts([1, 1, 1, 1]) == pytest.approx(2.0)
    assert entropy_of_counts([4]) == 0.0
    assert entropy_of_counts([]) == 0.0
    assert entropy_of_counts([2, 2]) == pytest.approx(1.0)


def test_table_entropies_match_reference(real_vocab, real_table):
    state = GameState.new(real_vocab).apply("tares", Feedback.from_string("bybbb"), real_table)
    ent = EntropyStrategy(real_table).entropies(state)
    words = state.candidate_words
    for guess in random.Random(3).sample(real_vocab.guesses, 150):
        assert ent[real_vocab.guess_index[guess]] == pytest.approx(entropy_reference(guess, words))


def test_entropy_choice_matches_exhaustive_search_on_trap(trap_vocab, trap_table):
    state = GameState.new(trap_vocab)
    best = max(trap_vocab.guesses, key=lambda g: entropy_reference(g, state.candidate_words))
    chosen = EntropyStrategy(trap_table).choose(state)
    assert entropy_reference(chosen, state.candidate_words) == pytest.approx(
        entropy_reference(best, state.candidate_words)
    )


def test_entropy_looks_beyond_candidates_on_trap(trap_vocab, trap_table):
    """A broken entropy strategy that only scores candidates would guess e.g. 'batch' here.

    Seven answers differ only in the first letter. Any candidate splits them
    6 + 1 (0.59 bits); 'blimp' or 'chomp' split them into more groups.
    """
    state = GameState.new(trap_vocab)
    chosen = EntropyStrategy(trap_table).choose(state)
    assert chosen not in trap_vocab.answers
    assert entropy_reference(chosen, state.candidate_words) > entropy_reference("batch", state.candidate_words)


def test_entropy_needs_fewer_guesses_than_frequency_on_trap(trap_vocab, trap_table):
    ent = benchmark(trap_vocab.answers, EntropyStrategy(trap_table), trap_table)
    freq = benchmark(trap_vocab.answers, FrequencyStrategy(), trap_table)
    assert ent.worst < freq.worst
    assert ent.mean < freq.mean


def test_frequency_only_guesses_candidates(real_vocab, real_table):
    state = GameState.new(real_vocab).apply("slate", Feedback.from_string("bybbb"), real_table)
    scores = FrequencyStrategy().scores(state)
    assert set(scores) == set(state.candidate_words)


def test_single_candidate_is_guessed(real_vocab, real_table):
    state = GameState.new(real_vocab).apply("crane", Feedback.from_string("ggggg"), real_table)
    assert EntropyStrategy(real_table).choose(state) == "crane"
    assert FrequencyStrategy().choose(state) == "crane"


def test_strategies_are_deterministic(real_vocab, real_table):
    state = GameState.new(real_vocab)
    strat = EntropyStrategy(real_table)
    assert strat.rank(state, 5) == strat.rank(state, 5)


def test_top_k_heap_matches_full_sort():
    rng = random.Random(4)
    words = [f"w{i:04d}" for i in range(500)]
    scores = {w: float(rng.randint(0, 20)) for w in words}  # many ties
    candidates = set(rng.sample(words, 100))
    for k in (1, 5, 37, 500):
        assert top_k(scores, candidates, k) == top_k_by_sorting(scores, candidates, k)


def test_ties_prefer_candidates_then_alphabetical():
    scores = {"zebra": 1.0, "apple": 1.0, "mango": 1.0}
    ranked = top_k(scores, {"zebra"}, 3)
    assert [s.word for s in ranked] == ["zebra", "apple", "mango"]


def test_explain_guess_buckets_partition_candidates(real_vocab, real_table):
    state = GameState.new(real_vocab).apply("tares", Feedback.from_string("bbbbb"), real_table)
    buckets = explain_guess(state, "lying")
    words = [w for _, ws in buckets for w in ws]
    assert sorted(words) == state.candidate_words
    sizes = [len(ws) for _, ws in buckets]
    assert sizes == sorted(sizes, reverse=True)


def test_play_ends_with_answer_and_always_makes_progress(real_vocab, real_table):
    strat = EntropyStrategy(real_table)
    for answer in random.Random(5).sample(real_vocab.answers, 20):
        guesses = play(answer, strat, real_table)
        assert guesses[-1] == answer
        assert len(set(guesses)) == len(guesses)  # never repeats a guess


def test_entropy_beats_frequency_on_real_sample(real_vocab, real_table):
    answers = random.Random(507).sample(real_vocab.answers, 100)
    ent = benchmark(answers, EntropyStrategy(real_table), real_table)
    freq = benchmark(answers, FrequencyStrategy(), real_table)
    assert ent.mean < freq.mean
    assert ent.wins == len(answers)
