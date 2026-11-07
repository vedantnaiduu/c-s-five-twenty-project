# Amendments to the protocol

Dated entries, written before a design change and re-freeze.

## 2026-11-05: run alarm rows four at a time

**Change.** `lab/experiments.py` `run_alarms` now runs up to 4 (alarm, seed) rows at once (`WORKERS = 4`), with Ollama restarted with `OLLAMA_NUM_PARALLEL=4`. One thread still writes every file and updates the circuit breaker. Fresh solutions are made once per (task, seed) under a lock. The real-failure loop (E2c) stays sequential, so its first-30-failures selection order is unchanged.

**Why.** The run was on pace for about 2 days of model time. A timing check on 12 saved fresh-solution calls took 67 s one at a time and 27 s four at a time (2.4x faster).

**What changes in the data, and what does not.**
- Nothing that already ran is rerun. The 165 rows and 114 fresh-solution rows written before the change are kept as they are; the resumed run skips them.
- Prompts, seeds, temperatures, the model digest, task sets, arms, scoring, and analysis are unchanged.
- Batched decoding is not bit-identical to one-at-a-time decoding. In the timing check, all 12 one-at-a-time calls matched the saved outputs exactly, and 11 of 12 four-at-a-time calls matched. So a rerun of a row may differ slightly from the saved row. Every arm of a row is made in the same conditions, the comparisons are paired within rows, and the analysis reads only the saved rows, so the reported numbers stay reproducible from `results/raw`.
- The report will note which rows ran before and after this change (row order in `alarm_rows.jsonl`: the first 165 rows ran one at a time).

## 2026-11-07: E4, a follow-up on held-out tasks (written before any E4 run)

**Status.** E1, E2 and E3 are finished and are reported as planned, with their original questions and bars. Nothing in this entry changes them. E4 is a new, separate experiment. It was designed after reading the E1 and E2 results, so the report labels it as a follow-up, not as part of the original plan.

**Why.** Three E1 and E2 results raise questions that the original sets cannot answer without reusing the same data:
1. After a false alarm, a reflection broke correct code much more often than the raw test output did.
2. On the primary set, never changing the code scored higher than every checker route at the estimated share of false alarms.
3. The only route that helped in both arms was "run-it, then a fresh solution". That route was chosen after pilot run 2, so the protocol marked it as exploratory.

E4 tests these on tasks that no earlier experiment used, in the natural loop setting where alarms are not built by hand.

**Tasks.** All eligible tasks that are not in any E1/E2 alarm and that the E2c real-loop check did not try, in a fixed random order (seed `ORDER_SEED + 2`). The Test Writer uses test seed 5, which no earlier run used. The target is the first 60 tasks, in that order, whose first answer fails its own tests. If the pool runs out, the shortfall is reported. Tasks may run 4 at a time, but the selection is by order, so it does not depend on which task finishes first.

**Policies.** All four start from the same first answer, the same tests and the same 3 fresh solutions (seeds 101 to 103, temperature 0.6), with seed 1 and at most 5 tries, as in E2c:
- **never_retry:** keep the first answer.
- **plain:** the Reflexion loop.
- **checked:** the loop with the run-it checker. Tests that the checker judges wrong are dropped (same code as E2c).
- **fresh:** the checked loop, but when failing tests remain after the check, use the first fresh solution that passes all the remaining tests. If no fresh solution does, reflect and retry as in the checked loop.

**Scoring and tests.** EvalPlus is the primary score, and hidden tests are secondary. There are three confirmatory comparisons: checked against plain, fresh against plain, and fresh against never_retry. They use a paired sign-flip test and a bootstrap 95% CI, with Holm correction across the three. A comparison is called supported only if the Holm p is below 0.05 and the CI excludes zero. All other comparisons are descriptive.

**Code.** `lab/followup.py`, added to the freeze before the run. The scoring is the same sandboxed EvalPlus and hidden-test runs that E1 to E3 use.

## 2026-11-07 (addendum): code review notes after E4

**Recorded late.** The E4 change also edited two frozen files that the entry above does not name: `loop/graph.py` (new `run_e4` and `analyze_e4` units, and the report now waits for E4) and `lab/freeze.py` (`lab/followup.py` added to the covered list). Both edits were made before the E4 run and were included in the re-freeze. Neither changes how any result is computed.

**Review findings that do not change results, checked on the saved data:**
- If a model error happens during E4, the scheduler can start more tasks than it needs. Tasks are selected by pool order, so the extra tasks waste time but do not change which tasks count. E4 had one task fail three times, and the target was reached.
- In the E2c loop, a task that errors gives up its place to a later task. The E2c loop had no error rows.
- Scoring runs tests from worker threads, and the sandbox starts processes with `preexec_fn`, which is not thread-safe. We re-scored a random sample of 300 answers one at a time. The new scores matched the saved scores exactly.
- A fresh solution that times out or crashes the same way as the code counts as a vote for the code. This affects one built case. In both natural loops, no test that the checker dropped had a timeout or crash as its output.
- `loop/check.py` used to overwrite `results/e4.json` while checking it. It now puts the original file back. The file had not changed.
