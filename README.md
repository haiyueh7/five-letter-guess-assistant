# Five-Letter Guess Assistant

This is the SI 507 capstone. It solves five-letter word guessing puzzles: give it your guesses and their green, yellow and gray feedback, and it lists the answers that are still possible and recommends the next guess. It compares two ways of choosing that guess: a letter-frequency baseline, and expected information gain (entropy) backed by a precomputed feedback table.

See [SPEC.md](SPEC.md) for the system contract and [AI_LOG.md](AI_LOG.md) for the build log.

## Install

You need Python 3.9 or newer.

```bash
git clone https://github.com/haiyueh7/five-letter-guess-assistant.git
cd five-letter-guess-assistant
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Data

The data files are already committed in `data/raw/` (about 4.7 MB):
- the SCOWL American English word list
- five public-domain Project Gutenberg novels

To download them again from the original sources and check their hashes:

```bash
python scripts/fetch_data.py
```

## Run the tests

```bash
pytest
```

There are 65 tests and they take about 20 seconds. Building the 5,189 × 1,698 and 5,189 × 5,189 feedback tables takes the first few seconds.

## Start the interface

**Streamlit app (recommended):**

```bash
streamlit run app.py
```

Then open http://localhost:8501. The app has four tabs:

| Tab | What it does |
|---|---|
| **Solve** | Enter each guess and its colours; see the remaining answers and the ranked next guesses (entropy or baseline). If no common word fits, it says so and searches all 5,189 allowed words instead. |
| **Explain a guess** | See how any word would split the remaining answers into feedback groups. |
| **Compare strategies** | Self-play benchmark of both strategies on the same hidden answers. |
| **Word data** | Letter statistics, letter-by-position counts, and word lookup. |

**Command line:**

```bash
python -m guess_assistant.cli stats
python -m guess_assistant.cli suggest --history tares:bybbb
python -m guess_assistant.cli explain lying --history tares:bybbb
python -m guess_assistant.cli benchmark --n 200
python -m guess_assistant.cli solve
```

Feedback letters: `g` = green, `y` = yellow, `b` = gray.

## Reproduce the timing numbers in SPEC.md

```bash
python scripts/timing.py
```

This takes about 2 minutes and writes `data/timing_results.json`.

## Layout

```
guess_assistant/
  feedback.py    colouring rule and the Feedback class
  data.py        loading and cleaning the raw files
  vocabulary.py  Vocabulary: allowed guesses, answer pool, frequencies
  patterns.py    PatternTable: precomputed feedback codes
  assistant.py   Assistant: replays feedback, falls back to all allowed words
  game.py        GameState: the candidate filter
  strategies.py  FrequencyStrategy, EntropyStrategy, top-k heap
  simulate.py    self-play and benchmarks
  cli.py         command-line interface
app.py           Streamlit interface
tests/           pytest suite
scripts/         data download and timing scripts
data/raw/        source data
```

## Data licences

- The word list is © Kevin Atkinson and SCOWL contributors and is used under the permissive licence in `data/raw/WORDLIST_COPYRIGHT.txt`.
- The novels are public domain in the USA, distributed by Project Gutenberg. Their licence headers are kept in each file.
