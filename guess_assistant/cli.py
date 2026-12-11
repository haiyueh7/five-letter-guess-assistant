"""Command-line interface.

Examples (from the repository root):

    python -m guess_assistant.cli stats
    python -m guess_assistant.cli suggest --history tares:bybbb
    python -m guess_assistant.cli explain lying --history tares:bybbb
    python -m guess_assistant.cli benchmark --n 200
    python -m guess_assistant.cli solve           # interactive helper

History is a comma-separated list of ``guess:feedback`` pairs, where feedback
uses g (green), y (yellow) and b (gray).
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from collections import Counter
from typing import List, Tuple

from .assistant import Analysis, Assistant
from .feedback import Feedback
from .game import GameState, InconsistentFeedbackError
from .patterns import PatternTable
from .simulate import benchmark
from .strategies import EntropyStrategy, FrequencyStrategy, explain_guess
from .vocabulary import Vocabulary


def parse_history(text: str) -> List[Tuple[str, Feedback]]:
    """Parse ``"tares:bybbb,lying:bbgbb"`` into (guess, Feedback) pairs."""
    pairs = []
    for item in filter(None, (part.strip() for part in text.split(","))):
        guess, _, fb = item.partition(":")
        if not fb:
            raise ValueError(f"expected guess:feedback, got {item!r}")
        pairs.append((guess.strip().lower(), Feedback.from_string(fb)))
    return pairs


def load() -> Tuple[Vocabulary, PatternTable]:
    """Load the vocabulary and build the pattern table, printing what was read."""
    start = time.perf_counter()
    vocab = Vocabulary.from_files()
    table = PatternTable(vocab)
    print(
        f"Loaded {len(vocab.guesses):,} allowed guesses and {len(vocab.answers):,} answers "
        f"({time.perf_counter() - start:.1f}s)",
        file=sys.stderr,
    )
    return vocab, table


FALLBACK_NOTE = ("note: no word in the 1,698-word answer pool fits this feedback, so the answer is probably "
                 "an uncommon word; searching all 5,189 allowed words instead.")


def analyse(vocab: Vocabulary, table: PatternTable, history: str) -> Analysis:
    """Replay a history string, falling back to every allowed word if the answer pool is ruled out."""
    analysis = Assistant(vocab, table).analyse(parse_history(history))
    if analysis.expanded:
        print(FALLBACK_NOTE)
    return analysis


def print_candidates(state: GameState, limit: int = 30) -> None:
    words = sorted(state.candidate_words, key=lambda w: -state.vocab.frequency(w))
    shown = ", ".join(words[:limit]) + (" ..." if len(words) > limit else "")
    print(f"{len(words)} possible answers (most common first): {shown}")


def cmd_stats(args, vocab, table) -> None:
    print(f"Allowed guesses : {len(vocab.guesses):,}")
    print(f"Answer pool     : {len(vocab.answers):,} (corpus count >= {vocab.min_count})")
    letters = Counter(ch for w in vocab.answers for ch in set(w))
    print("Letters by share of answers containing them:")
    for ch, n in letters.most_common(args.top):
        print(f"  {ch}  {n / len(vocab.answers):6.1%}  {'#' * int(40 * n / len(vocab.answers))}")
    common = sorted(vocab.answers, key=lambda w: -vocab.frequency(w))[: args.top]
    print("Most frequent answers in the corpus: " + ", ".join(f"{w}({vocab.frequency(w)})" for w in common))


def cmd_suggest(args, vocab, table) -> None:
    analysis = analyse(vocab, table, args.history)
    state = analysis.state
    print_candidates(state)
    strategy = analysis.strategy(args.strategy)
    unit = "bits" if args.strategy == "entropy" else "letter score"
    print(f"Top {args.k} guesses by {strategy.name} ({unit}):")
    for rank, s in enumerate(strategy.rank(state, args.k), 1):
        mark = "*" if s.is_candidate else " "
        print(f"  {rank:2d}. {s.word} {mark} {s.score:8.3f}")
    print("  (* = could be the answer)")


def cmd_explain(args, vocab, table) -> None:
    state = analyse(vocab, table, args.history).state
    guess = args.word.lower()
    if not vocab.is_guess(guess):
        raise ValueError(f"{guess!r} is not an allowed guess")
    buckets = explain_guess(state, guess)
    from .strategies import entropy_of_counts

    bits = entropy_of_counts(len(ws) for _, ws in buckets)
    print(f"'{guess}' splits {len(state)} candidates into {len(buckets)} feedback groups ({bits:.3f} bits).")
    print(f"Largest group: {len(buckets[0][1])} words. Expected remaining: "
          f"{sum(len(ws) ** 2 for _, ws in buckets) / len(state):.1f}")
    for code, words in buckets[: args.groups]:
        sample = ", ".join(words[:8]) + (" ..." if len(words) > 8 else "")
        print(f"  {Feedback.from_code(code).to_emoji()}  {len(words):4d}  {sample}")


def cmd_benchmark(args, vocab, table) -> None:
    answers = random.Random(args.seed).sample(vocab.answers, min(args.n, len(vocab.answers)))
    print(f"Playing {len(answers)} answers (seed {args.seed}) with each strategy...")
    for strategy in (FrequencyStrategy(), EntropyStrategy(table)):
        r = benchmark(answers, strategy, table)
        dist = " ".join(f"{k}:{r.distribution[k]}" for k in sorted(r.distribution))
        print(f"  {r.strategy:9s} mean {r.mean:.3f}  worst {r.worst}  solved<=6 {r.wins}/{len(answers)}"
              f"  time {r.seconds:.1f}s  [{dist}]")


def cmd_solve(args, vocab, table) -> None:
    assistant = Assistant(vocab, table)
    history: List[Tuple[str, Feedback]] = []
    analysis = assistant.analyse(history)
    print("Enter feedback as g/y/b (e.g. gybbb). Type 'q' to quit.")
    while True:
        state = analysis.state
        suggestion = analysis.strategy(args.strategy).choose(state)
        print(f"\nSuggested guess: {suggestion.upper()}   ({len(state)} candidates left)")
        guess = input("Your guess [enter = suggestion]: ").strip().lower() or suggestion
        if guess == "q":
            return
        text = input("Feedback: ").strip()
        if text == "q":
            return
        try:
            if not vocab.is_guess(guess):
                raise ValueError(f"{guess!r} is not an allowed guess")
            new = assistant.analyse(history + [(guess, Feedback.from_string(text))])
        except (ValueError, InconsistentFeedbackError) as exc:
            print(f"  ! {exc}")
            continue
        if new.expanded and not analysis.expanded:
            print(FALLBACK_NOTE)
        analysis, state = new, new.state
        history.append((guess, Feedback.from_string(text)))
        if state.is_solved:
            print(f"Solved in {len(state.history)} guesses.")
            return
        print_candidates(state, 15)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="guess_assistant", description="Five-letter word guessing assistant")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("stats", help="summary statistics of the vocabulary")
    p.add_argument("--top", type=int, default=10)
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("suggest", help="rank next guesses given the feedback so far")
    p.add_argument("--history", default="", help="e.g. tares:bybbb,lying:bbgbb")
    p.add_argument("--strategy", choices=["entropy", "frequency"], default="entropy")
    p.add_argument("-k", type=int, default=10)
    p.set_defaults(func=cmd_suggest)

    p = sub.add_parser("explain", help="show how one guess would split the candidates")
    p.add_argument("word")
    p.add_argument("--history", default="")
    p.add_argument("--groups", type=int, default=12)
    p.set_defaults(func=cmd_explain)

    p = sub.add_parser("benchmark", help="compare strategies by self-play")
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--seed", type=int, default=507)
    p.set_defaults(func=cmd_benchmark)

    p = sub.add_parser("solve", help="interactive solving helper")
    p.add_argument("--strategy", choices=["entropy", "frequency"], default="entropy")
    p.set_defaults(func=cmd_solve)

    args = parser.parse_args(argv)
    vocab, table = load()
    try:
        args.func(args, vocab, table)
    except (ValueError, InconsistentFeedbackError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
