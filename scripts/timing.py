"""Measure the costs and benefits quoted in SPEC.md.

Run from the repository root (takes about 2 minutes):

    python scripts/timing.py

Prints a Markdown summary and writes ``data/timing_results.json``.
Timings depend on the machine; the ratios are what SPEC.md relies on.
"""

from __future__ import annotations

import json
import platform
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from guess_assistant.feedback import compute_code  # noqa: E402
from guess_assistant.game import GameState  # noqa: E402
from guess_assistant.patterns import PatternTable  # noqa: E402
from guess_assistant.simulate import benchmark  # noqa: E402
from guess_assistant.strategies import EntropyStrategy, FrequencyStrategy, entropy_reference  # noqa: E402
from guess_assistant.vocabulary import Vocabulary  # noqa: E402


def timed(fn, repeat=1):
    best = float("inf")
    result = None
    for _ in range(repeat):
        start = time.perf_counter()
        result = fn()
        best = min(best, time.perf_counter() - start)
    return best, result


def subset_state(vocab, candidates):
    return GameState(vocab, np.array(sorted(candidates)), ())


def main() -> None:
    out = {"machine": f"{platform.machine()} / Python {platform.python_version()}"}
    vocab = Vocabulary.from_files()
    G, A = len(vocab.guesses), len(vocab.answers)
    out["G"], out["A"] = G, A

    # 1. Building the pattern table: NumPy vs. the scalar rule in pure Python.
    t_np, table = timed(lambda: PatternTable(vocab))
    # Pure Python: time the scalar rule over `sample` guesses x all answers, then scale to G.
    sample = 200
    guesses_sample = vocab.guesses[:sample]
    t_py_rows, _ = timed(lambda: [[compute_code(g, a) for a in vocab.answers] for g in guesses_sample])
    out["table_numpy_s"] = round(t_np, 2)
    out["table_python_s_estimated"] = round(t_py_rows * G / sample, 1)

    # 2. Cost of one turn at different candidate-set sizes.
    ent, freq = EntropyStrategy(table), FrequencyStrategy()
    rng = random.Random(0)
    rows = []
    for c in (50, 200, 800, A):
        state = subset_state(vocab, rng.sample(range(A), c))
        t_f, _ = timed(lambda: freq.choose(state), repeat=3)
        t_e, _ = timed(lambda: ent.choose(state), repeat=3)
        # Entropy without the table: pure-Python dict buckets for every guess.
        # Timed on a slice of guesses and scaled up, because the full run takes minutes.
        words = state.candidate_words
        slice_n = 100
        t_slice, _ = timed(lambda: [entropy_reference(g, words) for g in vocab.guesses[:slice_n]])
        rows.append({
            "candidates": c,
            "frequency_ms": round(t_f * 1000, 2),
            "entropy_table_ms": round(t_e * 1000, 1),
            "entropy_python_s_estimated": round(t_slice * G / slice_n, 2),
        })
    out["per_turn"] = rows

    # 3. Outcome: play every answer in the pool with both strategies.
    results = {}
    for strat in (freq, ent):
        r = benchmark(vocab.answers, strat, table)
        results[strat.name] = {
            "mean_guesses": round(r.mean, 4),
            "worst": r.worst,
            "solved_within_6": r.wins,
            "games": len(vocab.answers),
            "seconds": round(r.seconds, 1),
            "distribution": {str(k): v for k, v in sorted(r.distribution.items())},
            "opening": strat.choose(GameState.new(vocab)),
        }
    out["full_benchmark"] = results

    (ROOT / "data" / "timing_results.json").write_text(json.dumps(out, indent=2))

    print(f"Machine: {out['machine']}   G = {G} guesses, A = {A} answers\n")
    print(f"Pattern table build: NumPy {out['table_numpy_s']} s; pure Python (estimated) {out['table_python_s_estimated']} s\n")
    print("| candidates C | frequency (ms) | entropy + table (ms) | entropy, no table (s, est.) |")
    print("|---:|---:|---:|---:|")
    for r in rows:
        print(f"| {r['candidates']} | {r['frequency_ms']} | {r['entropy_table_ms']} | {r['entropy_python_s_estimated']} |")
    print("\n| strategy | opening | mean guesses | worst | solved in <= 6 | time for all games (s) |")
    print("|---|---|---:|---:|---:|---:|")
    for name, r in results.items():
        print(f"| {name} | {r['opening']} | {r['mean_guesses']} | {r['worst']} | {r['solved_within_6']}/{r['games']} | {r['seconds']} |")
    print("\nDistributions:", {k: v["distribution"] for k, v in results.items()})


if __name__ == "__main__":
    main()
