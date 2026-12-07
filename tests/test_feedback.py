"""The feedback rule, especially repeated letters."""

import pytest

from guess_assistant.feedback import (
    GRAY,
    GREEN,
    NUM_PATTERNS,
    SOLVED_CODE,
    YELLOW,
    Feedback,
    code_to_colours,
    colours_to_code,
    compute_colours,
)

G, Y, B = GREEN, YELLOW, GRAY

# Hand-checked cases. The repeated-letter ones are where buggy rules differ.
KNOWN_CASES = [
    ("crane", "crane", (G, G, G, G, G)),
    ("crane", "moist", (B, B, B, B, B)),
    ("eerie", "serve", (B, G, G, B, G)),   # extra 'e's are gray: serve's e's are both green-matched
    ("speed", "abide", (B, B, Y, B, Y)),   # only ONE of the two e's can be yellow
    ("geese", "those", (B, B, B, G, G)),   # 'e' is in the answer, yet the first two are gray
    ("llama", "hello", (Y, Y, B, B, B)),   # two l's in both words: both yellow
    ("abbey", "babes", (Y, Y, G, G, B)),
    ("lolly", "level", (G, B, Y, B, B)),   # answer has two l's: one green, one yellow, third gray
]


@pytest.mark.parametrize("guess,answer,expected", KNOWN_CASES)
def test_known_cases(guess, answer, expected):
    assert compute_colours(guess, answer) == expected


def naive_colours(guess, answer):
    """A plausible broken rule: yellow whenever the letter appears anywhere in the answer."""
    return tuple(G if g == a else (Y if g in answer else B) for g, a in zip(guess, answer))


def test_known_cases_reject_the_naive_rule():
    """Our cases must be strong enough to catch the common duplicate-letter bug."""
    failures = [c for c in KNOWN_CASES if naive_colours(c[0], c[1]) != c[2]]
    assert len(failures) >= 3


def test_feedback_is_not_symmetric():
    assert compute_colours("speed", "abide") != compute_colours("abide", "speed")


def test_code_round_trip_for_all_patterns():
    codes = set()
    for code in range(NUM_PATTERNS):
        colours = code_to_colours(code)
        assert colours_to_code(colours) == code
        codes.add(colours)
    assert len(codes) == NUM_PATTERNS
    assert SOLVED_CODE == colours_to_code((G,) * 5)


def test_feedback_parsing_and_rendering():
    fb = Feedback.from_string("G y-b X")
    assert fb.colours == (G, Y, B, B, B)
    assert fb.to_string() == "gybbb"
    assert Feedback.from_string(fb.to_string()) == fb
    assert Feedback.from_code(fb.code) == fb
    assert Feedback.from_string("ggggg").is_solved
    assert not fb.is_solved


@pytest.mark.parametrize("bad", ["gyb", "gybbbb", "gyzbb", ""])
def test_feedback_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        Feedback.from_string(bad)


def test_feedback_rejects_bad_colour_values():
    with pytest.raises(ValueError):
        Feedback((0, 1, 2, 3, 0))


def test_compute_rejects_wrong_length():
    with pytest.raises(ValueError):
        compute_colours("cat", "crane")
