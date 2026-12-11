"""Assistant: replays a game's feedback, falling back to every allowed word when needed.

The answer pool (words seen at least twice in the Gutenberg corpus) is a
proxy. A real puzzle's answer can be a word the pool leaves out, such as
"zilch", which never appears in the five novels. Then the feedback rules out
every pool word, and a pool-only assistant can do nothing but report an error.

The Assistant first replays the history against the answer pool. If no pool
word survives, it replays the same history against the *expanded* pool, which
is all 5,189 allowed guesses, every one treated as a possible answer. Only if
that is also empty is the feedback really impossible.

The expanded PatternTable is 5,189 x 5,189 (about 27 MB) and takes a few
seconds to build. It is built lazily, the first time a fallback is needed,
and then reused.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional, Sequence, Tuple

from .feedback import Feedback
from .game import GameState, InconsistentFeedbackError
from .patterns import PatternTable
from .strategies import EntropyStrategy, FrequencyStrategy, Strategy
from .vocabulary import Vocabulary

History = Sequence[Tuple[str, Feedback]]


@dataclass(frozen=True)
class Analysis:
    """The result of replaying one history.

    Invariants:
        * ``state.history`` equals the replayed history.
        * ``expanded`` is False exactly when some answer-pool word is consistent
          with the history; then ``state.vocab`` is the primary vocabulary.
        * when ``expanded`` is True, ``state.vocab`` is the expanded vocabulary
          (answers == every allowed guess) and ``table`` is its PatternTable.
    """

    state: GameState
    table: PatternTable
    expanded: bool

    def strategy(self, name: str = "entropy") -> Strategy:
        """A strategy that scores against the pool this analysis used."""
        return EntropyStrategy(self.table) if name == "entropy" else FrequencyStrategy()


def expanded_vocabulary(vocab: Vocabulary) -> Vocabulary:
    """Same guesses and counts as ``vocab``, but every allowed guess may be the answer."""
    return Vocabulary(vocab.guesses, vocab.counts, min_count=0, answers=vocab.guesses)


class Assistant:
    """Replays feedback against the answer pool, with a fallback to every allowed word.

    Invariants:
        * the primary vocabulary and table are fixed at construction.
        * the expanded vocabulary and table are built at most once, and only
          when a history rules out the whole answer pool.
    """

    def __init__(
        self,
        vocab: Vocabulary,
        table: PatternTable,
        expanded_loader: Optional[Callable[[], Tuple[Vocabulary, PatternTable]]] = None,
    ) -> None:
        """``expanded_loader`` lets a caller (e.g. Streamlit) supply a cached expanded table."""
        self.vocab = vocab
        self.table = table
        self._loader = expanded_loader
        self._expanded: Optional[Tuple[Vocabulary, PatternTable]] = None

    @property
    def expanded_built(self) -> bool:
        """True once the expanded table has been built or loaded."""
        return self._expanded is not None

    def expanded(self) -> Tuple[Vocabulary, PatternTable]:
        """The expanded vocabulary and its PatternTable, built on first use."""
        if self._expanded is None:
            if self._loader is not None:
                self._expanded = self._loader()
            else:
                full = expanded_vocabulary(self.vocab)
                self._expanded = (full, PatternTable(full))
        return self._expanded

    @staticmethod
    def _replay(vocab: Vocabulary, table: PatternTable, history: History) -> GameState:
        state = GameState.new(vocab)
        for guess, feedback in history:
            state = state.apply(guess, feedback, table)
        return state

    def analyse(self, history: History) -> Analysis:
        """Replay ``history``; fall back to every allowed word if the answer pool is ruled out.

        Raises InconsistentFeedbackError only when no allowed word at all fits
        the feedback, which means the colours were entered wrongly.
        """
        try:
            return Analysis(self._replay(self.vocab, self.table, history), self.table, expanded=False)
        except InconsistentFeedbackError:
            full_vocab, full_table = self.expanded()
            try:
                state = self._replay(full_vocab, full_table, history)
            except InconsistentFeedbackError:
                raise InconsistentFeedbackError(
                    "no allowed word matches this feedback, even outside the answer pool"
                ) from None
            return Analysis(state, full_table, expanded=True)
