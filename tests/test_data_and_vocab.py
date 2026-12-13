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


def test_zipf_table_covers_every_word_with_valid_values():
    words = data.load_word_list()
    zipf = data.load_zipf()
    assert set(zipf) == set(words)
    assert all(0.0 <= v <= data.MAX_ZIPF for v in zipf.values())
    # Spot checks against wordfreq 3.1.1: everyday words are common, archaic ones rare.
    assert zipf["there"] > 6 > zipf["crane"] > 3 > zipf["zilch"] > 2 > zipf["abaft"]


def test_blocklist_is_removed_from_vocabulary(real_vocab):
    blocked = data.load_blocklist()
    assert len(blocked) == 33
    assert blocked <= set(data.load_word_list())  # every entry really occurs in the source
    assert not blocked & set(real_vocab.guesses)
    assert len(real_vocab.guesses) == 5189 - len(blocked)
    for kept in ("balls", "screw", "penis"):  # ordinary or anatomical meanings stay
        assert real_vocab.is_guess(kept)


@pytest.mark.parametrize(
    "content",
    [
        "aback\t2.99\n",                        # missing header
        "word\tzipf\naback\n",                  # missing value
        "word\tzipf\naback\t9.50\n",            # out of range
        "word\tzipf\naback\t2.99\naback\t3.0\n",  # duplicate
        "word\tzipf\nAback\t2.99\n",            # not a lowercase five-letter word
    ],
)
def test_load_zipf_rejects_malformed_files(tmp_path, content):
    path = tmp_path / "zipf.tsv"
    path.write_text("# comment\n" + content)
    with pytest.raises(ValueError):
        data.load_zipf(path)


def test_load_blocklist_rejects_bad_entries(tmp_path):
    path = tmp_path / "block.txt"
    path.write_text("# comment\nwhore\nnot a word\n")
    with pytest.raises(ValueError):
        data.load_blocklist(path)


def test_vocabulary_invariants(real_vocab):
    v = real_vocab
    assert set(v.answers) <= set(v.guesses)
    assert v.answers == sorted(v.answers)
    assert all(v.frequency(w) >= v.min_zipf for w in v.answers)
    non_answers = set(v.guesses) - set(v.answers)
    assert all(v.frequency(w) < v.min_zipf for w in non_answers)
    assert all(v.guesses[v.guess_index[w]] == w for w in v.guesses[:50])
    assert len(v.answers) == 2581


def test_min_zipf_controls_answer_pool():
    zipf = {"crane": 3.9, "slate": 2.1}
    v = Vocabulary(["crane", "slate", "zzzzz"], zipf, min_zipf=3.0)
    assert v.answers == ["crane"]
    assert v.is_guess("zzzzz") and not v.is_answer("zzzzz")
    assert v.frequency("zzzzz") == 0.0


@pytest.mark.parametrize("bad", ["Crane", "cran", "cranes", "cr4ne"])
def test_vocabulary_rejects_invalid_words(bad):
    with pytest.raises(ValueError):
        Vocabulary(["crane", bad], answers=["crane"])


def test_explicit_answers_must_be_guessable():
    with pytest.raises(ValueError):
        Vocabulary(["crane"], answers=["slate"])
