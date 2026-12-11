# SPEC: Five-Letter Guess Assistant

## 1. What the system claims to do

**Purpose.** This tool helps a player solve a five-letter word guessing game. After each guess the game colours every letter green (right letter, right place), yellow (in the word, wrong place) or gray (not in the word). The assistant uses those colours to work out which answers are still possible, and it recommends the next guess that is expected to narrow them down the most.

**Inputs.**
- The user's guesses so far, each with its five colours (`g`/`y`/`b` on the command line, colour pickers in the app).
- Two fixed local data sources (section 2): a word list, which gives the allowed guesses, and a novel corpus, which decides which words are plausible answers.

**Outputs.**
- The answers still consistent with every piece of feedback, most common words first.
- A ranked list of next guesses. Each comes with its score (bits of expected information, or a letter-frequency score for the baseline) and a flag saying whether the guess could itself be the answer.
- For any one guess, a breakdown of how it would split the remaining answers into feedback groups.
- A self-play benchmark comparing the two strategies over the same hidden answers.
- Vocabulary statistics: letter shares, letter-by-position counts, and word lookup.
- A notice whenever the feedback has ruled out the whole answer pool and the assistant has widened its search to every allowed word (see "Fallback" below).

**What it guarantees.**
- The filter never removes an answer that matches all the feedback, and it never keeps one that does not.
- If no pool word fits the feedback but some allowed word does, the assistant does not stop. It repeats the same filter over all 5,189 allowed words, and the candidates are then exactly the allowed words consistent with the feedback. It reports an error only when no allowed word fits at all, which means the colours were entered wrongly.
- The entropy strategy returns a guess with the maximum one-step expected information over all 5,189 allowed guesses. Ties are broken deterministically.
- The entropy strategy solves every answer in the pool within 6 guesses (measured: worst case 6, section 3).

**What it does not guarantee.**
- It is not optimal over a whole game. Entropy maximisation is greedy and looks one step ahead, so a different guess might occasionally finish sooner.
- The answer pool is a proxy built from 19th-century novels. It is not any official game's answer list. Modern words such as "zilch" never appear in the corpus. The fallback still finds such answers, but only once the feedback has ruled out every pool word. Until then the assistant keeps steering toward pool words, so an out-of-pool answer can take extra guesses.
- A word missing from the SCOWL list itself can never be found. It cannot even be typed as a guess.
- After the fallback, all 5,189 words count as equally likely, including obscure ones ("milch") and some vulgar entries in the SCOWL list. The ranking does not prefer familiar words.
- Every candidate is treated as equally likely. Corpus frequency is only used to sort the display.

## 2. Data contract

### Source A: SCOWL / English Speller Database, American English word list
- **Where:** `https://raw.githubusercontent.com/en-wl/wordlist-diff/rel-2026.02.25/en_US.txt`, pinned release rel-2026.02.25, SHA-256 `4ff7e0b6…db04`. Stored at `data/raw/en_US.txt`. The licence is in `data/raw/WORDLIST_COPYRIGHT.txt`. Re-download with `scripts/fetch_data.py`, which checks the hash.
- **Format assumed:** UTF-8 text, one word per line, 109,902 lines.
- **Fields used:** the word itself.
- **Cleaning:** strip whitespace and keep only lines matching `^[a-z]{5}$`. This drops capitalised proper nouns ("Paris"), possessives and contractions (anything with an apostrophe), accented words, and every other length. Duplicates are removed and the result is sorted.
- **Result:** **5,189 allowed guesses.** `test_word_list_matches_data_contract` pins this count, so a changed source fails loudly.
- **Assumption:** the list contains every word a user might reasonably type. Words outside it are rejected as guesses.

### Source B: Project Gutenberg novels (word frequency)
- **Where:** five public-domain books, downloaded from `https://www.gutenberg.org/cache/epub/<id>/pg<id>.txt` and stored as `data/raw/pg<id>.txt`:
  - 1661, *The Adventures of Sherlock Holmes*
  - 1342, *Pride and Prejudice*
  - 2701, *Moby Dick*
  - 84, *Frankenstein*
  - 98, *A Tale of Two Cities*
