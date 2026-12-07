"""Data loading, cleaning and the Vocabulary invariants."""

import re

import pytest

from guess_assistant import data
from guess_assistant.vocabulary import Vocabulary


def test_word_list_matches_data_contract():
    words = data.load_word_list()
    assert len(words) == 5189  # pinned release rel-2026.02.25
    assert words == sorted(set(words))
    assert all(re.fullmatch(r"[a-z]{5}", w) for w in words)
    assert "crane" in words
    assert "Paris" not in words  # capitalised proper nouns are dropped


def test_strip_boilerplate_keeps_only_body():
    text = "licence header gutenberg\n*** START OF THE BOOK ***\nthe body words\n*** END OF THE BOOK ***\nlicence footer"
    assert data.strip_gutenberg_boilerplate(text).strip() == "the body words"


def test_strip_boilerplate_requires_markers():
    with pytest.raises(ValueError):
        data.strip_gutenberg_boilerplate("no markers here")


def test_corpus_counts_exclude_licence_text():
    counts = data.load_corpus_counts()
    assert counts["holmes"] > 400
    # "gutenberg" appears dozens of times per file in the licence; in the bodies it should be rare.
    assert counts["gutenberg"] < 5


def test_vocabulary_invariants(real_vocab):
    v = real_vocab
    assert set(v.answers) <= set(v.guesses)
    assert v.answers == sorted(v.answers)
    assert all(v.frequency(w) >= v.min_count for w in v.answers)
    non_answers = set(v.guesses) - set(v.answers)
    assert all(v.frequency(w) < v.min_count for w in non_answers)
    assert all(v.guesses[v.guess_index[w]] == w for w in v.guesses[:50])
    assert len(v.answers) == 1698


def test_min_count_controls_answer_pool():
    counts = {"crane": 5, "slate": 1}
    v = Vocabulary(["crane", "slate", "zzzzz"], counts, min_count=2)
    assert v.answers == ["crane"]
    assert v.is_guess("zzzzz") and not v.is_answer("zzzzz")


@pytest.mark.parametrize("bad", ["Crane", "cran", "cranes", "cr4ne"])
def test_vocabulary_rejects_invalid_words(bad):
    with pytest.raises(ValueError):
        Vocabulary(["crane", bad], answers=["crane"])


def test_explicit_answers_must_be_guessable():
    with pytest.raises(ValueError):
        Vocabulary(["crane"], answers=["slate"])
