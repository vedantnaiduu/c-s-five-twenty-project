# The Karpathy loop for this project

Paste this into Claude Code from the repo root. Everything before the final step is verified by the loop, not by a person.

<goal>
Finish the CS 520 Reflexion replication and extension end to end as a graph of small, checked units:
RP1 and RP2 (replicate), E1 (agent messages), E2a-c (Test Checker), E3 (robustness), then the final report.
The team approves only the final step: merging to main and submitting. The plan on main is the scope. See VISION.md.
</goal>

<method>
Use the Karpathy loop on every unit: make one change, measure it against a fixed check, keep it if it passes, revert it if it doesn't. Log every attempt in loop/attempts.jsonl, including rejected ones.
</method>

<step_1_check_first>
The pass condition for the whole task is `.venv/bin/python -m loop.check`, exit 0. It evaluates tests, pinned inputs, replication regression values, the design freeze, run coverage, byte-identical analysis, and report number tracing.
"Looks good" and "I'm confident" never count as passing.
Scientific rule: the check measures whether the work was done correctly, never whether the result is favorable. A failing Test Checker is a valid result. Never change a bar, prompt, task set or analysis to improve a result.
</step_1_check_first>

<step_2_split>
The units are in loop/graph.py. Each has one job, one input, one output and a named failure state. An edge exists only if a unit reads another unit's output.
</step_2_split>

<step_3_run>
Run `.venv/bin/python -m loop.engine run`. Maximum 3 attempts per unit. After 3 failures, stop and report that the plan is wrong for that unit. Do not keep retrying.
Long model runs are resumable. A time limit is not a failure.
</step_3_run>

<step_4_merge>
Scoring, merging, statistics and report numbers are code in lab/. Model reasoning is used only for judgment units: the RP2 audit, the report's interpretation, and the independent review.
The agent that wrote a unit never reviews it. Reviews run in a fresh context, given the code and data rather than the author's conclusion.
</step_4_merge>

<step_5_return>
If a unit fails, return only that unit with: UNIT, VERDICT, REASON, EVIDENCE, SCOPE ("this file only"). Never redo units that already passed.
</step_5_return>

<step_6_gate>
- Cheap and contained: ship it on branch final-project (code, tests, docs, results files).
- Reversible but wide: ship only on hard evidence. Any change to a frozen design file needs a dated entry in design/amendments.md first, and the run stops until it is re-frozen.
- Needs the team, whatever your confidence: merging to main, submitting anything, contacting the professor or teammates, deleting results, committing pilot results (never allowed).
</step_6_gate>

<step_7_learn>
When a fix passes, write its cause as a one-line rule in RULES.md and apply it to every later unit.
</step_7_learn>

<stop>
Stop when the check passes, after 2 rounds with nothing new, or when the budget runs out (loop/graph.py sets the model-hours limit). Then show one summary: what changed, what was checked, what needs approval.
</stop>