- **Format assumed:** UTF-8 (BOM allowed). Each file contains the markers `*** START OF` and `*** END OF`. If a marker is missing, loading raises an error instead of silently counting licence text.
- **Fields used:** the book body only.
- **Cleaning:** cut each file to the text between the markers, lowercase it, and take runs of ASCII letters as tokens. Counts are summed across all five books. A test checks that licence text is excluded: "gutenberg" occurs fewer than 5 times in the bodies.
- **Use:** a word from source A enters the **answer pool** when its corpus count is at least `min_count = 2`. That gives **1,698 answers.** Words that are allowed but not in the pool (such as "abbes") can still be guessed. They just aren't expected to be the hidden word.
- **Assumptions and known distortions:**
  - Because tokens are lowercased, the name "Peter" counts toward the word "peter".
  - Archaic words common in these novels ("thine") are over-represented, and modern words ("email") are missing.
  - None of this affects the correctness guarantees in section 1. It only affects which words are treated as plausible answers.

## 3. DS&A decision

### Choice
Choose the next guess by **expected information gain (entropy)**:
- For every allowed guess g, bucket the C remaining candidates by the feedback g would produce. The buckets are a histogram over the 243 possible patterns.
- Score g by the Shannon entropy of that histogram.
- Search all G = 5,189 guesses, including words that cannot be the answer.

The feedback for every (guess, answer) pair is **precomputed once** into a `PatternTable`. This is a G × A `uint8` matrix (5,189 × 1,698 ≈ 8.8 MB), built row by row with NumPy. Each turn, the scorer slices the candidate columns and builds all G histograms with a single `bincount`.

### Fallback when the answer pool is ruled out
Real case (a puzzle played on December 11, 2026):
- After `tares` ⬜⬜⬜⬜⬜ and `could` 🟨⬜⬜🟨⬜, no pool word fits. The allowed words that do fit are filch, flick, lynch, milch and zilch, and none of them appears in the novels.
- `Assistant.analyse` (`guess_assistant/assistant.py`) first replays the history against the pool. When that comes up empty, it replays the same history against an *expanded* vocabulary, where every allowed guess is a possible answer, using a second PatternTable of size 5,189 × 5,189 (≈ 27 MB).
- That table is built lazily, only the first time a fallback is needed (about 1.9 s), and then reused.
- After `flick` ⬜🟨🟨🟩⬜, the candidates are milch and zilch.

The entropy strategy, the filter and the falsification guarantees are unchanged. They simply run on the expanded table. `tests/test_assistant_fallback.py` pins this real game.

### Alternative considered
**Letter-frequency scoring**, the straightforward approach:
- For each letter, count how many candidates contain it.
- Score each *candidate* by the sum of those counts over its distinct letters, and guess the best one.

### Why it matters: correctness of outcome, not just speed
The baseline only rewards common letters, and it only guesses words that could still be the answer. When many candidates share four letters, it ends up trying them one at a time.

Measured on answer **"wills"**:

| Strategy | Guesses | Sequence |
|---|---:|---|
| Frequency | 10 | stare → coils → bills → fills → gills → hills → kills → mills → pills → wills |
| Entropy | 5 | tares → plonk → bedim → fight → wills |

Entropy guesses words like "plonk" that cannot be the answer, because they split the `_ills` family apart. The same trap catches the baseline on -atch, -ight, -ines, -ound and -ales words.

Over **all 1,698 answers** (`python scripts/timing.py`, `data/timing_results.json`):

| Strategy | Opening | Mean guesses | Worst | Solved in ≤ 6 |
|---|---|---:|---:|---:|
| Frequency (alternative) | stare | 3.522 | 10 | 1,684 / 1,698 (14 failures) |
| **Entropy (chosen)** | tares | **3.329** | **6** | **1,698 / 1,698** |

