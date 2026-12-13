# Overnight exploration log (Dec 8-9, 2026): finding the right program among candidates

Goal (Vedant, 12/8 ~21:00): get a real gain. Core gap from pilot: in 7 of 16 wrong-first alarm tasks a correct fresh solution exists, but agreement-based selection can't find it.
Rules: dev tasks only (hash-ordered pool); EvalPlus labels used only to score methods; every model call cached; held-out set untouched.

## Running
- Dev extension: more alarm tasks with 8 fresh solutions each (no Reflexion arm) -> more dev data, k=4 vs k=8.
- Research: Claude web agent (selection_methods.md), Gemini Deep Research #2 (gemini_deep_research_selection.md), Codex brainstorm on the actual failing tasks (codex_selection_ideas.md).

## Methods tried
| # | Method | Calls/task | Dev result (40 alarm tasks: 24 first correct, 16 wrong) | Notes |
|---|---|---|---|---|
| 0 | keep first | 0 | 24 pass | baseline |
| 1 | KoS 2-of-4 agreement | 5 | 25 pass, broke 0, fixed 1 | pilot |
| 2 | + inputs that split two programs | +1 | no change | model inputs don't discriminate |
| 3 | docstring-example filter (HumanEval only) | 0 | 25 pass, broke 0, fixed 1 | only closest_vowel |
| 4 | drop programs that don't compile (truncated at token limit), then KoS t=2 / plurality | 0 extra | 26 / 27 pass, broke 0 | 3 of 7 recoverable cases had a truncated c0 or candidate; crash-drop rule was hiding the correct group |
| 5 | + 150 model-free fuzzed inputs (type-aware mutation of the model's inputs), exact grouping | 0 extra | KoS t=2 24, plurality 26 | fuzz splits correct programs apart on out-of-domain inputs |
| 6 | **soft agreement (MBR-exec): score = sum of agreement fractions with other programs, on model inputs + 150 fuzzed inputs; switch if best > c0** | 0 extra (5 calls total) | **28 pass, broke 0, fixed 4** (sort_array, closest_vowel, sequences, remove_length) | best so far; tuned on these 40, needs confirmation on new dev tasks |

## Diagnosis of the 7 recoverable cases (Dec 8, 21:40)
- 4 are agreement-solvable once truncated programs are dropped and fuzzed inputs are added (correct group exists).
- 3 have a WRONG majority (is_Sum_Of_Powers_Of_Two 3 wrong vs 1 right; jacobsthal_num c0+2 wrong vs 1 right; find_Odd_Pair depends on N != len(A)). No agreement rule can fix these; they need an oracle independent of the model's code (multiple-choice on the shortest disagreeing input, or brute-force reference). Running now.
| 7 | Coder-Reviewer likelihood (same Qwen3.5-9B weights via MLX 4-bit; log p(docstring given code) + log p(code given spec), per token) | 0 Ollama calls, 5 forward passes | alone: pair AUROC 0.77, 28/41 pass but broke 1; added to soft-MBR: 29/41, fixes find_Odd_Pair but loses sort_array | a real, independent signal, but net zero on top of soft-MBR; needs a second runtime; dropped |

(Note: n is 41 from 22:00 on: the extension added a 41st alarm task; first answer correct there.)

## Validation on new dev tasks (22:55): soft-MBR FAILS to generalise
13 new alarm tasks from the extension (8 fresh solutions each). Keep-first 9 pass. Soft-MBR (k=4): 9 pass, broke 1 (extract_even), fixed 1 (closest_integer). k=8: 8 pass, broke 2 (+starts_one_ends). Cause: wrong solutions that agree with each other outvote a correct first answer. Agreement alone is not safe; the 28/40 on the original set was partly overfit.
Next: "agreement proposes, spec-only check disposes": switch only if a 2-option multiple-choice question on the smallest input where c0 and the proposal differ (asked in both option orders, twice) sides with the proposal.
| 8 | brute-force reference oracle (2 refs must agree) on shortest disagreeing input | 2 | 26/41, broke 1, fixed 2 | unsafe alone |
| 9 | multiple-choice oracle (both orders must agree) | 2 per input | 25/41, broke 1, fixed 1 | abstains often (order flips answer) |
| 10 | **propose (soft-MBR, k=4) then verify (2-option MC on 2 smallest c0-vs-proposal disagreements, both must side with proposal); always switch if c0 does not compile** | 5 + 0-4 | orig 26/40 (broke 0, fixed 2); **new 10/13 (broke 0, fixed 1)**; total 36/53 vs keep 33/53 | first design that holds on fresh tasks with zero breaks. Honest caveat: 2 of the 3 fixes are the "first answer doesn't compile" rule; the verify step itself fixed 1 (closest_integer) and blocked 2 bad switches (starts_one_ends, extract_even) |

## 01:00: design #10 (propose then MC-verify) on 73 dev alarm tasks
- Original 40: keep 24 -> 26 (broke 0, fixed 2). New 33 (never used for design): keep 22 -> 23 (broke 0, fixed 1). Total 46 -> 49 of 73, 0 broken.
- Verifier blocked 3 bad switches (starts_one_ends, extract_even, check_tuplex -> all kept), made 1 good switch (closest_integer), 1 wrong->wrong switch (is_Sum_Of_Powers).
- Only 15 of 73 tasks get a proposal at all.
- Ceiling: of 31 wrong first answers (78 tasks), only 11 have any correct fresh solution with k=4, 12 with k=8. More plain resamples barely raise the ceiling: errors are correlated (consistent with Verification Trap 2610.05170, Coding Triangle 2507.06138). So the binding constraint is now candidate diversity, not only selection.

## 02:45: verifier = open output prediction (3 samples, strict majority) instead of multiple choice
66 tasks (all available when it started): keep 41 -> **45, broke 0, fixed 4** (sort_array*, sequences*, closest_integer, replace_list; * = first answer doesn't compile). New-task split: 17 -> 19 (fixed 2, broke 0). Better than MC: also fixes replace_list and refuses the wrong->wrong switch on is_Sum_Of_Powers.
Cost: 5 calls + 3 per checked input (<=2 inputs), only when a switch is proposed (15 of 73 tasks).
Post-hoc relaxed rule (switch if >=1 'prop' vote and no 'c0' vote) would add closest_vowel and remove_length with 0 breaks on this data, but it was chosen after seeing the votes; not adopted.
Running pred verifier on all 93 dev rows now.

## 03:30: verifiers on all dev rows
- Output-prediction verifier (82 tasks): keep 49 -> 53, broke 0, fixed 4 (new-task split 25 -> 27).
- "Choose the reading" verifier (77 tasks, 2 calls per input): keep 47 -> 51, broke 0, fixed 4 (new split 23 -> 24). Fixes closest_vowel (pred does not); misses replace_list (pred fixes). Both block all 3 harmful switches.
- The two verifiers are complementary; their union would fix 5 with 0 breaks on this data, but that combination is post hoc.

## Restate-first fresh solutions (40 tasks, 4 each)
- 47 of 160 were cut off at the 1,400-token limit (the model writes long analyses) -> no code. Among those that parsed, correct rate is similar to plain resamples (~0.58 vs 0.62).
- Ceiling on 14 wrong-first tasks: plain 6, restate 4, **either pool 8**: restate-first found a correct solution on 2 tasks where 4 plain resamples found none (intersection, is_woodall). Mixed prompting raises the ceiling; plain resampling (k=4 -> 8) did not.
- Re-generating the cut-off ones with a 3,000-token limit to test a 2 plain + 2 restate pool at equal cost.

## 05:05: mixed pool test (40 tasks, propose + prediction check)
plain4 29, mix 2 plain + 2 restate 29, restate4 29 (keep 26; broke 0 for all). Mixing raises the ceiling (6 -> 8 wrong-first tasks with a correct candidate) but the selector cannot pick the extra correct ones, and restate-first costs ~2-3x the tokens. Not adopted.

## Settled design (Dec 9, 05:15): KoS v2 = propose, then check
4 blind resamples; drop non-compiling programs; model inputs + failing self-test inputs + 150 model-free mutations; soft agreement proposes; output-prediction check (3 samples, 2 shortest disagreeing inputs, both must match) disposes; switch outright if the first answer does not compile.
Dev (82 alarm tasks): keep 49 -> 53, 0 broken, 4 fixed. Agreement without check: 55, 1 broken, 7 fixed (secondary arm).
Splits now: dev = first 173 hash-ordered tasks (158 scorable); held-out = 358 scorable (~195 alarms expected).
Plan HTML/PDF updated, NOT committed (waiting for Vedant).

## Dec 9 afternoon: what fixed what, hybrid test, diagnosis

- **What fixed what on the first 40:**
  - Reflexion fixed intersection, find_length, is_woodall and jacobsthal_num.
  - KoS v2 fixed sort_array and get_total_number_of_sequences. In both, the first answer did not compile.
  - The two sets do not overlap. KoS v2 kept all 7 correct answers that Reflexion broke.
- **What happened on the next 42:**
  - The KoS v2 check fixed closest_integer and replace_list.
  - It blocked 3 harmful switches: starts_one_ends, extract_even and min_k.
  - It wrongly blocked get_closest_vowel and remove_length.
- **Hybrid test** (rule fixed before looking at the next 42): KoS v2, and if it keeps c0, Reflexion's code goes through the same check.

  | Split | Keep | Reflexion | KoS v2 | Reflexion + check | Hybrid |
  |---|---|---|---|---|---|
  | Next 42 (test) | 25 | 22 (broke 7) | 27 | 26 (broke 1) | 27 (broke 1, fixed 3) |
  | First 40 (post hoc) | 24 | 21 (broke 7) | 26 | 27 | 29 (broke 0, fixed 5) |

  - The check stopped 6 of Reflexion's 7 breaks on the next 42.
  - It let one through, text_lowercase_underscore, where the model shared the misreading 3 out of 3 times.
  - Tuple_to_int was gained. Sum was missed because the programs never disagreed on the inputs tried; triangle_area was missed because of a split vote.
- **Diagnosis:** see `research_notes/Breaking small model generation bottleneck/local_diagnosis.md`. In short:
  - The good switches were blocked by cut-off replies, odd fuzzed inputs, and comparing values as text (`0` vs `0.0`).
  - Of the 22 tasks with no correct sample: 6 misreadings, 11 rules the task never states, 5 knowledge gaps.
  - The probe got 7 of 11 right.
- **Cost:** with the cap raised to 4000, replies take 2-4 minutes each.

## Dec 10 pre-registration (written before any result of these runs)

Vedant's decisions (Dec 9 evening): cut-off fix option (b); run the top 3 experiments; no benchmark-convention tricks (paper submission), so the "convention mutants + fixed prior" idea is dropped and replaced by answer-key selection (Finding C).

Cut-off fix: every model reply gets up to 4000 tokens; a reply that still hits the limit is re-asked with a new seed (up to 2 times) and otherwise marked [CUT OFF] and treated as no answer. Our own question prompts ask for brief reasoning. Reflexion's paper prompts are unchanged.

Rerun: all 82+ EvalPlus-covered dev alarm tasks regenerated under this rule (first answers and fresh samples only where the old reply did not compile; Reflexion in full).

Arms (scratchpad pilot3k/exp3.py): keep, refl, kos (Dec 9 rule), e1 (check fixed: in-spec questions only, int/float-tolerant compare, short prompt, redraw missing answers), e2 (e1 + docstring-example gate), e3 (answer key over c0, 4 fresh, Reflexion code; switch if best beats c0 by >= 2 keys and keeps every example c0 passes).

Success criteria, judged on the REST split (tasks outside the original first-40 set):
- e1: at least +1 net fix over kos and 0 broken.
- e2: at least 1 fix over e1 and 0 broken.
- e3: at least 2 fixes over e2 and 0 broken.
The first-40 set is reported but not used to judge. Nothing will be tuned after seeing the REST results; any change after that is a new design for the held-out run only.

## Dec 10 results (judged against the pre-registration above)

Source: scratchpad `pilot3k/exp3_final.jsonl`. Every Reflexion answer was rerun with the 4000-token limit; no row uses old Reflexion output. 84 alarm tasks: FIRST-40 set n=39 (dev, used for design), REST n=45 (judging split).

| Arm | REST pass | REST broke | REST fixed | FIRST-40 pass | ALL pass (broke / fixed) |
|---|---|---|---|---|---|
| keep | 25 | 0 | 0 | 26 | 51 (0 / 0) |
| refl (rerun, no cut-offs) | 24 | 8 | 7 | 21 | 45 (18 / 12) |
| kos (Dec 9 rule) | 30 | 0 | 5 | 27 | 57 (0 / 6) |
| e1 (fixed check) | 28 | 0 | 3 | 27 | 55 (0 / 4) |
| e2 (e1 + example gate) | 29 | 0 | 4 | 27 | 56 (0 / 5) |
| e3 (answer key) | 30 | 1 | 6 | 27 | 57 (2 / 8) |

Verdicts:
- **e1: FAILED** (needed +1 net over kos, got -2). It lost rounded_avg and replace_list: on one of the two questions the new short prompt did not reach a 2-of-3 majority even after redraws (`votes ['prop', None]`), so the switch was refused. Its intended gains did not appear: get_closest_vowel is now also switched by kos once cut-offs are gone; remove_length still has no in-spec disagreement input.
- **e2: PASSED its own bar** (+1 fix over e1, 0 broken). The example gate recovered rounded_avg ("c0 fails 3 examples; r0 passes all"). It still trails kos by 1.
- **e3: FAILED** (needed +2 over e2 with 0 broken; got +2 fixes but 1 broken). It is the only arm that fixed tasks where the fresh samples were all wrong (tuple_to_int, and on FIRST-40 intersection and jacobsthal_num), all by picking Reflexion's code or a minority sample. It broke text_lowercase_underscore (REST) and sort_array (FIRST-40): in both the answer key, built by the same model, shared the misreading and outvoted c0.

Other findings:
- The cut-off fix alone helped the baseline: Reflexion went from 43/82 (14 broken) to 45/84 (18 broken, 12 fixed). It still scores below keeping the first answer.
- Even without cut-offs, Reflexion's fixes are mostly different tasks from kos's fixes. Answer-key selection (e3) is how those fixes get reached, but its same-model key costs a broken answer at about the same rate.
- Two replies were still cut off after 3 tries (one fresh sample on sort_array, Reflexion on remove_length). Neither changed any arm's outcome.
- Per the pre-registration, nothing is tuned on these results. Kos (Dec 9 rule, no cut-offs) remains the method for the held-out run unless the team decides otherwise.

## Dec 11 pre-registration: evidence from outside the model (written before any run of these arms)

**Why.** KoS decides with evidence that all comes from one model reading one prompt: the self-tests that raise the alarm, the fresh samples, and the output predictions. A shared misreading passes every check (see `reports/Judging code correctness without an oracle.md`). Vedant approved building four changes on Dec 11.

**Changes** (code: `pilot_code/gen4.py`, `pilot_code/exp4.py`):
1. **Alarm verification.** For each failing self-test `assert f(x) == y` (at most 3), the model re-derives `f(x)` from the task text alone, 3 times, with the Dec 9 step-by-step question. A test is *confirmed* if all 3 answers equal `y`, and *refuted* if at least 2 equal what the first answer returns. If every failing test is refuted, the alarm is dismissed and the first answer is kept. If a test is confirmed and none is refuted, switch to the most agreed-with candidate that passes the confirmed tests.
2. **Docstring examples.** Run every program on the examples printed in the task (HumanEval only).
3. **Facts from running the code.** The return type is checked against the declared signature on in-spec inputs, coarsely (int, float and bool count as one kind, so a violation is a value that cannot equal a conforming one), and it counts only if at least half of the outputs violate. A program is "dead" if every in-spec call raises.
   Rule for 2 and 3: with such evidence against the first answer and a candidate with none, switch to the most agreed-with clean candidate. With such evidence against the chosen candidate but not the first answer, keep.
4. **Note-based candidates.** The 4 fresh solutions are each written from a different short note on the task (restatement, numbered rules, likely misreadings, two examples worked by hand) plus the original prompt, instead of 4 samples of the same prompt. The notes never see the first answer or the tests.

**Arms.** keep; refl; kos (Dec 9 rule, primary, unchanged); m = kos + changes 2 and 3; a = kos + change 1; p = kos over note-based candidates; **ma = m, then a, then kos (primary new arm)**; map = ma over note-based candidates (descriptive). Tolerant value comparison (int vs float) is used only inside change 1; the kos gate is unchanged.

**Judging.** All 84 dev alarm tasks have been looked at, so dev runs of these arms are for debugging and are labelled exploratory. The arms are judged once, on alarm tasks no one has seen. Which tasks those are (a slice of the held-out set, or secondary arms in the held-out run) is the team's decision and is not made here. Bars, each against kos on the same tasks:
- ma: at least 2 more correct than kos, and 0 correct first answers broken.
- m: at least 1 more correct than kos, 0 broken.
- a: at least 1 more correct than kos, 0 broken; and at least 80% of dismissed alarms have a correct first answer.
- p: at least as many correct as kos, 0 broken, and more wrong first answers with a correct candidate than the same-prompt samples give.

After the dev debugging run, code errors may be fixed. Any change to a rule above is written here, with its reason, before the judging run.

## Dec 12 pre-registration: reply budget for the quiz step, and unquoted text answers (written before the check)

**Why.** On some tasks the quiz reply never reaches its `ANSWER:` line: the model reaches a value, doubts it, and re-derives it until the 4,000-token cap, and is then re-asked up to 3 times. In the 15-task dev run, `sort_array` and `fix_spaces` account for most of 44 cut-off generations. Separately, 8 of 44 finished replies were discarded because the model wrote a text answer without quote marks (`ANSWER: _Example_3`), which `lit()` rejects.

**Change A (budget).** A quiz reply (a prompt that asks for an `ANSWER:` line) that has not finished at BUDGET tokens is stopped. The model then gets its own reply so far plus one message: "Time is up. Do not reason any further. Reply with exactly one line and nothing else: ANSWER: <the return value as a Python literal>" (80 tokens, temperature 0). The quiz prompt is unchanged, and a reply that finishes inside the budget is identical to the full-length reply. Code: `pilot_code/common.py` (`BUDGET`, off by default).

**Change B (reader).** When the function's declared return type is `str` and the `ANSWER:` text is not a Python literal, read the text as a string.

**Already seen (Dec 11, before this entry).** 12 comparisons from 3 tasks: forced answer equal to the full-length answer in 6 of 7 at about 1,000 tokens and 5 of 5 at about 1,500 tokens. The 8 unquoted answers above. Nothing else.

**Check.** Replay on cached full-length replies from dev tasks: cut each over-budget reply at the budget, ask for the final line, compare. Needs at least 40 over-budget replies from at least 6 tasks; with fewer, the result is "not enough data" and the budget stays off. Correctness is scored against the benchmark's reference solution (scoring only).

**Pass marks for A, per budget (all three).**
- Same answer as the full-length reply in at least 90% of replies where both are readable.
- Correct quiz answers: budgeted count no lower than full-length count minus 1.
- Re-scoring every task with budgeted replies: 0 correct first answers broken, and kos correct on at least as many tasks as with full-length replies.

**Budget choice.** Candidates 1,500, 2,000 and 2,500 tokens; the smallest that passes is used. If none passes, the fallback (ask for the final line only at the 4,000-token cap, replacing the 2 re-asks) is judged by the same marks. If that fails too, nothing changes.

**Pass marks for B.** No reply readable today reads differently; of the recovered answers, at least as many correct as incorrect; 0 correct first answers broken on re-scoring.

**Scope.** This tests "no worse than before" on dev tasks, not a gain. A run that counts for the paper also needs an entry in `design/amendments.md` and the team's approval.

## Dec 12 result: 16-task dev debugging run of the Dec 11 arms (exploratory; these tasks were already seen)

16 alarm tasks from the first 40 dev tasks (`gen4.py` N_ALARMS=15, no Reflexion arm; `exp4.py`). First answer correct on 9 (false alarms).

| Arm | Correct (of 16) | broke | fixed |
|---|---|---|---|
| keep | 9 | 0 | 0 |
| kos | 10 | 0 | 1 |
| m, a, p, ma, map | 10 each | 0 | 1 |

Every arm made the same choice as kos on every task (the note-based arms picked a note-based candidate on the same 2 tasks). No arm changed an outcome.

- **Alarm verification.** Dismissed 7 alarms: 6 with a correct first answer, 1 with a wrong one (`check_integer`; no correct candidate existed, so no harm). Confirmed 1 (first answer wrong). Unclear on 8 (3 correct, 5 wrong first answers).
- **Docstring examples are not clean ground truth.** They flagged 3 first answers, and 1 of those is correct by EvalPlus: `fix_spaces`, whose printed examples in this copy of the benchmark have collapsed whitespace (`' Example 3'` -> `'_Example-3'`) and contradict the description. `sort_array`'s printed examples also contradict its description. No switch followed because every candidate failed the same examples.
- **Candidates.** Of 7 wrong first answers, 2 had a correct candidate with same-prompt sampling and 2 with note-based sampling. No gain from notes here.
- **Speed.** About 135 quiz replies, 44 generations cut at the cap, almost all on `sort_array`, `fix_spaces` and `add3Numbers`. See the Dec 12 pre-registration above.

Too few tasks to judge any bar; this run only shows the code works and where the evidence comes from.

## Dec 12 result: 33-task dev run of the Dec 11 arms (exploratory), and the budget check against its pass marks

**Arms on 33 dev alarm tasks** (first 81 dev tasks; first answer correct on 16). Exploratory: dev tasks were already seen.

| Arm | Correct (of 33) | broke | fixed |
|---|---|---|---|
| keep | 16 | 0 | 0 |
| kos | 18 | 0 | 2 |
| m | 18 | 0 | 2 |
| a | 19 | 0 | 3 |
| ma | 19 | 0 | 3 |
| p | 20 | 0 | 4 |
| map | 20 | 0 | 4 |

Alarm verdicts (first answer correct / wrong): dismissed 11 / 2, confirmed 1 / 6, unclear 4 / 9. Hard evidence against the first answer on 5 tasks (1 correct, 4 wrong). Wrong first answers with a correct candidate: same-prompt 6 of 17, note-based 10 of 17.

**Budget check** (`pilot_code/budget_check.py`, 324 cached full-length quiz replies, 5 cut at the cap; cut made at 3.1 characters per token).

| Budget | Stopped replies (tasks) | Same answer as full-length | Correct quiz answers, full / budgeted | kos correct (full 18) | broke | Verdict |
|---|---|---|---|---|---|---|
| 1,500 | 57 (12) | 27 of 38 (71%) | 235 / 233 | 18 | 0 | FAIL (marks 1 and 2) |
| 2,000 | 42 (9) | 21 of 26 (81%) | 235 / 235 | 19 | 0 | FAIL (mark 1) |
| 2,500 | 37 (9) | 17 of 21 (81%) | 235 / 236 | 19 | 0 | fails mark 1; also under the 40-reply minimum |
| cap only (fallback) | 5 (3) | no comparable replies | 235 / 237 | 19 | 0 | mark 1 cannot be evaluated; marks 2 and 3 met |

Change A is not adopted: no budget meets the 90% same-answer mark. A stopped reply gives a different answer from the unhurried one in about 1 case in 5, although the number of correct answers does not fall. The fallback's mark 1 is undefined (a reply cut at the cap has no full-length answer to compare with), so it is not adopted on this check either; it is left as a decision, not claimed as a pass.

**Change B (unquoted text answers): PASS.** 0 replies readable today read differently; 10 answers recovered, 9 correct; no arm broke a correct first answer; no kos choice changed.

## Dec 12: opt-in speed switches (all off by default)

`FAST=1` (exp4.py): stop a 3-vote quiz once its outcome is fixed, and skip the second differing input when the first does not back the challenger. `READER=1`: change B above. `LASTCHANCE=1` (common.py): the cap-only fallback above. With every switch off, re-running the 33 dev alarm tasks from cache reproduces every choice and alarm verdict (0 differences). With `FAST=1`: 239 quiz calls in place of 348 (31% fewer), 0 differences in any arm's choice or any alarm verdict. FAST records fewer votes, so quiz-accuracy statistics need a run without it.

## Dec 12 pre-registration: the held-out run (written and pushed before any held-out task is touched)

**Authorization.** Vedant authorized this run on Dec 12.

**Tasks.** Hash order `sha256('pilot-dev:' + name)`, positions 173 to 557 (385 tasks; 359 with an EvalPlus record: 109 HumanEval, 250 MBPP). None has been run or read. One pass; a crash resumes from the saved tasks, and no finished task is re-run.

**Model and machine.** `qwen3.5:9b` as served to Linux by Ollama 0.40.21: build `qwen3.5:9b-q4_K_M`, GGUF, digest `56671c2ab938`, no thinking, num_ctx 16384, on one RTX 4090 (Runpod, EU-CZ-1), with parallel request slots. All design and dev runs used the Apple build of the same tag (`9b-nvfp4`, digest `d63f830f28d5`), which cannot run on this machine ("requires MLX support"). So design and evaluation use two quantizations of one model; every reported held-out number comes from the GGUF build alone. A 20-task dev trial on the GGUF build was run first to check the code path and timing; it is not used to change any rule.

**Code.** `pilot_code/gen4.py` then `pilot_code/exp4.py` at the commit that adds this entry. Switches: `READER=1` (Dec 12 change B, passed), `LASTCHANCE=1` (Dec 12 cap-only fallback, adopted by Vedant although its same-answer mark could not be evaluated), `FAST` off, `BUDGET` off. Reflexion is generated for every alarm task.

**Arms.** keep; refl; **kos = Dec 9 rule with the two switches above (primary)**; secondary: m, a, ma, p, map as defined on Dec 11. The wider challenger pool and the forced-choice question discussed on Dec 12 are not built and are not part of this run.

**Primary questions, judged on held-out alarm tasks (first answer fails a self-test), EvalPlus as the score.**
- P1. kos is correct on more tasks than refl; exact two-sided McNemar test on the paired outcomes, p < 0.05.
- P2. kos turns a correct first answer into a wrong final answer on at most 2% of the alarm tasks whose first answer is correct, and on fewer of them than refl.
- P3. kos is correct on at least as many tasks as keep (fixed >= broken).
Each is reported as met or not met, with the counts. The whole-benchmark pass rate of every arm (alarm and non-alarm tasks together) is reported as a description, not a test.

**Secondary bars** (unchanged from Dec 11, each against kos on the same tasks): ma at least 2 more correct and 0 broken; m at least 1 more, 0 broken; a at least 1 more, 0 broken, and at least 80% of dismissed alarms with a correct first answer; p at least as many correct as kos, 0 broken, and more wrong first answers with a correct candidate than same-prompt sampling.

**Not allowed after the run starts.** Changing a rule, a switch, a prompt or the task set; dropping tasks; re-running a finished task. Anything found afterwards is reported as exploratory.


## Dec 13 result: the held-out run (one pass, pre-registered Dec 12)

385 tasks, 359 scorable, 194 alarm tasks (first answer correct on 118, wrong on 76). Code at f050c40, build `9b-q4_K_M`. Scored with `pilot_code/score_heldout.py`, written before any total was seen.

| Arm | Correct (of 194) | broke (of 118) | fixed (of 76) | Whole benchmark (of 359) |
|---|---|---|---|---|
| keep | 118 | 0 | 0 | 259 (72.1%) |
| refl | 107 | 36 | 25 | 248 (69.1%) |
| **kos (primary)** | **128** | **0** | **10** | **269 (74.9%)** |
| m | 133 | 0 | 15 | 274 (76.3%) |
| a | 134 | 3 | 19 | 275 (76.6%) |
| ma | 135 | 3 | 20 | 276 (76.9%) |
| p | 139 | 2 | 23 | 280 (78.0%) |
| map | 141 | 3 | 26 | 282 (78.6%) |

**Primary questions: all three met.**
- P1 met. Only kos correct on 39 tasks, only refl correct on 18; exact two-sided McNemar p = 0.0075.
- P2 met. kos broke 0 of 118 (0%); refl broke 36 (30.5%).
- P3 met. kos 128, keep 118.

**Secondary bars.**
- m: met (+5 over kos, 0 broken).
- ma: not met (+7, but 3 broken).
- a: not met (+6, 64 of 74 dismissed alarms = 86% with a correct first answer, but 3 broken).
- p: not met (+11, note-based coverage 44 of 76 against 35 of 76, but 2 broken).
- map had no bar.

**Descriptive.** kos against keep: 10 tasks gained, 0 lost (exact McNemar p = 0.002). refl against keep: 25 gained, 36 lost (p = 0.20), so this run does not show that Reflexion is worse than keeping the first answer. By benchmark, alarm tasks correct:

| Benchmark | n | keep | refl | kos | m | a | ma | p | map |
|---|---|---|---|---|---|---|---|---|---|
| HumanEval | 61 | 53 | 46 | 53 | 56 | 56 | 57 | 59 | 58 |
| MBPP | 133 | 65 | 61 | 75 | 77 | 78 | 78 | 80 | 83 |

All of the kos gain is on MBPP. Broken first answers: `mbpp_451` and `mbpp_800` (p, a, ma, map) and `mbpp_610` (a, ma, map).

**Incidents.** (1) The session ended and stopped the run at about 7:28 pm; resumed at 7:30. (2) The laptop lost its network from about 9:01 pm and the retries ran out at 9:24; resumed at 10:22. (3) One HTTP 500 on `mbpp_643`; retried, as nothing had been saved. (4) At 12:15 am writing a cache file raised "dictionary changed size during iteration" after the task's row had been saved; the next pass did the remaining tasks. Only the supervisor script changed. Final check: 194 rows, no duplicates, none missing, no missing labels. While the run was in progress, the rows of three finished tasks were displayed during a file check; no totals were computed and nothing was changed.

## Dec 13 result: Qwen replication of first answer vs Reflexion

All 558 benchmark tasks (161 HumanEval, 397 MBPP), build `9b-q4_K_M`, the loop in `lab/experiments.py` (up to 5 tries). 389 tasks reuse the pod trial and held-out run; 169 were run on Dec 13 with the same seeds. Descriptive; no pass mark was set. Scored with `pilot_code/score_replication.py`.

| Tests | Benchmark | n | First answer | Reflexion | broke | fixed | McNemar p |
|---|---|---|---|---|---|---|---|
| Original | HumanEval | 161 | 142 (88.2%) | 141 (87.6%) | 12 | 11 | 1.00 |
| Original | MBPP | 397 | 303 (76.3%) | 283 (71.3%) | 41 | 21 | 0.015 |
| Original | both | 558 | 445 (79.7%) | 424 (76.0%) | 53 | 32 | 0.030 |
| EvalPlus | HumanEval | 161 | 133 (82.6%) | 129 (80.1%) | 18 | 14 | 0.60 |
| EvalPlus | MBPP | 355 | 234 (65.9%) | 223 (62.8%) | 33 | 22 | 0.18 |
| EvalPlus | both | 516 | 367 (71.1%) | 352 (68.2%) | 51 | 36 | 0.13 |

Alarms: 312, of which 224 had a first answer that passes the original tests. The laptop was offline from about 1:53 to 2:03 pm; tasks that failed then saved nothing and were run afterwards. 0 duplicates, 0 missing.
