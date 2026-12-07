# AI Usage Log

One entry per session in which I used an LLM.

## October 16, 2026: Pre-proposal ideas, data checks, translation, PDF export (OpenAI Codex)

**What I asked:**
- Explain the capstone requirements and draft three project ideas from my interests: guessing games, birdwatching, and puzzles in mystery novels.
- Strengthen each idea's DS&A comparison.
- Check that each data source could actually be reached.
- Translate the draft and export it as PDF.

**What I kept, changed, and why:**
- I picked the three domains and dropped an earlier music/film idea because it didn't match my interests.
- The model downloaded samples of each source and wrote small feasibility scripts. These found 5,189 five-letter words in the SCOWL list, a decodable Gutenberg novel, and eBird samples. The eBird API refused a request without a key (HTTP 403).
- I kept those results as evidence. I also kept the cautious wording that bird recommendations would be historical, not "current".
- The full history of this session is in the pre-proposal folder's own log.

## December 7, 2026: Choosing the direction and building the first full version (Claude Code, Claude Opus 5.5)

**What I asked:**
- Read the final project spec, the proposal and check-in instructions, and the final deliverables document.
- Tell me what was missing before starting.
- Propose a direction for me to confirm.
- After I confirmed (Wordle-style assistant, public GitHub repo, target grade A), build the project and prepare the check-in.

**What the model produced:**
- A Python package with modules for feedback rules, data loading, Vocabulary, PatternTable, GameState, both strategies, and self-play.
- A 55-test pytest suite, a CLI, a Streamlit app with four tabs, a timing script, and drafts of SPEC.md and README.md.

**What I kept and why:**
- The model argued that the birdwatching idea depended on an eBird API key that had already been refused, and that the cipher idea's two methods are both O(n). That left little room for a meaningful DS&A comparison, so I agreed to the guessing assistant.
- I kept the core design: entropy over all guesses compared with a letter-frequency baseline, plus a precomputed feedback table. The timing data shows the table is what makes entropy usable. One turn drops from about 41 s to about 68 ms.
- I kept the second data source, the Gutenberg word counts. It turns a bare word list into a realistic answer pool (1,698 of 5,189 words) and gives meaningful data integration.

**What was changed during the session, and why:**
- **Test bug.** The first test run failed because a test sampled 200 words having at most three distinct letters, and there were fewer than 200 of those. The filter was changed to any word with a repeated letter.
- **Dependency.** The app first used a pandas colour gradient, which needs matplotlib. It was removed so that `requirements.txt` stays small and installs reliably.
- **App polish.** The colour pickers were too narrow to show "Green" or "Yellow", so they now use emoji squares. The deprecated Streamlit `use_container_width` argument was replaced with `width="stretch"`.
- **Checking the tests.** I didn't take the test suite on trust. The model injected three plausible bugs into the code and confirmed the tests catch each one:
  - the "yellow if the letter appears anywhere" duplicate-letter bug: 10 tests fail
  - entropy that only scores candidates: 7 tests fail
  - a broken tie-break: 3 tests fail

  The code was then restored and all 55 tests pass. This result is recorded in SPEC.md section 5.
- **Checking SPEC claims.** Before keeping the example words in SPEC.md ("abbot", "thine", "email", "peter"), we checked their status in the loaded vocabulary.

**What I still need to do myself:**
- Read every module so that I can explain it in the video. The SPEC's "wills" example (10 guesses vs 5) and the falsification test are what I plan to demonstrate.
- Review SPEC.md against the code once more before final submission.
