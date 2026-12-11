# Oracle-free selection and verification of LLM code, and how consensus fails under shared errors

Scope: one small local model (qwen 9B class) in every role, HumanEval/MBPP scored with EvalPlus hidden tests. Method under study is Keep-or-Switch (failed self-test → 4 fresh samples → MBR-exec-style pick → switch only if task-only output predictions match the challenger on 2 disagreement inputs).

This note does not repeat `verification_limits.md` or `semantic_diversity.md` (Verification Trap 2610.05170, When Does Verification Pay Off 2512.02304, Too Consistent to Detect 2505.17656, CoVerRL, TiCoder, ClarifyGPT, nl2postcond, RTC, CodeRSA, Adaptive-Consistency). It covers what those notes lack: the classic selection family and its assumptions, measured test-error rates, cross-model evidence, and calibration.

Source-quality flags used below: **[full]** = I read the paper's text or tables; **[abs]** = abstract page only; **[snippet]** = search-result snippet only, not verified against the paper.

## Q1. CodeT, MBR-exec, AlphaCode clustering, B4, MPSC, LEVER, CodeRanker, Coder-Reviewer and successors: assumptions, where they break, gains on weak models

### Takeaway
Every execution-agreement selector rests on the same two assumptions: samples are independent, and wrong programs are diverse so they rarely agree with each other. The papers that state these assumptions also show the failure when they break: CodeT's own error analysis attributes most of its missed selections to the model misreading the task, and B4 proves CodeT's error goes to 1 (not 0) with more samples when the model's correct-solution rate is too low. On strong small models (DeepSeek-Coder 6.7B) the choice of aggregator barely matters, and on 0.5 to 1.5B models consensus adds at most 3 tasks; the evidence fed to the rule matters more than the rule.

### Cited Findings

