"""Feedback rules for a five-letter guessing game.

Each position of a guess is coloured:

* GREEN  (2) - the letter is in the answer at this position.
* YELLOW (1) - the letter is in the answer elsewhere, and the answer still has
  an unmatched copy of it after greens and earlier yellows are assigned.
* GRAY   (0) - otherwise.

Repeated letters are the subtle case. Greens are assigned first; yellows are
then assigned left to right, each consuming one remaining copy of the letter.
So guessing ``eerie`` against ``serve`` gives one green ``e`` (position 1 is
"e" in both) and one yellow ``e`` only if ``serve`` has another unmatched "e".

A feedback pattern is also encoded as a single integer ``code`` in
``range(243)``: ``code = sum(colour[i] * 3**i)``. Codes let the strategies
bucket candidates with a dictionary or an array instead of comparing tuples.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Tuple

WORD_LENGTH = 5
GRAY, YELLOW, GREEN = 0, 1, 2
NUM_PATTERNS = 3 ** WORD_LENGTH  # 243
SOLVED_CODE = sum(GREEN * 3 ** i for i in range(WORD_LENGTH))  # 242

_CHAR_TO_COLOUR = {
    "g": GREEN, "2": GREEN,
    "y": YELLOW, "1": YELLOW,
    "b": GRAY, "x": GRAY, "-": GRAY, ".": GRAY, "0": GRAY,
}
_COLOUR_TO_CHAR = {GREEN: "g", YELLOW: "y", GRAY: "b"}
_COLOUR_TO_EMOJI = {GREEN: "🟩", YELLOW: "🟨", GRAY: "⬜"}


def compute_colours(guess: str, answer: str) -> Tuple[int, ...]:
    """Return the colour of each position when ``guess`` is played against ``answer``.

    Both words must be ``WORD_LENGTH`` lowercase letters. Runs in O(L) time for
    word length L.
    """
    if len(guess) != WORD_LENGTH or len(answer) != WORD_LENGTH:
        raise ValueError(f"words must have {WORD_LENGTH} letters: {guess!r}, {answer!r}")
    colours = [GRAY] * WORD_LENGTH
    unmatched = Counter()
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            colours[i] = GREEN
        else:
            unmatched[a] += 1
    for i, g in enumerate(guess):
        if colours[i] != GREEN and unmatched[g] > 0:
            colours[i] = YELLOW
            unmatched[g] -= 1
    return tuple(colours)


def colours_to_code(colours: Tuple[int, ...]) -> int:
    """Encode a colour tuple as an integer in ``range(NUM_PATTERNS)``."""
    return sum(c * 3 ** i for i, c in enumerate(colours))


def code_to_colours(code: int) -> Tuple[int, ...]:
    """Decode an integer pattern code back into a colour tuple."""
    if not 0 <= code < NUM_PATTERNS:
        raise ValueError(f"pattern code out of range: {code}")
    colours = []
    for _ in range(WORD_LENGTH):
        code, c = divmod(code, 3)
        colours.append(c)
    return tuple(colours)


def compute_code(guess: str, answer: str) -> int:
    """Return the integer pattern code for ``guess`` played against ``answer``."""
    return colours_to_code(compute_colours(guess, answer))


@dataclass(frozen=True)
class Feedback:
    """The colour pattern the game shows after one guess.

    Invariants:
        * ``len(colours) == WORD_LENGTH``.
        * every element of ``colours`` is GRAY (0), YELLOW (1) or GREEN (2).
        * ``code`` is ``colours_to_code(colours)`` and lies in ``range(243)``.
    Instances are immutable, so they can be used as dictionary keys.
    """

    colours: Tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.colours) != WORD_LENGTH:
            raise ValueError(f"feedback needs {WORD_LENGTH} colours, got {len(self.colours)}")
        if any(c not in (GRAY, YELLOW, GREEN) for c in self.colours):
            raise ValueError(f"invalid colour values: {self.colours}")

    @classmethod
    def from_string(cls, text: str) -> "Feedback":
        """Parse user input such as ``"gybbb"`` (g=green, y=yellow, b/x/-=gray)."""
        cleaned = text.strip().lower().replace(" ", "")
        try:
            return cls(tuple(_CHAR_TO_COLOUR[ch] for ch in cleaned))
        except KeyError as exc:
            raise ValueError(f"unknown feedback character {exc.args[0]!r} in {text!r}") from None

    @classmethod
    def from_code(cls, code: int) -> "Feedback":
        """Build a Feedback from its integer code."""
        return cls(code_to_colours(code))

    @classmethod
    def between(cls, guess: str, answer: str) -> "Feedback":
        """The feedback the game would show for ``guess`` if the answer were ``answer``."""
        return cls(compute_colours(guess, answer))

    @property
    def code(self) -> int:
        """Integer encoding of the pattern."""
        return colours_to_code(self.colours)

    @property
    def is_solved(self) -> bool:
        """True when every position is green."""
        return all(c == GREEN for c in self.colours)

    def to_string(self) -> str:
        """Render as the same letters ``from_string`` accepts, e.g. ``"gybbb"``."""
        return "".join(_COLOUR_TO_CHAR[c] for c in self.colours)

    def to_emoji(self) -> str:
        """Render as coloured squares for display."""
        return "".join(_COLOUR_TO_EMOJI[c] for c in self.colours)

    def __str__(self) -> str:  # pragma: no cover - display helper
        return self.to_string()
