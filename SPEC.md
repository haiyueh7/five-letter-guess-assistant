# SPEC: Five-Letter Guess Assistant

## 1. What the system claims to do

**Purpose.** This tool helps a player solve a five-letter word guessing game. After each guess the game colours every letter green (right letter, right place), yellow (in the word, wrong place) or gray (not in the word). The assistant uses those colours to work out which answers are still possible, and it recommends the next guess that is expected to narrow them down the most.

**Inputs.**
- The user's guesses so far, each with its five colours (`g`/`y`/`b` on the command line, colour pickers in the app).
- Fixed local data (section 2): a word list, which gives the allowed guesses; a word-frequency table from the wordfreq project, which decides which words are likely answers; and a blocklist of profanity and slurs.

**Outputs.**
- The answers still consistent with every piece of feedback, most common words first.
- A ranked list of next guesses by expected information (bits). Each comes with a flag saying whether the guess could itself be the answer. The letter-frequency baseline is used only in the comparison benchmark and the CLI's `--strategy frequency` option.
- For any one guess, a breakdown of how it would split the remaining answers into feedback groups.
- A self-play benchmark comparing the two strategies over the same hidden answers.
- Vocabulary statistics: letter shares, letter-by-position counts, and word lookup.
- A notice whenever the feedback has ruled out the whole answer pool and the assistant has widened its search to every allowed word (see "Fallback" below).

**What it guarantees.**
- The filter never removes an answer that matches all the feedback, and it never keeps one that does not.
- If no pool word fits the feedback but some allowed word does, the assistant does not stop. It repeats the same filter over all 5,156 allowed words, and the candidates are then exactly the allowed words consistent with the feedback. It reports an error only when no allowed word fits at all, which means the colours were entered wrongly.
- The entropy strategy returns a guess with the maximum one-step expected information over all 5,156 allowed guesses. Ties are broken deterministically.
- The entropy strategy solves every answer in the pool within 6 guesses, the limit of the game (measured: worst case 5, section 3). This is the reason it is the strategy the assistant recommends.

**What it does not guarantee.**
- It is not optimal over a whole game. Entropy maximisation is greedy and looks one step ahead, so a different guess might occasionally finish sooner.
- The answer pool is a proxy: the words that are common in modern English (wordfreq Zipf frequency ≥ 3.0, about once per million words). It is not any official game's answer list. A real answer can be rarer than that, such as "zilch" (Zipf 2.47). The fallback still finds such answers, but only once the feedback has ruled out every pool word. Until then the assistant keeps steering toward pool words, so an out-of-pool answer can take extra guesses.
- A word missing from the SCOWL list itself can never be found. It cannot even be typed as a guess.
- After the fallback, all 5,156 words count as equally likely, including obscure ones ("milch"). The ranking does not prefer familiar words.
- Every candidate is treated as equally likely. Frequency only decides pool membership and sorts the display.
- The blocklist is hand-curated and judgement-based (section 2). It may miss an offensive word or remove one a puzzle could use; a blocked word cannot be guessed or found.

## 2. Data contract

### Source A: SCOWL / English Speller Database, American English word list
- **Where:** `https://raw.githubusercontent.com/en-wl/wordlist-diff/rel-2026.02.25/en_US.txt`, pinned release rel-2026.02.25, SHA-256 `4ff7e0b6…db04`. Stored at `data/raw/en_US.txt`. The licence is in `data/raw/WORDLIST_COPYRIGHT.txt`. Re-download with `scripts/fetch_data.py`, which checks the hash.
- **Format assumed:** UTF-8 text, one word per line, 109,902 lines.
- **Fields used:** the word itself.
- **Cleaning:** strip whitespace and keep only lines matching `^[a-z]{5}$`. This drops capitalised proper nouns ("Paris"), possessives and contractions (anything with an apostrophe), accented words, and every other length. Duplicates are removed and the result is sorted.
- **Result:** **5,189 words** (5,156 allowed guesses after the blocklist below). `test_word_list_matches_data_contract` pins this count, so a changed source fails loudly.
- **Assumption:** the list contains every word a user might reasonably type. Words outside it are rejected as guesses.

