# Research notes: Keep-or-Switch for a small local model (Dec 8-13, 2026)

> **Final results are in [`keep-or-switch/README.md`](../keep-or-switch/README.md).** This folder is the working history. The numbers below are from practice tasks and are out of date as results.

Working notes from Vedant's design exploration. These are pilot findings on the dev split only (the first 173 tasks in the fixed hashed order). They are not report numbers; report numbers will come from `results/*.json` through `lab/report.py` after the held-out run.

## Where things stand (Dec 10)

- The revised plan is in `project-plan/reflexion_final_project_plan.html` / `.pdf`. It was frozen on Dec 9, before the Dec 10 experiments below.
- Dev pilot, 82 alarm tasks (alarm = the first answer fails its own test). Results:

  | Method | Passes | Correct answers broken |
  |---|---|---|
  | Keep the first answer | 49 | 0 |
  | Reflexion | 43 | 14 |
  | Keep-or-Switch v2 | 53 | 0 |

  Keep-or-Switch v2 works as follows. It samples 4 fresh solutions, and the most-agreed one is proposed. The model then predicts outputs from the task text alone, and the switch happens only if those predictions match the proposal.
- Dec 9 diagnosis (`research_notes/.../local_diagnosis.md`):
  - The check wrongly blocked good switches for three mechanical reasons:
    - replies were cut off at the token limit;
    - questions used odd fuzzed inputs;
    - values were compared as text, so `0` did not match `0.0`.
  - Of the 22 tasks where no fresh sample was right, only 6 are real misreadings. 11 are rules the task never states, and 5 need knowledge the model lacks.
  - A probe of 11 tasks asked the model what a failing input should return, with no code shown. Its majority answer was right on 7 of 11, including 2 tasks where every program it wrote was wrong.
  - Raising the token limit makes replies 2-4 minutes each (the model rambles), so the held-out run will cost 3-5x more time than the plan's estimate unless prompts ask for short answers.
- Dec 9 hybrid test (Keep-or-Switch, else Reflexion's rewrite through the same check):
  - On the 42 dev tasks not used to design it, it tied Keep-or-Switch at 27, with 1 fix gained and 1 correct answer broken.
  - On the first 40 it scored 29, against 26 for Keep-or-Switch. That split inspired the idea, so the 29 is not evidence.
  - On the first 40, Reflexion's 4 fixes and Keep-or-Switch's 2 fixes are different tasks.
- Dec 10 experiments (pre-registered; full table and verdicts in `exploration_log.md`, "Dec 10 results"). On the 45 tasks used to judge:
  - keep 25, Reflexion 24 (8 broken), Keep-or-Switch 30 (0 broken).
  - e1, the "fixed" check, scored 28. It **failed**: its short prompt sometimes reached no majority, which blocked 2 good switches.
  - e2, which adds a check against the docstring examples, scored 29. It **passed** its own bar (+1 over e1), but is still below Keep-or-Switch.
  - e3, answer-key selection, scored 30 with 1 broken. It **failed** (needed 0 broken). It is the only method that fixed tasks where every fresh sample was wrong, but a same-model answer key also outvoted a correct first answer.
  - Conclusion: Keep-or-Switch (Dec 9 rule) with the cut-off fix stays the method. Nothing was tuned on these results.

## Files

| File | What it is |
|---|---|
| `exploration_log.md` | Chronological log of every design tried, with dev results and the pre-registrations |
| `reports/Breaking small model generation bottleneck.md` | Dec 9 research report: diagnosis, thesis, ranked experiments |
| `research_notes/Breaking small model generation bottleneck/` | Notes behind that report (our diagnosis plus four literature reviews) |
| `reports/Keep or Switch novelty check.md`, `research_notes/Keep or Switch novelty check/` | Dec 12 check of what is new, and the closest published work |
| `scraped_ideas.md`, `selection_methods.md`, `codex_selection_ideas.md`, `gemini_deep_research_selection.md` | Idea sources for choosing between candidate programs |
| `literature.md`, `repos.md`, `method_brief.md`, `*_hypotheses.md`, `review_*.md`, `gemini_deep_research.md` | Dec 8 background research and reviews |
| `egm/` | Structured review reports of the Dec 8 plan |
| `pilot_code/` | The pilot experiment code (`README.md` maps each file to a result) |
| `pilot_code/KNOWN_ISSUES.md` | What the pilot experiments were doing wrong, and what was fixed |

Raw pilot data (model outputs, caches, logs) is not committed. The held-out run's data is in `keep-or-switch/heldout_run/`.
