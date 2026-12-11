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

**What I still needed to do myself (at the end of that session):**
- Read every module so that I can explain it in the video. The SPEC's "wills" example (10 guesses vs 5) and the falsification test are what I plan to demonstrate.
- Review SPEC.md against the code once more before final submission.

## December 8, 2026: Check-in PDF update (Claude Code, Claude Opus 5.5)

**What I asked:**
- Find the check-in PDF after I reorganized my course folder.
- Explain what the PDF says and whether the check-in needs an AI log.
- Translate the requirements and explain the grade targets.

**What I kept, changed, and why:**
- The model found a newer copy of the requirements (`capstone_what_to_submit.pdf`) in which the confirmation sentence had changed. I had it rebuild the PDF with the new sentence, so my submission quotes the current instructions exactly.
- No project code changed in this session.
- I asked which rubric category was weakest. The model said Complexity and Scale, because the complexity budget was only measured by a script, not checked by any test.

## December 11, 2026: Final-submission pass (Claude Code, Claude Opus 5.5)

**What I asked:** Finish everything needed for the final submission.

**What the model produced:**
- `tests/test_performance.py`, with three tests:
  - **Deterministic test.** It makes the per-pair feedback rule raise an error, then checks that filtering and entropy scoring with the table still return the right answer: 39 candidates after "tares", with "clown" as the recommendation.
  - **Opening budget.** One opening turn must take under 2 s.
  - **Speed ratio.** The table path must be at least 10× faster than pure Python.
- A video outline.

**What I kept, changed, and why:**
- **Timing limits.** I kept them loose on purpose: 2 s and 10×, against a measured 0.07 s and about 600×. The graders run the tests on their own machines, and a timing test that fails on a slow laptop would cost more than it proves.
- **The deterministic test.** This is the stronger evidence, because it does not depend on the machine.
- **Mutation checks.**
  - We checked that the deterministic test really fails when `GameState.apply` ignores the table (1 failure).
  - We re-ran the earlier three injected bugs against the larger suite. The "entropy only scores candidates" bug now fails 8 tests instead of 7, because the new test expects the non-candidate "clown". SPEC.md section 5 was corrected to match.
- **Docs.** SPEC.md section 3 now says which tests enforce the complexity budget, and the README test count was updated from 55 to 58. The model re-checked SPEC.md's numbers against the code and the timing output. I still have to read it myself before submitting, as the instructions ask.