The average improves by only about 0.19 guesses. The real difference is in the tail: the baseline loses 14 games and entropy loses none.

### Time complexity
G = allowed guesses (5,189), A = answers (1,698), C = current candidates, L = 5.

| Operation | Chosen: entropy + PatternTable | Alternative: frequency |
|---|---|---|
| Startup | build table O(G·A·L), vectorised: **under 1 s** (expanded table O(G²·L), about 1.9 s, only on fallback) | none |
| Score one turn | O(G·C) lookups + O(G·243) entropy sums | O(C·L) |
| Filter after feedback | O(C): compare one table row slice | O(C·L) with the scalar rule (same filter, no table) |
| Pick top k | O(G log k) with a size-k heap (`heapq`) | O(C log k) |
| Memory | O(G·A) ≈ 8.8 MB, plus O(G·C) per turn (27 MB more after a fallback) | O(C) |

### Why the table is needed at this scale (measured, Apple arm64, Python 3.9)

| Candidates C | Frequency | Entropy with table | Entropy without table (pure-Python dict buckets) |
|---:|---:|---:|---:|
| 50 | 0.12 ms | 16.0 ms | ≈ 1.3 s |
| 200 | 0.45 ms | 15.7 ms | ≈ 4.9 s |
| 800 | 1.8 ms | 36.1 ms | ≈ 22 s |
| 1,698 (opening) | 3.8 ms | 62.1 ms | ≈ 42 s |

The opening move has to evaluate 5,189 × 1,698 ≈ 8.8 million feedback patterns. Computing them on demand in Python takes about 42 s per turn, which is unusable in an interactive app and turns a full benchmark into hours. The table brings a turn down to under 70 ms, so the app responds immediately and the full 1,698-game benchmark finishes in under a minute (30–60 s on the same machine, depending on load).

The frequency baseline is still about 20× faster per turn. For small candidate sets (C ≤ 50) both feel instant, so there the choice comes down to guess quality, not speed.

The no-table column is estimated from 100 guesses and scaled up. Building the table with the scalar rule in pure Python would take about 40 s, compared with 0.4–0.9 s using NumPy.

NumPy computes each answer's letter counts once and then subtracts the greens for each guess. An earlier version recounted the letters for every guess and took 2.6 s. That version would have needed about 15 s for the expanded table, too slow for the fallback.

**The budget is also enforced by tests** (`tests/test_performance.py`):
- With a table, filtering and entropy scoring must never call the per-pair rule. The test makes that rule raise an error and checks that the table path still produces the right answer.
- One opening turn must finish in under 2 s.
- The table path must be at least 10× faster than the pure-Python alternative.

The margins are wide on purpose, so a slower grading machine still passes.

## 4. Falsification line

**If, for any answer in the pool, filtering on the feedback a guess produces against that answer removes the answer from the candidates, or the recommended guess has lower expected information than an exhaustive search over all 5,189 guesses finds, the system does not meet its spec.**

`tests/test_falsification.py` checks this directly:
- It runs all 1,698 answers through repeated-letter guesses and random guesses, with feedback computed by the scalar rule rather than the table.
- It compares the recommended guess against a pure-Python exhaustive entropy search at three mid-game states.

## 5. How the tests discriminate
Each of these plausible bugs was injected deliberately, and the suite catches every one:

| Injected bug | Failing tests |
|---|---|
| "Yellow if the letter appears anywhere in the answer" (the classic duplicate-letter bug) | 11 |
| Entropy that only scores candidate words | 8 |
| Heap tie-break that ignores "could be the answer" | 4 |
| `GameState.apply` ignores the table and always uses the per-pair rule | 1 (`test_table_paths_never_use_the_scalar_rule`) |
| Table build forgets to subtract greens from the remaining-letter counts | 7 |
| Assistant never falls back (re-raises the pool error) | 3 (in `test_assistant_fallback.py`) |
| Assistant always uses the expanded pool | 3 (in `test_assistant_fallback.py`) |
