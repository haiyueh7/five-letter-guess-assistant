"""Streamlit interface for the five-letter word guessing assistant.

Run with:  streamlit run app.py

Four views:
1. Solve        - enter guesses and feedback, see remaining answers and ranked next guesses.
2. Explain      - see exactly how one guess would split the remaining answers.
3. Compare      - self-play benchmark of the frequency baseline vs. expected information.
4. Word data    - letter statistics and corpus frequencies of the vocabulary.
"""

from __future__ import annotations

import random
from collections import Counter

import pandas as pd
import streamlit as st

from guess_assistant.assistant import Analysis, Assistant, expanded_vocabulary
from guess_assistant.feedback import GRAY, GREEN, YELLOW, Feedback
from guess_assistant.game import GameState, InconsistentFeedbackError
from guess_assistant.patterns import PatternTable
from guess_assistant.simulate import benchmark
from guess_assistant.strategies import EntropyStrategy, FrequencyStrategy, entropy_of_counts, explain_guess
from guess_assistant.vocabulary import Vocabulary

st.set_page_config(page_title="Five-Letter Guess Assistant", page_icon="🔤", layout="wide")

COLOUR_NAMES = {"⬜": GRAY, "🟨": YELLOW, "🟩": GREEN}
TILE_CSS = {GREEN: "#6aaa64", YELLOW: "#c9b458", GRAY: "#787c7e"}


@st.cache_resource(show_spinner="Loading word list and building the feedback table...")
def load():
    vocab = Vocabulary.from_files()
    return vocab, PatternTable(vocab)


@st.cache_resource(show_spinner="No answer-pool word fits; building the table for all 5,189 words (a few seconds)...")
def load_expanded():
    full = expanded_vocabulary(vocab)
    return full, PatternTable(full)


vocab, table = load()
assistant = Assistant(vocab, table, expanded_loader=load_expanded)
STRATEGY_NAMES = {"Expected information (entropy)": "entropy", "Letter frequency (baseline)": "frequency"}
FALLBACK_NOTE = (
    "No word in the 1,698-word answer pool fits this feedback, so the answer is probably an uncommon word "
    "(for example, \"zilch\" never appears in the five novels). Now searching all 5,189 allowed words."
)

if "history" not in st.session_state:
    st.session_state.history = []  # list of (guess, feedback-string)


def parsed_history(extra=None):
    pairs = [(g, Feedback.from_string(fb)) for g, fb in st.session_state.history]
    return pairs + ([extra] if extra else [])


def current_analysis() -> Analysis:
    return assistant.analyse(parsed_history())


def tiles(word: str, fb: Feedback) -> str:
    cells = "".join(
        f'<span style="display:inline-block;width:2.2em;height:2.2em;line-height:2.2em;margin:2px;'
        f'text-align:center;font-weight:700;color:white;background:{TILE_CSS[c]};border-radius:4px">'
        f"{ch.upper()}</span>"
        for ch, c in zip(word, fb.colours)
    )
    return f"<div>{cells}</div>"


def candidates_frame(state: GameState) -> pd.DataFrame:
    rows = [(w, vocab.frequency(w)) for w in state.candidate_words]
    return pd.DataFrame(rows, columns=["word", "corpus count"]).sort_values("corpus count", ascending=False)


st.title("🔤 Five-Letter Guess Assistant")
st.caption(
    f"{len(vocab.guesses):,} allowed guesses from the SCOWL American English list · "
    f"{len(vocab.answers):,} plausible answers (words appearing at least {vocab.min_count}× in five Project Gutenberg novels)"
)

solve_tab, explain_tab, compare_tab, data_tab = st.tabs(["Solve", "Explain a guess", "Compare strategies", "Word data"])

# ---------------------------------------------------------------- Solve
with solve_tab:
    try:
        analysis = current_analysis()
    except InconsistentFeedbackError as exc:
        st.error(f"{exc}. Removed the last guess; please check the colours.")
        st.session_state.history.pop()
        analysis = current_analysis()
    state = analysis.state
    if analysis.expanded:
        st.info(FALLBACK_NOTE)

    left, right = st.columns([1, 1])
    with left:
        st.subheader("Your guesses")
        for guess, fb in st.session_state.history:
            st.markdown(tiles(guess, Feedback.from_string(fb)), unsafe_allow_html=True)
        if state.is_solved:
            st.success(f"Solved in {len(state.history)} guesses!")
        with st.form("add_guess", clear_on_submit=True):
            guess = st.text_input("Guess", max_chars=5, placeholder="e.g. tares").strip().lower()
            cols = st.columns(5)
            colours = [cols[i].selectbox(f"Letter {i + 1}", list(COLOUR_NAMES), key=f"c{i}") for i in range(5)]
            submitted = st.form_submit_button("Add guess")
        if submitted:
            if not vocab.is_guess(guess):
                st.warning(f"'{guess}' is not in the allowed guess list.")
            else:
                fb = Feedback(tuple(COLOUR_NAMES[c] for c in colours))
                try:
                    assistant.analyse(parsed_history((guess, fb)))
                    st.session_state.history.append((guess, fb.to_string()))
                    st.rerun()
                except InconsistentFeedbackError:
                    st.error("No allowed word matches that feedback, even outside the answer pool. Check the colours.")
        b1, b2 = st.columns(2)
        if b1.button("Undo last", disabled=not st.session_state.history):
            st.session_state.history.pop()
            st.rerun()
        if b2.button("New game"):
            st.session_state.history = []
            st.rerun()

    with right:
        st.subheader("What to guess next")
        name = st.radio("Strategy", list(STRATEGY_NAMES), horizontal=True)
        ranked = analysis.strategy(STRATEGY_NAMES[name]).rank(state, 10)
        unit = "bits" if "entropy" in name else "letter score"
        st.dataframe(
            pd.DataFrame(
                [(s.word, round(s.score, 3), "✓" if s.is_candidate else "") for s in ranked],
                columns=["guess", unit, "could be answer"],
            ),
            hide_index=True,
            width="stretch",
        )
        st.metric("Possible answers left", len(state))
        st.dataframe(candidates_frame(state).head(200), hide_index=True, width="stretch", height=260)

