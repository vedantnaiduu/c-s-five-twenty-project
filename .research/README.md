# Research notes: Keep-or-Switch for a small local model (Dec 8-10, 2026)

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
  - A first probe suggests the model predicts concrete outputs better than its code computes them.
- Dec 10 experiments are running, pre-registered in `exploration_log.md` under "Dec 10 pre-registration":
  - cut-off-free rerun;
  - the fixed check;
  - a docstring-example gate;
  - answer-key selection.

  Benchmark-convention tricks were ruled out because we want to submit this as a paper.

## Files

| File | What it is |
|---|---|
| `exploration_log.md` | Chronological log of every design tried, with dev results and the pre-registrations |
| `reports/Breaking small model generation bottleneck.md` | Dec 9 research report: diagnosis, thesis, ranked experiments |
| `research_notes/Breaking small model generation bottleneck/` | Notes behind that report (our diagnosis plus four literature reviews) |
| `scraped_ideas.md`, `selection_methods.md`, `codex_selection_ideas.md`, `gemini_deep_research_selection.md` | Idea sources for choosing between candidate programs |
| `literature.md`, `repos.md`, `method_brief.md`, `*_hypotheses.md`, `review_*.md`, `gemini_deep_research.md` | Dec 8 background research and reviews |
| `egm/` | Structured review reports of the Dec 8 plan |

The pilot code and raw pilot data live in a local scratchpad and are not committed.
