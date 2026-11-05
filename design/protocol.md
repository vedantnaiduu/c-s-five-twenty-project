# Protocol: E1 and E2

Fixed before any E1 or E2 run. Later changes go in `design/amendments.md`, with the reason, before results are read where possible.

## Model and settings
- `qwen2.5-coder:7b`, Ollama digest `dae161e27b0e`, using the paper's Python prompts from `noahshinn/reflexion` at `218cf0e`.
- Temperature 0.2. Fresh solutions use 0.6. Three seeds per alarm; seeds are averaged within an alarm. The alarm is the analysis unit.

## Alarms
- **False alarm:** a verified reference solution plus a Qwen-written test that the reference fails. Tests that raise "not defined" or never call the function are excluded.
- **Real alarm:** a saved GPT-4 baseline answer plus a test the answer truly fails.
- The shown test must be the only failing test when the Programmer sees it. Up to two passing tests are also shown.

## Sets
- **Primary:** all usable tasks where GPT-4's saved answer fails hidden tests. Tests are written by Qwen with test seeds 1, 2 and 3, and the first usable test of each type is taken. This controls task and test author across alarm types.
- **Broad:** about 180 false alarms from a random order of other tasks; real alarms from the hidden tests of the primary tasks, and from EvalPlus cases on tasks where GPT-4 passes hidden tests but fails EvalPlus.

## Conditions
Messages to the Programmer, each with one retry: raw output, reflection plus output, reflection only.

Checkers, each seeing the alarm but never its label:
- **Opinion:** reads the description, test and output, and gives a verdict. No parsable verdict means retry.
- **Run-it:** 3 fresh solutions, written without seeing the test or code, run on the failing input. Each votes for the test (passes it), for the code (same output as the code), or neither. More code votes than test votes means the test is judged wrong and the code is kept. Ties mean retry.
- **Unanimous:** run-it, but the code is kept only when all 3 vote for it.

Routes: never change; each message alone; opinion then reflection; run-it then reflection; unanimous then reflection; run-it then a fresh solution that passes the test, falling back to reflection. The last route was chosen after pilot run 2, so it is exploratory.

## Scoring
- **Primary score: EvalPlus.** Secondary: hidden tests, minus every hidden test shown to the model. Alarms with no hidden tests left are dropped from this score.
- "Kept" and "fixed" both mean the final code passes. Real alarms whose starting code already passes that score are dropped for that score, because nothing needs fixing.
- Hidden and EvalPlus results never reach the agents, apart from the shown test itself. A shown case can also sit inside a large EvalPlus suite, so the report gives broad real alarms from hidden tests and from EvalPlus separately.
- Tests that pass a stub that is wrong on every input are excluded, and code must run to the last line to pass, so an early exit cannot count.

## Analysis
- **E1:** three pairwise message comparisons per arm on the broad set, paired sign-flip test, bootstrap 95% CI, Holm across the 6 comparisons. Primary set as a secondary view.
- **E2a:** flag rates on the primary set. Bars: at least 50% of false alarms and at most 25% of real alarms. Fisher test on majority-of-seeds flags.
- **E2b:** accuracy by solvability (at least 2, 1 or 0 voters pass hidden tests; needs hidden tests, so not usable at run time) and by voter agreement (usable at run time). Agreement is tested with Fisher on seed 1 only. Alarms on the same task share voters, so this is approximate.
- **E2c:** four checker routes against reflection plus output, in each arm, on the primary set; Holm across the 8. Winner: m times kept plus (1 minus m) times fixed. m is estimated from logs as MBPP reflected tasks both baselines pass, over those plus reflected tasks both baselines fail, and swept from 0 to 1. A route wins only if the CI at the estimated m excludes zero. Broad set is secondary, and its arms differ in test author, so only the primary set supports a claim about the checker.
- **Real-loop check:** the first 30 tasks, in a fixed random order over all eligible tasks, whose first answer fails its own tests (test seed 4, unused elsewhere). Full 5-try loop, plain and checked, seed 1. If the pool runs out, the shortfall is reported.

## Stopping
All planned rows exist, or the time limit is reached and the shortfall is reported. Five consecutive model failures stop the run. A row that fails 3 times is logged and left out, and the count is reported.