# ---------------------------------------------------------------- Explain
with explain_tab:
    st.write(
        "Pick any allowed word to see how it would split the answers that are still possible "
        "(using the guesses from the Solve tab). More, smaller groups = more information."
    )
    analysis = current_analysis()
    state = analysis.state
    if analysis.expanded:
        st.info(FALLBACK_NOTE)
    default = analysis.strategy("entropy").choose(state)
    word = st.text_input("Word to explain", value=default, max_chars=5).strip().lower()
    if not vocab.is_guess(word):
        st.warning("Not an allowed guess.")
    else:
        buckets = explain_guess(state, word)
        sizes = [len(ws) for _, ws in buckets]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Candidates", len(state))
        c2.metric("Feedback groups", len(buckets))
        c3.metric("Information", f"{entropy_of_counts(sizes):.2f} bits")
        c4.metric("Worst-case left", max(sizes))
        frame = pd.DataFrame(
            [(Feedback.from_code(code).to_emoji(), len(ws), ", ".join(ws[:12]) + (" …" if len(ws) > 12 else ""))
             for code, ws in buckets],
            columns=["feedback", "answers left", "which ones"],
        )
        st.bar_chart(frame.head(25).set_index("feedback")["answers left"])
        st.dataframe(frame, hide_index=True, width="stretch")

# ---------------------------------------------------------------- Compare
with compare_tab:
    st.write(
        "Each strategy plays the same randomly chosen hidden answers. "
        "The entropy strategy does far more work per turn; does it pay off in fewer guesses?"
    )
    c1, c2 = st.columns(2)
    n = c1.slider("Number of games", 20, len(vocab.answers), 200, step=20)
    seed = c2.number_input("Random seed", value=507, step=1)
    if st.button("Run comparison"):
        answers = random.Random(int(seed)).sample(vocab.answers, n)
        results = []
        with st.spinner("Playing games..."):
            for strat in (FrequencyStrategy(), EntropyStrategy(table)):
                results.append(benchmark(answers, strat, table))
        summary = pd.DataFrame(
            [(r.strategy, round(r.mean, 3), r.worst, f"{r.wins}/{n}", round(r.seconds, 2)) for r in results],
            columns=["strategy", "mean guesses", "worst game", "solved in ≤6", "seconds"],
        )
        st.dataframe(summary, hide_index=True, width="stretch")
        dist = pd.DataFrame({r.strategy: pd.Series(r.distribution) for r in results}).fillna(0).astype(int)
        dist.index.name = "guesses needed"
        st.bar_chart(dist.sort_index(), stack=False)
        diff = [a for a in answers if results[0].guesses_per_game[a] - results[1].guesses_per_game[a] >= 2]
        if diff:
            st.write("Answers where entropy saved two or more guesses: " + ", ".join(diff[:20]))

# ---------------------------------------------------------------- Word data
with data_tab:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Letters in answers")
        letters = Counter(ch for w in vocab.answers for ch in set(w))
        st.bar_chart(pd.Series({ch: letters[ch] / len(vocab.answers) for ch in "abcdefghijklmnopqrstuvwxyz"},
                               name="share of answers"))
        st.subheader("Letter by position")
        pos = pd.DataFrame(
            [[sum(1 for w in vocab.answers if w[i] == ch) for i in range(5)] for ch in "abcdefghijklmnopqrstuvwxyz"],
            index=list("abcdefghijklmnopqrstuvwxyz"), columns=[f"pos {i + 1}" for i in range(5)],
        )
        st.dataframe(pos, width="stretch", height=300)
    with c2:
        st.subheader("Look up a word")
        q = st.text_input("Word", value="crane", max_chars=5).strip().lower()
        if q:
            st.write(
                f"**{q}** — allowed guess: {'yes' if vocab.is_guess(q) else 'no'} · "
                f"answer pool: {'yes' if vocab.is_answer(q) else 'no'} · corpus count: {vocab.frequency(q)}"
            )
        st.subheader("Most common answers")
        st.dataframe(
            pd.DataFrame(sorted(((w, vocab.frequency(w)) for w in vocab.answers), key=lambda x: -x[1])[:50],
                         columns=["word", "corpus count"]),
            hide_index=True, width="stretch", height=300,
        )
