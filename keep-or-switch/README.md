# Keep-or-Switch and the Qwen replication: results

**In one line:** when a small model's first answer fails a test the model wrote itself, Keep-or-Switch improved the final answer without breaking any correct one, while Reflexion broke 31% of the correct ones.

Model: `qwen3.5:9b` for every role. Last updated Dec 13, 2026.

| Part | Status |
|---|---|
| Extension: Keep-or-Switch on 359 fresh tasks | **Done** (below) |
| Replication: first answer vs Reflexion with Qwen on all 558 tasks | **Done** ([jump to it](#replication-does-reflexion-help-qwen)) |
| Earlier check of the paper's saved GPT-4 answers | Done, in `results/replication.json` |

## The problem

Reflexion has the model write its own tests, then rewrite its answer when one fails. But the tests are often wrong. In our run, 118 of 194 failed tests ("alarms") were on answers that were already correct, so rewriting put good code at risk.

## The method

1. Keep the first answer by default.
2. If it fails one of the model's own tests, write 4 fresh answers and run all 5 on the same inputs. The one that agrees most with the others is the challenger. If that is the first answer itself, keep it and stop.
3. Find 2 inputs where the first answer and the challenger give different outputs.
4. Show the model only the task and each input, and ask 3 times what the output should be.
5. Switch only if the majority backs the challenger on **both** inputs. Otherwise keep the first answer.

The strict EvalPlus tests are used only to score the final answers. No method sees them.

## Main result

The 194 alarm tasks (the first answer was right on 118 and wrong on 76):

| Method | Right | Correct answers broken | Wrong answers fixed | Right on all 359 tasks |
|---|---|---|---|---|
| Keep the first answer | 118 | 0 | 0 | 72.1% |
| Reflexion | 107 | 36 | 25 | 69.1% |
| **Keep-or-Switch** | **128** | **0** | 10 | **74.9%** |

The pass marks were written and pushed before the run ([exploration log](../.research/exploration_log.md), "Dec 12 pre-registration"):

| Question | Result |
|---|---|
| Right on more alarm tasks than Reflexion, p < 0.05? | **Met:** 128 vs 107, exact McNemar p = 0.0075 |
| Breaks at most 2% of correct answers, and fewer than Reflexion? | **Met:** 0 vs 36 of 118 |
| At least as good as keeping the first answer? | **Met:** 128 vs 118 |

## Upgraded versions (secondary)

Each adds something to Keep-or-Switch. All but the last had a pass mark, and each mark required 0 broken.

| Version | Code name | Right (of 194) | Broken | Fixed | HumanEval (109) | MBPP (250) | Pass mark |
|---|---|---|---|---|---|---|---|
| Keep the first answer | `keep` | 118 | 0 | 0 | 89.0% | 64.8% | |
| Reflexion | `refl` | 107 | 36 | 25 | 82.6% | 63.2% | |
| **Keep-or-Switch** | `kos` | 128 | 0 | 10 | 89.0% | 68.8% | **Met** (main method) |
| + docstring-example and type checks | `m` | 133 | 0 | 15 | 91.7% | 69.6% | **Met** |
| + check whether the alarm is real | `a` | 134 | 3 | 19 | 91.7% | 70.0% | Not met |
| + both checks | `ma` | 135 | 3 | 20 | 92.7% | 70.0% | Not met |
| Fresh answers written from 4 different notes | `p` | 139 | 2 | 23 | 94.5% | 70.8% | Not met |
| Notes + both checks | `map` | 141 | 3 | 26 | 93.6% | 72.0% | None set |

`map` scored highest, but it was not the method we named in advance. It is a lead to confirm on fresh tasks, not the headline.

## Replication: does Reflexion help Qwen?

**No.** The paper's loop (up to 5 tries, stopping when the model's own tests pass) did not help Qwen on HumanEval and hurt it on MBPP.

Scored on the benchmarks' original tests, as in the paper:

| Benchmark | | First answer | Reflexion | Correct answers broken | Wrong answers fixed | p |
|---|---|---|---|---|---|---|
| HumanEval | Paper, GPT-4 | 80.1% | 91.0% | | | |
| | **Ours, Qwen** (161 tasks) | 88.2% | 87.6% | 12 | 11 | 1.00 |
| MBPP | Paper, GPT-4 | 80.1% | 77.1% | | | |
| | **Ours, Qwen** (397 tasks) | 76.3% | 71.3% | 41 | 21 | **0.015** |

- The drop on MBPP matches the paper's direction. The paper's gain on HumanEval did not appear.
- The cause is wrong tests: 312 of 558 first answers failed one of the model's own tests, and 224 of those 312 (72%) were correct.
- Under the strict EvalPlus tests the pattern is the same, but the drops are not significant: HumanEval 82.6% to 80.1% (p = 0.60), MBPP 65.9% to 62.8% (355 tasks, p = 0.18).
- This uses a different, smaller model, so it tests whether the paper's finding carries over. It does not re-measure GPT-4. The benchmark file in the paper's repository has 161 HumanEval tasks.
- These scores differ from the Keep-or-Switch tables above, which use only the 359 fresh tasks and the strict tests. 389 of the 558 answers come from the same runs.

## What we cannot claim

- The gain over keeping the first answer is modest: 10 tasks, all on MBPP. Plain Keep-or-Switch tied on HumanEval.
- Reflexion is not proven worse than keeping the first answer here (p = 0.20).
- 0 broken of 118 does not mean it can never break one.
- This is one 9B model and one run.
- The method was designed on the Mac build of the model (`9b-nvfp4`) and tested on the standard build (`9b-q4_K_M`).
- Most parts of the method are published already. See the [novelty check](../.research/reports/Keep%20or%20Switch%20novelty%20check.md) for what is new.

## Where things are

| What | Where |
|---|---|
| Saved data from the run | `heldout_run/` (next table) |
| Keep-or-Switch and the upgrades | [`exp4.py`](../.research/pilot_code/exp4.py): `kos()`, `decide()` |
| Writes first answers, tests, fresh answers and Reflexion | [`gen4.py`](../.research/pilot_code/gen4.py) |
| Scoring | [`score_heldout.py`](../.research/pilot_code/score_heldout.py) |
| Qwen replication | [`replicate_qwen.py`](../.research/pilot_code/replicate_qwen.py), [`score_replication.py`](../.research/pilot_code/score_replication.py), data in `replication/` |
| Full dated log, including what failed | [`exploration_log.md`](../.research/exploration_log.md) |

| File in `heldout_run/` | One row per | Contents |
|---|---|---|
| `pool.jsonl` | task (385) | first answer, the model's own tests, strict-test score |
| `rows4.jsonl` | alarm task (194) | fresh answers, notes, Reflexion's final code |
| `exp4_rows.jsonl` | alarm task (194) | right or wrong for each method, and why it kept or switched |

385 tasks were run. 26 have no strict tests, which leaves the 359 that are scored.

## Check the numbers

No model or GPU needed. From the repository root:

```
PILOT=keep-or-switch/heldout_run python3 .research/pilot_code/score_heldout.py
python3 .research/pilot_code/score_replication.py keep-or-switch/replication/qwen_replication.jsonl
```