**CodeT (dual execution agreement), arXiv:2207.10397 [full]**
- Scoring: a consensus set (solutions that pass the same tests, plus those tests) scores |solutions| × |tests|. Stated assumptions: solutions and tests are sampled independently, and incorrect solutions are diverse so two wrong solutions rarely agree by chance. — [CodeT](https://ar5iv.labs.arxiv.org/html/2207.10397)
- Pass@1, baseline → AlphaCode-style clustering → CodeT:
  - HumanEval: code-davinci-002 47.0 → 55.1 → 65.8; InCoder-6B 16.4 → 17.7 → 20.6; CodeGen-Mono-16B 29.7 → 27.3 → 36.7.
  - MBPP: code-davinci-002 58.1 → 62.0 → 67.7; InCoder-6B 21.3 → 26.7 → 34.4; CodeGen-Mono-16B 42.4 → 41.0 → 49.5.
  - Clustering alone (no expected outputs) lowered CodeGen-16B below its baseline on both benchmarks.
  - [CodeT](https://ar5iv.labs.arxiv.org/html/2207.10397)
- Failure analysis (code-cushman-001, HumanEval): on 53 of 164 problems a correct solution was generated but not ranked top. About 20% of those were put down to ambiguous descriptions, uncovered corner cases or missing imports; the rest to the model misunderstanding the problem. In the worked example, 20 wrong solutions passing 205 tests outranked 9 correct solutions passing 222 tests. — [CodeT](https://ar5iv.labs.arxiv.org/html/2207.10397)
- Weak models' own tests are the bottleneck. Swapping in code-davinci-002's tests while keeping the weak model's solutions: InCoder-6B HumanEval 20.6 → 26.8 and MBPP 34.4 → 50.3; CodeGen-16B HumanEval 36.7 → 47.7 and MBPP 49.5 → 60.0. — [CodeT, Table 4](https://ar5iv.labs.arxiv.org/html/2207.10397)

**MBR-exec, arXiv:2204.11454 [abs]**
- Selects the program whose execution results on a small number of test inputs agree with the most other samples, i.e. it marginalises over programs with the same semantics. It needs inputs only, not expected outputs. — [MBR-exec](https://arxiv.org/abs/2204.11454)
- As a baseline elsewhere: MBPP with code-davinci-002, greedy 62.0, MBR-exec 63.0, Coder-Reviewer 66.9, LEVER 68.9. — [LEVER](https://ar5iv.labs.arxiv.org/html/2302.08468). With GPT-3.5-Turbo candidates, MBR-exec gets HumanEval 72.96 (+4.6), HumanEval+ 62.12 (+3.4), MBPP 70.79 (+4.0), below plain majority voting on the pass matrix on both HumanEval sets. — [ACES, Table 2](https://arxiv.org/pdf/2604.03922)

**B4 (Bayesian selection with plausible tests), arXiv:2409.08692, ASE 2024 [full]**
- Assumptions: all correct solutions behave identically; solution and test correctness are independent random draws; at least one solution is correct; a prior that wrong solutions rarely pass wrong tests (θ0 small). — [B4](https://ar5iv.labs.arxiv.org/html/2409.08692)
- Theory on the heuristics:
  - MaxPass (pick what passes most tests) converges to accuracy 0 as the number of wrong solutions grows.
  - CodeT's error converges to 0 with more samples only if the correct-solution probability is high enough; otherwise it converges to 1. The paper's summary is that CodeT "requires a sufficient high correct probability of code solutions".
  - [B4](https://ar5iv.labs.arxiv.org/html/2409.08692)
- The authors name our failure as a limitation: when the model misreads a problem, wrong tests may match wrong solutions, which violates the θ0 prior; two wrong solutions with similar structure may have positively correlated pass patterns, which violates independence. Dependence is left to future work. — [B4, §6.1](https://ar5iv.labs.arxiv.org/html/2409.08692)
- Pass@1 on the paper's "discriminative" and "hard" problem subsets (random / MaxPass / MBR-exec / CodeT / B4 best variant):
  - CodeLlama-7B-Python, HumanEval discriminative: 34.1 / 40.6 / 52.6 / 61.7 / 64.8. Hard: 15.8 / 24.5 / 30.8 / 44.1 / 48.6.
  - DeepSeek-Coder-6.7B-Instruct, HumanEval discriminative: 65.3 / 58.2 / 80.4 / 79.2 / 80.5. Hard: 24.7 / 33.7 / 35.0 / 30.6 / 35.5 (the other two B4 settings score 31.3).
  - CodeGen-16B, HumanEval hard: 13.0 / 11.1 / 21.0 / 31.4 / 40.8.
  - Average gain over CodeT: +6.1 to +7.5% on discriminative, +10.1 to +12.0% on hard. These subsets exclude problems where selection cannot matter, so the numbers are not whole-benchmark pass@1.
  - [B4, Table 1](https://ar5iv.labs.arxiv.org/html/2409.08692)

**MPSC (multi-perspective self-consistency), arXiv:2309.17272, ACL 2024 [abs]**
- Its motivation is exactly the unreliable-verifier problem: earlier methods assume generated verification properties are more reliable than the solutions, which "may not hold". It builds a 3-partite graph over solutions, specifications and test cases from the same model and scores inter- and intra-consistency. Reported gains with ChatGPT: +15.91% HumanEval, +6.43% MBPP, +9.37% CodeContests. — [MPSC](https://arxiv.org/abs/2309.17272)
- Independent re-run with shared GPT-3.5-Turbo candidates: MPSC (uniform variant) 74.17 on HumanEval, 65.05 on HumanEval+, 69.34 on MBPP, which is below simple majority voting (80.49 / 69.51) on the two HumanEval sets and below CodeT (78.05 / 67.87 / 71.90) on all three. — [ACES, Table 2](https://arxiv.org/pdf/2604.03922)

**ACES ("Who tests the tests?"), arXiv:2604.03922 [full]**
- Weights each generated test by leave-one-out AUC: does the held-out test agree with the ranking induced by the other tests. Its only assumption is that the average discriminative power of the test pool is positive. It uses about 200 candidates and 500 tests per task from GPT-3.5-Turbo. — [ACES](https://arxiv.org/pdf/2604.03922)
- Pass@1 (GPT-3.5-Turbo direct 68.38 / 58.75 / 66.80 on HumanEval / HumanEval+ / MBPP): CodeT 78.05 / 67.87 / 71.90; majority voting 80.49 / 69.51 / 68.62; ACES-O 84.15 / 74.39 / 72.37; DS3 (adds static analysis) 81.71 / 72.56 / 75.88; ACES-C + DS3 85.37 / 77.44 / 76.11. — [ACES, Table 2](https://arxiv.org/pdf/2604.03922)
- The criterion is internal to the pass matrix. A test that agrees with the majority ranking is treated as informative, so a test pool whose average leans toward a shared misreading falls outside the method's assumption (this is my reading of Assumption 4, see Inferences).

**LEVER, arXiv:2302.08468, ICML 2023 [full]**
- Trains a small verifier (T5-large for MBPP, about 0.5% of generator size) on the task text, the program and its execution result, with labels from gold execution results (378 MBPP training examples; 250 still gives gains). It reranks by verifier score × generation probability, summed over programs with the same execution result. — [LEVER](https://ar5iv.labs.arxiv.org/html/2302.08468)
- MBPP, code-davinci-002: greedy 62.0, MBR-exec 63.0, Coder-Reviewer 66.9, LEVER 68.9. Removing execution results costs 5.6 points on MBPP. InCoder-6B and CodeGen-16B results are for Spider and GSM8k, not MBPP: without execution InCoder drops 54.1 → 48.5 on Spider. — [LEVER](https://ar5iv.labs.arxiv.org/html/2302.08468)
- A verifier trained on one model's samples transfers to another (Codex-trained verifier on InCoder, Spider: 46.4 vs 41.2 baseline), but not always (−2.1 on GSM8k in one direction). — [LEVER](https://ar5iv.labs.arxiv.org/html/2302.08468)

**CodeRanker and Coder-Reviewer [snippet only]**
- CodeRanker (arXiv:2206.03865, NeurIPS 2022) trains a ranker to predict error types without executing; its authors state it is not sound (it can call a correct program wrong and the reverse). It was evaluated on Codex, GPT-J, GPT-Neo 1.3B and 125M. — [CodeRanker](https://arxiv.org/pdf/2206.03865)
- Coder-Reviewer (arXiv:2211.16490, ICML 2023) multiplies p(code | task) by p(task | code), with up to 17% absolute gain over coder-only reranking. Both terms come from the same model. — [Coder-Reviewer](https://arxiv.org/abs/2211.16490v1)

**Semantic Voting, arXiv:2605.08680 [full; large models only: Gemini 3.1 Pro, 3 Flash, 3.1 Flash Lite]**
- 18 configurations on HumanEval+ and MBPP+, N=50. Once candidates are executed on good inputs, the aggregation rule does not matter: fingerprint clustering, weighted voting and MBR-exec are statistically indistinguishable (p > 0.05 in all 18). — [Semantic Voting](https://arxiv.org/pdf/2605.08680)
- Input quality matters more: LLM "sketch" inputs beat direct LLM inputs by 0.6 to 2.1 pp and random fuzzing or example-only inputs by up to 11.3 pp. All-or-nothing output-pattern voting (drop any candidate that crashes on any input) is 19 to 52 pp worse than the best execution selector and below taking the first valid sample. — [Semantic Voting](https://arxiv.org/pdf/2605.08680)
- Selection failures are systematic: 119 selection errors fall on 52 unique problems, and 34 problems recur in at least 2 configurations. Failed problems have a mean largest-cluster size of 25.6 of 50, against 38 to 48 normally. Greedy decoding gets 88 of the 119 right. The authors call "the correct solution exists but is not the plurality behavior" a limitation "common to all consensus-based selection". — [Semantic Voting, §5.4](https://arxiv.org/pdf/2605.08680)

**Selection Without Signal, arXiv:2606.16999 [full; single-author preprint; Qwen2.5-Coder-0.5B/1.5B, DeepSeek-Coder-1.3B]**
- 26 post-hoc operators on frozen small models. All five selection operators, including MBR-exec, embedding medoid and metamorphic selection, are "null (ties BoN)". At k=8 the realisable consensus selector gains at most +3 tasks in any cell, never significant (p ≥ 0.25). — [Selection Without Signal](https://arxiv.org/html/2606.16999)
- Tasks solved, baseline / consensus / oracle: HumanEval+ Qwen-1.5B 126 / 127 / 133, Qwen-0.5B 114 / 116 / 120; MBPP+ Qwen-1.5B 259 / 260 / 275, Qwen-0.5B 199 / 202 / 216. — [Selection Without Signal](https://arxiv.org/html/2606.16999)
- Coverage dominates: on 30 held-out hard tasks, 16 still had no correct candidate at k=16. Version-space elimination gained 2 tasks but wrongly eliminated 47 of 170 hidden-correct candidates (0.28). A behaviour-differential signal predicted hidden failure at AUC 0.798 yet changed nothing at deployment. — [Selection Without Signal](https://arxiv.org/html/2606.16999)
- The study did not observe a wrong consensus majority in its engineered traps (0 of 26 opportunities, upper bound about 11%). This conflicts in emphasis with CodeT's and Semantic Voting's failure analyses; the engineered benchmark is self-authored and tiny, so I weight it lower.

### Inferences
- From CodeT's failure analysis, roughly 53 × 0.8 ≈ 42 of 164 HumanEval problems (about 26%) had a correct sample in the pool that lost to a larger group built on a shared misreading, for code-cushman-001. This is the largest published estimate I found of the "agreement high but wrong" rate, and it is for an old, weak model with 100 samples.
- Our 4-sample pool with MBR-exec is in the regime B4 warns about: we only sample after c0 failed a self-test, so the per-sample correct probability on those tasks is below the model's average. CodeT-style counting is at its weakest there, and B4's or ACES's priors are not much help with 4 programs and a handful of tests (both were evaluated with on the order of 100 candidates and 100 to 500 tests).
- Semantic Voting's "greedy rescues 88 of 119 consensus errors" supports the Keep default: when plurality and the first answer disagree, the first answer is often the right one. This is a large-model result; it should be checked on our logs (how often c0 is correct when the plurality of fresh samples disagrees with it).
- The CodeT clustering column (AlphaCode-C) shows that agreement without expected outputs can go below baseline on a mid-size model. Our pick step is of this kind; the switch gate is what adds expected-output evidence.
- ACES and B4 both improve how the pass matrix is read, but neither brings in evidence from outside the model. If the pool's majority shares a misreading, leave-one-out agreement will label the misreading-consistent tests "informative".

### Gaps
- I did not read the AlphaCode paper itself; its clustering is represented only through CodeT's AlphaCode-C baseline. I also did not locate the paper titled "Selecting code with unreliable tests" under that name; B4 ("plausible solutions with plausible tests") and ACES are the closest matches I verified.
- CodeRanker and Coder-Reviewer small-model numbers were not verified from the papers.
- No selector paper I read reports results for a 7 to 9B model with fewer than 10 candidates. B4's 6.7B and 7B results use large candidate and test pools.
- B4's exact definitions of "discriminative" and "hard" subsets were not re-read; quote the table with that caveat.
- DS3 (AAAI 2026, static analysis added to consensus) appears only via ACES's table and a search snippet.

## Q2. How often are LLM-written tests wrong, and are test errors tied to code errors from the same model?

### Takeaway
A 7B coder gets a single expected output right about 77 to 85% of the time, and a 10-test suite fully right only about 44% of the time. Showing the model code while it writes tests pulls the tests toward that code's behaviour, including its bugs. I found no paper that measures, on natural (non-injected) tasks, how often a model's tests encode the same misreading as its code; the closest are CodeT's failure analysis and the Verification Trap paper already in our notes.

### Cited Findings
- Self-generated test accuracy, 10 tests per task, written from the task text (input valid / output correct / whole suite correct):
  - Qwen2.5-Coder-7B-Instruct: HumanEval 97.19% / 84.85% / 44.50%; MBPP 94.35% / 77.33% / 44.44%.
  - GPT-4o: HumanEval 97.63% / 89.77% / 59.15%; MBPP 94.81% / 85.60% / 58.73%.
  - LLaMA-3-70B: HumanEval 94.53% / 84.69% / 49.39%.
  - More tests make the suite worse: GPT-4o HumanEval suite accuracy 59.15% → 52.44% → 48.17% at 10 / 15 / 20 tests.
  - [Revisit Self-Debugging with Self-Generated Tests, arXiv:2501.12793](https://arxiv.org/html/2501.12793v1) [full]
- Consequence for repair loops: on HumanEval and MBPP, self-testing is "more likely to result in false negative labels than true negative ones", i.e. a failed self-test more often means a wrong test than wrong code. Post-execution self-debugging then lowers pass rates: Claude-3.5-Sonnet HumanEval 94.5 → 87.2, LLaMA-3-70B HumanEval+ 73.8 → 65.2. On LiveCodeBench the pattern differs and gains are inconsistent. — [arXiv:2501.12793](https://arxiv.org/html/2501.12793v1)
- Misleading tests in a large pool (GPT-3.5-Turbo, about 500 tests per task): tests that favour incorrect code over correct code make up 18.8% of tests on HumanEval and 26.3% on MBPP. — [ACES, arXiv:2604.03922](https://arxiv.org/pdf/2604.03922) [full]
- Self-written tests as a ranker of code (10 tests, task text only, about 5 scored solutions per problem), top-1 accuracy: Qwen2.5-Coder-7B-Instruct 71.2 on HE-R+ and 60.1 on MBPP-R+; Llama-3.1-8B 55.9 and 48.5; Qwen2.5-Coder-32B 79.1 and 68.5; o3-mini 88.2 and 79.9. Giving the test writer an incorrect solution substantially degrades it, because models adhere to the provided code (figure only, no number in text). — [Scoring Verifiers, arXiv:2502.13820](https://arxiv.org/html/2502.13820v1) [full]
- Code in the prompt contaminates tests (11 models, HumanEval/MBPP/APPS): with task description plus correct code, test accuracy is 80.4%; with incorrect code it drops to 57.1%, and bug detection from 87.4% to 75.0%. Tests written against incorrect code pass faulty implementations more often (pass rate 24% higher than tests written against correct code). Most incorrect tests are wrong oracles, not wrong inputs. — [Measuring the Influence of Incorrect Code on Test Generation, arXiv:2409.09464](https://arxiv.org/pdf/2409.09464v3) [full]
- Same paper, own code vs other code: the accuracy drop is smaller when the incorrect code is the model's own (8.5% average) than when it is external (17.1%). The authors read this as models being "less misled by self-generated code". — [arXiv:2409.09464](https://arxiv.org/pdf/2409.09464v3)
- Oracles follow the implementation: for GPT-3.5-turbo on Java, "LLMs are prone to generate test oracles that capture the actual program implementation rather than the expected one"; accuracy at classifying correct assertions falls by 8.4 to 9.5 points when the code is buggy. — [Konstantinou et al., arXiv:2410.21136](https://arxiv.org/html/2410.21136v1) [full]
- CodeT measured "toxic" tests (a generated solution passes, the canonical solution fails) per model, but only as a figure; it states Codex tests are much more accurate and less toxic than InCoder's or CodeGen's. — [CodeT](https://ar5iv.labs.arxiv.org/html/2207.10397)
- [snippet only] Nexus reports that about 89% of failing LLM-generated tests on HumanEval are oracle errors, not invalid inputs. — [Nexus, arXiv:2510.26423](https://arxiv.org/pdf/2510.26423). AID reports that LLM-generated program variants tend to share defects with the program under test, and that directly generated bug-revealing tests can have precision as low as 6.3%. — [AID, arXiv:2404.10304](https://ar5iv.labs.arxiv.org/html/2404.10304)

### Inferences
- With one self-written test per task and a per-assertion accuracy near 0.77 to 0.85 (Qwen2.5-Coder-7B), roughly 15 to 23% of our self-tests would have a wrong expected output if our model behaves similarly. On tasks where c0 is in fact correct, that is the false-alarm rate of the Keep-or-Switch trigger. Since most c0 are correct on HumanEval/MBPP, false alarms are likely a large share, possibly the majority, of triggered cases. This matches 2501.12793's "false negatives more likely than true negatives" and should be measured directly on our logs.
- The "own code misleads less" finding has a second reading that the authors do not draw: if the model's tests from the task text alone already agree with its own wrong code, adding that code changes little. Under that reading the result is indirect evidence that test errors and code errors from one model are correlated. I could not find a paper that separates the two readings.
- Our design choice to show the predictor only the task text is supported by three independent studies (2409.09464, 2502.13820, 2410.21136): showing the code makes the oracle follow the code.
- Asking for more self-tests does not converge on a clean suite; suite-level accuracy falls as tests are added. Any rule of the form "must pass all self-tests" gets stricter and noisier together.

### Gaps
- No paper found that reports, for natural tasks, P(test encodes misreading | code encodes misreading) for the same model. The Verification Trap paper (in our earlier notes) measures it under injected false premises only.
- 2501.12793's false-positive and false-negative rates per model are in a figure; I have no numbers.
- "The Program Testing Ability of LLMs for Code" (Xiong, Guo, Chen; EMNLP 2024 Industry) compares self-generated and cross-generated tests on small models, but I could only read its abstract (+11.77% over GPT-3.5-turbo and +4.22% over prior state of the art on HumanEval+ from better test use). — [ACL Anthology](https://aclanthology.org/2024.emnlp-industry.3.pdf)

## Q3. Correlated errors: samples of one model vs different models, and how much a second different model helps

### Takeaway
Errors are correlated across models as well as within one, so a second model is a partial fix, not an independent witness. The only code-specific numbers I found say cross-model judge panels fail together about 5 times more often than independence predicts, and that sending a disagreement to execution beats sending it to another model. The clearest positive result for a different model is old: giving weak models a stronger model's tests added 6 to 16 points under CodeT.

### Cited Findings
- Different model as test writer (the solver's own samples kept): CodeT with code-davinci-002's tests instead of own tests gives InCoder-6B +6.2 on HumanEval and +15.9 on MBPP, CodeGen-16B +11.0 and +10.5, code-cushman-001 +2.6 and +4.3, code-davinci-001 +1.8 and +2.4. The test writer here is stronger, not merely different. — [CodeT, Table 4](https://ar5iv.labs.arxiv.org/html/2207.10397) [full]
- Cross-model judges on code and proofs (NeurIPS 2026 workshop paper, single author, abstract page only): 1,152 judgments from six model families; a cross-model trio has 17.0% joint failure against a 3.0% independence estimate. In a 47-repository study cross-model joint failure is 19.2%; a six-model panel lowers it to 8.5%, still five times its independence estimate. — [Three Agents Are Not Three Verifiers](https://neurips.cc/virtual/2026/171491) [abs]
- Same paper: routing disagreements to pytest accepted 8.5% of wrong and 78.9% of correct changes; routing them to another model accepted 13.6% of wrong and 45.1% of correct. Candidates optimised against three repeated judgments were accepted-but-wrong 55.0% of the time. — [Three Agents Are Not Three Verifiers](https://neurips.cc/virtual/2026/171491) [abs]
- General (not code): across 349 and 71 models on MMLU-style questions, two models that are both wrong pick the same wrong answer 60% of the time on Helm (chance 33%) and 42.3% on the HuggingFace leaderboard (chance about 12%). 100% and 97.5% of model pairs are above chance. Same company and same architecture raise agreement; more accurate models have more correlated errors. An LLM judge inflates the accuracy of models similar to it. — [Correlated Errors in Large Language Models, arXiv:2506.07962, ICML 2025](https://arxiv.org/html/2506.07962v1) [full]
- General (not code): polling-style aggregation at 25× the cost of one sample gives no consistent gain where no external verifier exists and often amplifies shared misconceptions; models predict what other models will say better than what is true. The abstract names code as a domain where an external verifier exists, i.e. where scaling does help. — [Consensus is Not Verification, arXiv:2603.06612](https://arxiv.org/abs/2603.06612) [abs]
- A learned verifier transfers across generators only sometimes (LEVER: Codex-trained verifier helps InCoder and CodeGen on Spider, hurts in one GSM8k direction). — [LEVER](https://ar5iv.labs.arxiv.org/html/2302.08468) [full]
- Within one model, structure makes wrong samples correlated: B4 notes two wrong solutions with similar structure and error type may have positively correlated pass patterns. — [B4, §6.1](https://ar5iv.labs.arxiv.org/html/2409.08692) [full]

### Inferences
- If the team ever relaxes the one-model rule, the evidence points to where a second model pays most: as the writer of expected outputs (the test or prediction role), not as a second judge of finished code. CodeT's swap is the only verified code result and the helper there was much stronger; expect less from a second 7 to 9B model of similar quality, and less again from the same family (Qwen-on-Qwen), given 2506.07962's same-company effect and the earlier note's 2512.02304 result.
- The pytest-versus-model routing result generalises our design: when two candidates disagree, the useful next step is an executable check on the disagreement, not another opinion. Our gate does execute, but its expected values still come from the model, so it sits between the two arms.
- "Correlated but not identical" is the practical summary. A different model lowers shared-misreading risk by a factor, not to zero; a panel of 6 still fails together 5× more than independence predicts.

### Gaps
- I found no paper that measures the gain from a second, different, similarly small model (for example DeepSeek-Coder-6.7B checking Qwen2.5-Coder-7B) as test writer or switch verifier on HumanEval/MBPP. This is a gap in the literature as far as I could search, and a cheap experiment for us.
- No code-generation counterpart of 2506.07962 (pairwise "same wrong behaviour" rates across code models on the same tasks) was found.
- The Three Agents paper has no arXiv ID on its NeurIPS page and I did not read the full text; its same-model baseline is not on the page.

## Q4. Can confidence (logprobs, agreement, semantic or functional entropy) tell when all samples are wrong?

### Takeaway
Behaviour-cluster agreement is the best available confidence signal for code (AUROC about 0.83 to 0.87 on Python, against about 0.77 to 0.80 for token-probability measures and near chance for text-style semantic entropy), and it supports abstention with very few wrong answers. It cannot detect a consistent misreading by construction: in the one study that audited its high-confidence errors, every one was a prompt misunderstanding. All of these results are on large or closed models; I found none on models of 15B or less.

### Cited Findings
- Functional clustering (GPT-4o, Claude-3-Haiku; inputs written by GPT-4o, no expected outputs): confidence = share of samples in the largest behaviour cluster; abstain below a threshold.
  - LiveCodeBench: error among returned answers falls from about 65% to 2% while answering 36.8% of tasks; at the strictest threshold it answers 15.6% of tasks with zero observed errors. Below confidence 0.34 wrong answers dominate; above 0.57 no errors were seen.
  - HumanEval (GPT-4o): four tasks above threshold were wrong, and "every one of them stems from a prompt misunderstanding rather than a hallucinated bug".
  - Residual errors overall "originate from semantic misunderstanding", of the prompt (missed constraint) or of the algorithm; missed-constraint variants "can persist into medium-confidence clusters".
  - [Ravuri and Amarasinghe, arXiv:2506.11021](https://arxiv.org/html/2506.11021v1) [full]
- Functional entropy (GPT-4o, GPT-4o-mini, three Gemini 2.5 models; no open-weight models): AUROC for predicting correctness on LiveCodeBench Python is 0.826 to 0.867 for functional-equivalence measures, 0.766 to 0.797 for minimum token negentropy, 0.752 to 0.830 for P(True), 0.597 to 0.795 for verbalised confidence. NLI-based semantic entropy is near chance (0.50 to 0.53 on Python). On Java (MultiPL-E, translated MBPP) functional measures drop to 0.62 to 0.70. — [Functional Entropy, arXiv:2605.28500](https://arxiv.org/html/2605.28500) [full]
- Symbolic-execution clustering (DeepSeek-R1, gpt-3.5-turbo-instruct, Claude-3.7-Sonnet; LiveCodeBench, 5 samples per task): entropy over symbolic clusters correlates with correctness at r = −0.40 to −0.56; token probability at r = 0.09 to 0.18, mostly not significant. An abstention policy reaches 77.8 to 84.6% accuracy with a reported false-positive rate of 0.01 to 0.02%, against 21.4 to 26.8% false positives for token probability. The paper does not discuss consistently wrong clusters. — [Sharma and David, arXiv:2502.11620](https://arxiv.org/html/2502.11620v3) [full]
- Raw confidence is poorly calibrated on function synthesis (GPT-3.5, Codex, CodeGen2): on HumanEval, GPT-3.5 average token probability has Brier skill −0.18 and ECE 0.23; asking the model true/false −0.47 and 0.37; verbalised −0.24 and 0.22. Platt scaling lifts skill to about +0.11 to +0.15 but needs roughly 64 or more labelled examples; CodeGen2 stays near zero skill even after scaling. — [Calibration and Correctness of Language Models for Code, arXiv:2402.02047, ICSE 2025](https://arxiv.org/html/2402.02047v4) [full]
- On tiny models, a signal can predict failure and still not help: a behaviour-differential probe reached AUC 0.798 for hidden failure with zero change in outcomes when deployed, and an embedding probe scored AUC 0.479 for hidden correctness among candidates that already pass visible tests (0.985 for predicting visible passing). — [Selection Without Signal, arXiv:2606.16999](https://arxiv.org/html/2606.16999) [full]
- With large models and good inputs, consensus selection errors are few (1.5 to 2.7% of tasks) but concentrated: failed problems show a smaller largest cluster (mean 25.6 of 50 against 38 to 48). — [Semantic Voting, arXiv:2605.08680](https://arxiv.org/pdf/2605.08680) [full]
- [snippet only] An ensemble-based study compares predictive and semantic entropy with ensembles and runs selective generation under strict false-positive limits. — [arXiv:2603.27098](https://arxiv.org/pdf/2603.27098)

### Inferences
- Agreement-based confidence separates "the model is guessing" (many clusters) from "the model is settled" (one cluster). It gives no information about whether the settled reading is right. The functional-clustering audit shows that once random bugs are filtered out, the errors left are exactly shared misreadings. So for our weakness the answer to "can confidence tell when all samples are wrong" is: yes when they are wrong in different ways, no when they are wrong in the same way.
- A usable part remains. Low agreement among the 4 fresh samples (no cluster of 2 or more, or the largest cluster well below the pool) is a cheap abstain signal: keep c0. Semantic Voting's smaller largest-cluster size on failed problems and the 0.34 / 0.57 thresholds in 2506.11021 both say cluster share carries signal, though their thresholds come from 50 to 100 samples and large models and will not transfer to 4 samples as numbers.
- Token logprobs from Ollama are not worth building on for function-level correctness: the best case in the literature is small positive skill after Platt scaling with 64+ labelled tasks, and labels are what we lack by design (hidden tests are never used for selection).

### Gaps
- No calibration or abstention study on HumanEval/MBPP with a model of 15B or less was found. All AUROC and abstention numbers above are for large or closed models, mostly on LiveCodeBench.
- No paper reports the fraction of tasks where all samples of a small model share one wrong behaviour. Closest: CodeT's 53/164 analysis (a correct sample existed) and Selection Without Signal's coverage numbers (16 of 30 hard tasks had no correct sample at k=16).
- Appendix calibration tables (ECE, Brier) for 2605.28500 were not read.

## Q5. Which techniques draw on evidence that is NOT more samples from the same model reading the same prompt?

### Takeaway
Published oracle-free methods fall into three groups: same model and same prompt (most of them), same model asked a different question, and evidence from outside the model. Only the third group is shown to remove shared-misreading errors, and its members need something we have ruled out (labels, a second model) or something we already have for free (the docstring's examples, which earlier notes cover).

### Cited Findings
Classification of the evidence source, from each paper's own method description:

| Technique | Evidence used to choose | Same model, same task text? | Source |
|---|---|---|---|
| Self-consistency / output-pattern majority vote | Agreement among samples | Yes | [2605.08680](https://arxiv.org/pdf/2605.08680) |
| MBR-exec, AlphaCode-style clustering, Semantic Voting, functional clustering | Agreement of sample behaviour on inputs (inputs model-written or fuzzed) | Yes for programs; inputs carry no expected output | [2204.11454](https://arxiv.org/abs/2204.11454), [2506.11021](https://arxiv.org/html/2506.11021v1) |
| CodeT, B4, ACES | Pass matrix of model code × model tests | Yes (both sides) | [2207.10397](https://ar5iv.labs.arxiv.org/html/2207.10397), [2409.08692](https://ar5iv.labs.arxiv.org/html/2409.08692), [2604.03922](https://arxiv.org/pdf/2604.03922) |
| MPSC | Solutions, specifications and tests from one model | Yes; a different output form of the same reading | [2309.17272](https://arxiv.org/abs/2309.17272) |
| Coder-Reviewer | p(task given code) from the same model | Yes; reversed direction | [2211.16490](https://arxiv.org/abs/2211.16490v1) |
| Keep-or-Switch gate (ours) | Model's output predictions from task text | Yes; a different question | n/a |
| CodeT with another model's tests | Tests from a different, stronger model | No | [2207.10397 Table 4](https://ar5iv.labs.arxiv.org/html/2207.10397) |
| LEVER, CodeRanker | A verifier trained on gold execution labels | No (labels are external), but needs training data | [2302.08468](https://ar5iv.labs.arxiv.org/html/2302.08468), [2206.03865](https://arxiv.org/pdf/2206.03865) |
| DS3 | Consensus plus static-analysis signals | Partly (static analysis is model-free) | [ACES Table 2](https://arxiv.org/pdf/2604.03922) |
| Routing disagreements to pytest | Execution of existing tests | No | [Three Agents](https://neurips.cc/virtual/2026/171491) |
| Property-oriented feedback (PGS) | Model-written high-level properties, checked by execution with minimal counterexamples | Same model; different question | [2506.18315](https://arxiv.org/abs/2506.18315) |

- Gains attached to the non-same-model rows: stronger-model tests +6.2 to +15.9 pass@1 for InCoder-6B and CodeGen-16B (CodeT Table 4); LEVER +6.9 over greedy on MBPP with code-davinci-002; DS3 +9.1 on MBPP over GPT-3.5 direct where pure pass-matrix methods give +1.8 to +5.6 (ACES Table 2); pytest routing accepts 8.5% of wrong changes against 13.6% for a second model. — sources as in the table.
- PGS reports up to 13.4% pass@1 improvement over other test-driven refinement methods and a fix rate above 64% on initially failed problems, by checking properties (for example "output is non-decreasing") in place of exact input-output pairs. Models and benchmarks are not named in the abstract. — [PGS, arXiv:2506.18315](https://arxiv.org/abs/2506.18315) [abs]
- Input quality is itself a lever inside the same-model group: better-targeted inputs moved pass@1 by up to 11.3 pp while the aggregation rule moved it by under 1.4 pp. — [Semantic Voting](https://arxiv.org/pdf/2605.08680)

### Inferences
- Under our constraints (one model, no hidden tests for selection, no training), the external-evidence rows reduce to: (1) the docstring's own examples, executed; (2) model-free program facts such as crashes, type errors, non-termination and static checks, as DS3 uses; (3) properties that execution can check without an exact expected value. Everything else we can build is "same model, different question", which the Verification Trap results in the earlier note say recovers part of the loss, not all.
- Model-free signals are underused in our gate. A challenger that raises on a docstring-style input, or returns a different type from the examples, can be vetoed with no model call; DS3's MBPP result suggests such signals add where pass-matrix reweighting has run out.
- A misreading shared by c0's replacements, the predictions and any model-built answer key cannot be detected by any same-model method listed here. The honest design goal is to bound its cost: abstain (keep c0) unless evidence is strong, and report the residual rate. The functional-clustering paper is the model for that framing: it claims removal of random errors and states plainly that misreadings remain.
- The one experiment the literature leaves open and that would answer our question directly is small: replace only the predictor (or only the test writer) with a different 7 to 9B model and count harmful switches against the single-model run on the same tasks.

### Gaps
- I did not find the phrase or paper behind "cycle of self-deception" for property-based testing; the PGS abstract does not use it, and I did not read its full text.
- No published comparison places docstring-example gating, static signals and same-model prediction side by side on HumanEval/MBPP for a small model.
- Several 2026 arXiv IDs cited here (2604.03922, 2605.08680, 2605.28500, 2606.16999) are preprints; 2606.16999 is single-author and partly on a self-authored benchmark.
