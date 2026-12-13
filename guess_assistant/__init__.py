"""Five-letter word guessing assistant.

Modules
-------
feedback    Feedback colouring rules (green / yellow / gray) and the Feedback class.
data        Loading and cleaning the word list, wordfreq frequencies and blocklist.
vocabulary  The Vocabulary class: allowed guesses, answer pool and word frequencies.
patterns    PatternTable: precomputed feedback codes for every (guess, answer) pair.
game        GameState: the set of answers still consistent with the feedback so far.
assistant   Assistant: replays feedback, falling back to every allowed word if needed.
strategies  Guess-selection strategies (letter frequency vs. expected information).
simulate    Self-play games and benchmarks comparing strategies.
cli         Command-line interface.
"""

__all__ = [
    "feedback",
    "data",
    "vocabulary",
    "patterns",
    "game",
    "assistant",
    "strategies",
    "simulate",
]
