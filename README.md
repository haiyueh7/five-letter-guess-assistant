# Five-Letter Guess Assistant

This is the SI 507 capstone. It solves five-letter word guessing puzzles: give it your guesses and their green, yellow and gray feedback, and it lists the answers that are still possible and recommends the next guess. It recommends guesses by expected information gain (entropy), backed by a precomputed feedback table, and solves every answer in its pool within six guesses. A simpler letter-frequency strategy is kept as a baseline for comparison.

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

The data files are already committed (about 1.1 MB):
- `data/raw/en_US.txt`: the SCOWL American English word list (allowed guesses)
- `data/raw/wordfreq_en_zipf.tsv`: how common each five-letter word is in modern English, exported from the [wordfreq](https://github.com/rspeer/wordfreq) package (decides the likely answers)
- `data/blocklist.txt`: profanity and slurs removed from the vocabulary

To download the word list again (with a hash check) and regenerate the frequency file:

```bash
pip install -r requirements-data.txt   # only needed for this step
python scripts/fetch_data.py
```

## Run the tests

```bash
pytest
```

There are 71 tests and they take about 15 seconds. Building the 5,156 × 2,581 and 5,156 × 5,156 feedback tables takes the first few seconds.

## Start the interface

**Streamlit app (recommended):**

```bash
streamlit run app.py
```

Then open http://localhost:8501. The app has four tabs:

| Tab | What it does |
|---|---|
| **Solve** | Enter each guess and its colours; see the remaining answers and the next guesses ranked by expected information. If no common word fits, it says so and searches all 5,156 allowed words instead. |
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

This takes about a minute and writes `data/timing_results.json`.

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
data/blocklist.txt  words removed during cleaning
```

## Data licences

- The word list is © Kevin Atkinson and SCOWL contributors and is used under the permissive licence in `data/raw/WORDLIST_COPYRIGHT.txt`.
- The frequencies come from wordfreq by Robyn Speer (code Apache-2.0, data CC BY-SA 4.0); `wordfreq_en_zipf.tsv` is a derived table under the same data licence.