### Source B: wordfreq word frequencies
- **Where:** the `wordfreq` Python package, version 3.1.1 (Robyn Speer; code Apache-2.0, data CC BY-SA 4.0). It combines word counts from Wikipedia, film and TV subtitles (OpenSubtitles, SUBTLEX), news, books (Google Books), web text, Twitter and Reddit. `scripts/fetch_data.py` calls `zipf_frequency(word, "en")` for each of the 5,189 words of source A and writes `data/raw/wordfreq_en_zipf.tsv`. That file is committed, so the app and tests never import wordfreq. Only regenerating it needs `pip install -r requirements-data.txt`.
- **Format assumed:** UTF-8 TSV, `#` comment lines, then a `word<TAB>zipf` header, then one row per word with the value to two decimals.
- **Fields used:** both columns. Zipf = log₁₀(occurrences per billion words): 3.0 means once per million words; "there" is 6.3, "crane" 3.9, "zilch" 2.5, "abaft" 1.8.
- **Validation:** `load_zipf` raises an error on a missing header, a malformed row, a duplicate word, or a value outside [0, 8]. A test checks that the file covers exactly the words of source A. Words wordfreq has never seen get 0.
- **Use:** a word enters the **answer pool** when its Zipf frequency is at least `min_zipf = 3.0`, the usual boundary between low- and high-frequency words. That gives **2,581 answers.** Words that are allowed but not in the pool (such as "abaft") can still be guessed. They just aren't expected to be the hidden word.
- **Why not novels:** an earlier version counted words in five Project Gutenberg novels. That pool (1,698 words) over-represented archaic words ("thine") and missed modern ones ("email"), and lowercasing made the name "Peter" count as the word "peter". wordfreq reflects present-day usage across many genres. A raw web count (Norvig's Google n-gram list) was also tried and rejected: spam pages make some vulgar words more frequent than "crane".
- **Assumption:** how often a word is used is a reasonable proxy for whether a puzzle setter would choose it. None of this affects the correctness guarantees in section 1.

### Cleaning step: blocklist
- **Where:** `data/blocklist.txt`, 33 words, hand-curated from the five-letter words of source A.
- **Rule:** a word is listed when its main use is profanity, crude sexual slang, or a slur. Words with a common ordinary meaning are kept even if they have a vulgar sense ("balls", "screw"), as are anatomical terms.
- **Use:** blocked words are removed before anything else, so they can be neither guessed nor recommended. **5,189 − 33 = 5,156 allowed guesses.**
- **Validation:** each entry must be a five-letter word, and a test checks that every entry really occurs in source A, so a typo cannot silently block nothing.

## 3. DS&A decision

### Choice
Choose the next guess by **expected information gain (entropy)**:
- For every allowed guess g, bucket the C remaining candidates by the feedback g would produce. The buckets are a histogram over the 243 possible patterns.
- Score g by the Shannon entropy of that histogram.
- Search all G = 5,156 guesses, including words that cannot be the answer.

The feedback for every (guess, answer) pair is **precomputed once** into a `PatternTable`. This is a G × A `uint8` matrix (5,156 × 2,581 ≈ 13 MB), built row by row with NumPy. Each turn, the scorer slices the candidate columns and builds all G histograms with a single `bincount`.

### Fallback when the answer pool is ruled out
Real case (a puzzle played on December 11, 2026):
- After `tares` ⬜⬜⬜⬜⬜ and `could` 🟨⬜⬜🟨⬜, the pool candidates are flick and lynch. After `flick` ⬜🟨🟨🟩⬜, no pool word fits. The allowed words that do fit are milch (Zipf 2.16) and zilch (Zipf 2.47), both below the pool threshold.
- `Assistant.analyse` (`guess_assistant/assistant.py`) first replays the history against the pool. When that comes up empty, it replays the same history against an *expanded* vocabulary, where every allowed guess is a possible answer, using a second PatternTable of size 5,156 × 5,156 (≈ 27 MB).
- That table is built lazily, only the first time a fallback is needed (about 1 s), and then reused. The candidates are then milch and zilch.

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
| Frequency | 9 (lost) | arose → units → licks → films → bills → gills → hills → pills → wills |
| Entropy | 5 | tares → plonk → gumbo → awash → wills |

Entropy guesses words like "plonk" that cannot be the answer, because they split the `_ills` family apart. The same trap catches the baseline on -ears, -ases, -alls, -atch, -ives and -oods words.

Over **all 2,581 answers** (`python scripts/timing.py`, `data/timing_results.json`):

| Strategy | Opening | Mean guesses | Worst | Solved in ≤ 6 |
|---|---|---:|---:|---:|
| Frequency (alternative) | arose | 3.834 | 10 | 2,533 / 2,581 (48 failures) |
| **Entropy (chosen)** | tares | **3.474** | **5** | **2,581 / 2,581** |

The average improves by about 0.36 guesses. The deciding difference is in the tail: the game allows six guesses, the baseline loses 48 games, and entropy loses none, never needing more than five.

### Time complexity
G = allowed guesses (5,156), A = answers (2,581), C = current candidates, L = 5.

| Operation | Chosen: entropy + PatternTable | Alternative: frequency |
|---|---|---|
| Startup | build table O(G·A·L), vectorised: **under 1 s** (expanded table O(G²·L), about 1 s, only on fallback) | none |
| Score one turn | O(G·C) lookups + O(G·243) entropy sums | O(C·L) |
| Filter after feedback | O(C): compare one table row slice | O(C·L) with the scalar rule (same filter, no table) |
| Pick top k | O(G log k) with a size-k heap (`heapq`) | O(C log k) |
| Memory | O(G·A) ≈ 13 MB, plus O(G·C) per turn (27 MB more after a fallback) | O(C) |

### Why the table is needed at this scale (measured, Apple arm64, Python 3.9)

| Candidates C | Frequency | Entropy with table | Entropy without table (pure-Python dict buckets) |
|---:|---:|---:|---:|
| 50 | 0.12 ms | 11.1 ms | ≈ 1.3 s |
| 200 | 0.45 ms | 16.5 ms | ≈ 4.8 s |
| 800 | 1.8 ms | 36.1 ms | ≈ 32 s |
| 2,581 (opening) | 5.6 ms | 89.0 ms | ≈ 60 s |

The opening move has to evaluate 5,156 × 2,581 ≈ 13.3 million feedback patterns. Computing them on demand in Python takes about a minute per turn, which is unusable in an interactive app and turns a full benchmark into days. The table brings a turn down to under 100 ms, so the app responds immediately and the full 2,581-game benchmark finishes in under a minute (about 50 s on the same machine).

The frequency baseline is still about 15× faster per turn. For small candidate sets (C ≤ 50) both feel instant, so there the choice comes down to guess quality, not speed.

The no-table column is estimated from 100 guesses and scaled up. Building the table with the scalar rule in pure Python would take about 60 s, compared with about 0.5 s using NumPy.

NumPy computes each answer's letter counts once and then subtracts the greens for each guess. An earlier version recounted the letters for every guess and took 2.6 s. That version would have needed well over 10 s for the expanded table, too slow for the fallback.

**The budget is also enforced by tests** (`tests/test_performance.py`):
- With a table, filtering and entropy scoring must never call the per-pair rule. The test makes that rule raise an error and checks that the table path still produces the right answer.
- One opening turn must finish in under 2 s.
- The table path must be at least 10× faster than the pure-Python alternative.

The margins are wide on purpose, so a slower grading machine still passes.

## 4. Falsification line

**If, for any answer in the pool, filtering on the feedback a guess produces against that answer removes the answer from the candidates, or the recommended guess has lower expected information than an exhaustive search over all 5,156 guesses finds, the system does not meet its spec.**

`tests/test_falsification.py` checks this directly:
- It runs all 2,581 answers through repeated-letter guesses and random guesses, with feedback computed by the scalar rule rather than the table.
- It compares the recommended guess against a pure-Python exhaustive entropy search at three mid-game states.

## 5. How the tests discriminate
Each of these plausible bugs was injected deliberately, and the suite catches every one:

| Injected bug | Failing tests |
|---|---|
| "Yellow if the letter appears anywhere in the answer" (the classic duplicate-letter bug) | 11 |
| Entropy that only scores candidate words | 6 |
| Heap tie-break that ignores "could be the answer" | 3 |
| `GameState.apply` ignores the table and always uses the per-pair rule | 1 (`test_table_paths_never_use_the_scalar_rule`) |
| Table build forgets to subtract greens from the remaining-letter counts | 7 |
| Assistant never falls back (re-raises the pool error) | 3 (in `test_assistant_fallback.py`) |
| Assistant always uses the expanded pool | 4 (in `test_assistant_fallback.py`) |
