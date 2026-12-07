"""Shared fixtures: the real vocabulary and pattern table are built once per test session."""

import pytest

from guess_assistant.patterns import PatternTable
from guess_assistant.vocabulary import Vocabulary


@pytest.fixture(scope="session")
def real_vocab():
    return Vocabulary.from_files()


@pytest.fixture(scope="session")
def real_table(real_vocab):
    return PatternTable(real_vocab)


# A tiny hand-built vocabulary. Seven answers differ only in the first letter,
# the classic trap for a strategy that only guesses possible answers.
TRAP_ANSWERS = ["batch", "catch", "hatch", "latch", "match", "patch", "watch"]
TRAP_EXTRA_GUESSES = ["chomp", "blimp", "whelp", "crane"]


@pytest.fixture
def trap_vocab():
    return Vocabulary(TRAP_ANSWERS + TRAP_EXTRA_GUESSES, answers=TRAP_ANSWERS)


@pytest.fixture
def trap_table(trap_vocab):
    return PatternTable(trap_vocab)
