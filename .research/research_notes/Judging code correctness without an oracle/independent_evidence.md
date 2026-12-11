# Evidence for judging LLM-generated code that is independent of "the same model writing another program from the same prompt"

Scope: one ~9B local model in every role, HumanEval/MBPP, sandboxed execution, no human, hidden tests for scoring only. This note extends `example_grounded.md` and `verification_limits.md` and does not repeat their content (μFiX, SpecFix, Specine, TiCoder, ClarifyGPT, CRUXEval, CodeMind, nl2postcond, RoundTrip, Verification Trap are covered there). Tags: **[small]** = result includes a 6-9B open model; **[big-only]** = shown only on GPT-4-class or 30B+ models; **[snippet]** = seen in a search result or abstract only, not read in full.

## 1. The model as output predictor: how accurate is f(x) predicted from the task text, and are those errors less tied to code errors than extra code samples are?

### Takeaway
On HumanEval/MBPP-level tasks a 7B model predicts the expected output from the task text correctly in about 77-85% of individual cases, but only about 44% of its test suites are fully correct, and feeding those predictions back as verdicts lowers pass rates on these benchmarks. The decoupling is real but conditional: predictions made from the task text alone are much more accurate than predictions made after seeing (wrong) code, which drift toward what the code does.

### Cited Findings
- **Per-case accuracy of self-generated test outputs, written from the task description [small].** Qwen2.5-Coder-7B-Instruct: HumanEval input accuracy 97.19%, output accuracy 84.85%, whole-suite accuracy 44.50%; MBPP 94.35% / 77.33% / 44.44%. GPT-4o: HumanEval output 89.77%, suite 59.15%; MBPP output 85.60%, suite 58.73%. Suite accuracy falls as tests are added (GPT-4o HumanEval 59.15% → 48.17% at 20 tests). — [Revisit Self-Debugging with Self-Generated Tests, arXiv:2501.12793](https://arxiv.org/html/2501.12793)
- **Using those predicted outputs as pass/fail verdicts hurts on easy benchmarks [small].** Qwen2.5-Coder-7B, one-pass → post-execution self-debugging with label feedback, iteration 1: HumanEval+ 81.7 → 78.0, MBPP+ 70.6 → 69.8; with detailed feedback HumanEval+ 81.7 → 76.2, MBPP+ 70.6 → 68.0. LLaMA-3-70B: HumanEval+ 73.8 → 65.2. The paper attributes the loss to wrong predicted outputs flagging correct programs. It reports gains only for GPT-4o on LiveCodeBench (46.0 → 49.3), where the baseline is low enough that a "fail" label is more often true. — [arXiv:2501.12793](https://arxiv.org/html/2501.12793)
- **Trace feedback without predicted outputs is safer [small].** In-execution debugging (no predicted expected output, only execution traces) gave Qwen2.5-Coder-7B HumanEval+ 81.7 → 82.3 and MBPP+ 70.6 → 72.0 after two iterations. — [arXiv:2501.12793](https://arxiv.org/html/2501.12793)
- **Test output prediction on harder (contest) tasks is poor for small models [small].** LiveCodeBench defines test output prediction as: given the natural-language problem and a test input, complete the assertion, with no implementation shown. Pass@1: CodeLlama-7b-Ins 15.30, CodeLlama-13b-Ins 24.40, DSCoder-6.7b-Ins 26.50, DSCoder-33b-Ins 28.30, MagiCoderS-DS-6.7B 27.10, GPT-4-0613 52.90, GPT-4-Turbo-2024-04-09 66.10, Claude-3-Opus 58.70. On code execution (code shown): DSCoder-6.7b-Ins 23.10 (23.80 with CoT), GPT-4-Turbo-2024-04-09 45.90 (83.80 with CoT). — [LiveCodeBench, arXiv:2403.07974](https://arxiv.org/html/2403.07974)
- **Across models, the skills move together.** Pass@1 correlations across LiveCodeBench scenarios are above 0.88 for all pairs; test output prediction vs code execution 0.96, generation vs execution 0.89. This is a model-level correlation, not a per-task one. — [arXiv:2403.07974](https://arxiv.org/html/2403.07974)
- **Whole-test accuracy without docstring examples.** On HumanEval with examples removed, the share of correct generated test cases: StarChat 37.44% (0-shot) / 41.10% (1-shot), CodeLlama 51.83% / 67.07%, GPT-3.5 65.98% / 74.02%, GPT-4 84.02% / 84.63%. On LeetCode-hard: CodeLlama 23.08% / 28.72%, GPT-4 58.97% / 57.95%. Assertion errors (wrong expected output) are the most common error type. Computing outputs with a Python interpreter instead of the model (TestChain) lifts GPT-4 from 84.63 to 90.24 on HumanEval and from 57.95 to 71.79 on LeetCode-hard; without the interpreter the LeetCode figure is 61.54. — [TestChain, arXiv:2404.13340](https://arxiv.org/html/2404.13340)
- **Seeing code couples the oracle to the code [small].** Eleven models including Llama-3-8B, CodeLlama-7B-Python, DeepSeek-Coder-6.7B and StarCoder2-7B. Test accuracy (test level / task level), pooled over models:

  | Dataset | Task text only | Text + correct code | Text + incorrect code |
  |---|---|---|---|
  | HumanEval | 78.3 / 52.3 | 80.4 / 48.8 | 57.1 / 31.3 |
  | MBPP | 71.9 / 56.8 | 75.4 / 52.1 | 46.3 / 30.4 |
  | APPS | 67.1 / 36.2 | 66.0 / 33.8 | 37.9 / 20.6 |

  Tests written next to incorrect code pass that incorrect code more often (HumanEval 41.5% vs 30.7%; average 34.8% vs 26.3%). Most wrong tests have wrong oracles, not wrong inputs. The paper also reports that self-generated code misleads less than external code (accuracy gap 8.5% vs 17.1% on average). — [Measuring the Influence of Incorrect Code on Test Generation, arXiv:2409.09464](https://arxiv.org/html/2409.09464v3)
- **Same direction on Java projects [big-only].** With the code visible, LLM oracle judgments are "derived towards the actual implementation rather than the desired one"; accuracy on correct assertions drops when the code is buggy (GPT-4o-mini 60.33% → 46.58%, DeepSeek V3 55.17% → 39.02%). Generating an oracle is more accurate than classifying one (GPT-4o-mini 76.98% vs 62.53%). Anonymizing names cuts classification accuracy by up to 15.4 points. — [Can we find bugs using LLM-generated oracles?, arXiv:2410.21136](https://arxiv.org/html/2410.21136)
- **Order matters [snippet].** Tests generated after faulty code detect fewer faults (14%) than tests generated independently of the code (25%). — [On the risk of coding before testing, arXiv:2607.05139](https://arxiv.org/abs/2607.05139)
- **A dissenting data point [snippet].** An ESEM 2026 study reports no difference between tests generated by the same LLM that wrote the code and by a different one; 99 of 247 faulty implementations were flagged only by manually written tests. — [LIPIcs.ESEM.2026.11](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.11/LIPIcs.ESEM.2026.11.pdf)
- **Checking is easier than writing, at least for a 32B reasoning model [big-only].** On 100 LiveCodeBench problems with DeepSeek-R1-Distill-32B: generation accuracy 63.0% vs verification accuracy 87.0% (93.0% after filtering); on hard problems 32.4% vs 76.5% (88.2%). — [PGS, arXiv:2506.18315](https://arxiv.org/html/2506.18315)
- **Selection systems avoid model-predicted outputs.** S* reports that "generated tests frequently fail to provide reliable outputs for grounding the selection" and instead executes candidates on synthesized inputs and has the model compare the real outputs. LiveCodeBench v4, N=8: Qwen2.5-Coder-7B public tests only 42.3, generated tests 42.3, LLM judge 42.3, S* 44.5; Qwen2.5-Coder-32B 54.6 / 57.8 / 55.5 / 58.3. — [S*, arXiv:2502.14382](https://arxiv.org/html/2502.14382)

### Inferences
- Our "7 of 11" result (correct output predicted where every program was wrong) matches the pattern in PGS Table 6 and in 2409.09464: predicting one concrete output from the text is easier than writing a general program, as long as the prediction is made without code in view. Eleven tasks is a small sample; the published per-case figure for a 7B model on these benchmarks is 77-85%, on inputs the model chose itself. Accuracy on disagreement inputs, which sit where readings differ, is likely lower. No paper measures that.
- If prediction errors were independent, a majority of 3 at p = 0.85 would be right 94% of the time (3p² − 2p³) and at p = 0.77, 87%. Suite accuracy of only 44% and the shared-misreading case in our own log say the errors are not independent, so these figures are upper bounds.
- The literature gives a clear rule for keeping the channel as independent as it can be: the predictor must see the task text and the input only, never a candidate program or its output. Every study that shows the code finds the oracle drifting toward the code.
- A predicted output is safer as a veto on switching than as a reason to repair. 2501.12793 shows that on benchmarks where the first answer is right about 80% of the time, acting on predicted-output failures loses more than it gains.
- No source measures the per-task correlation between "the model's spec-based prediction is wrong" and "the model's code is wrong", versus the correlation between two code samples. The claim that output prediction is less correlated than resampling is supported only indirectly (PGS Table 6, 2409.09464, our probe).

### Gaps
- No per-task error-correlation study (prediction vs code, same model). This is the single most useful number missing, and it can be measured on our own logs.
- LiveCodeBench test-output-prediction numbers for Qwen2.5/3-class 7-9B models were not found; the table read covers 2024 models.
- The ASE 2025 neurosymbolic-oracles study (llama, phi and qwen families, 13,866 Java oracles) could not be read (PDF not parsable). — [PDF](https://homes.cs.washington.edu/~mernst/pubs/neurosymbolic-oracles-ase2025.pdf)
- TOGA/TOGLL are fine-tuned, Java, and take code as input, so they were not pursued. — [TOGLL, arXiv:2405.03786](https://arxiv.org/html/2405.03786v2)
- A July 2026 preprint on oracles from business requirements without code was found but not read. — [arXiv:2607.10277](https://arxiv.org/pdf/2607.10277)

## 2. Properties and metamorphic relations written by the model: do they catch what predicted-output tests miss?

### Takeaway
Properties are a different question from "what is f(x)", and the one system built on them (PGS) beats example-test debugging on HumanEval and MBPP, but its smallest models are not 7-9B and its properties are filtered against public tests before use. A paraphrase-based metamorphic check on GPT-4 gives direct evidence that changing the prompt decorrelates samples: recall of wrong programs rose from 58.3% to 75.0% compared with resampling the same prompt.

### Cited Findings
- **PGS [big-only for the strongest results].** A Tester agent derives properties from the problem text, checks them against the public tests, synthesizes up to 64 inputs per round, and returns the property-violating counterexample with the fewest input tokens; up to 5 rounds, 5 candidate properties per round. Pass@1 baseline → best listed debugging baseline → PGS: DeepSeek-Coder-V2 HumanEval 76.2 → 86.6 → 89.0, MBPP 56.8 → 63.8 → 67.6; Qwen2.5-Coder HumanEval 87.8 → 92.7 → 94.5, MBPP 65.4 → 72.4 → 76.6. Model sizes for these two are not given in the text read. — [PGS, arXiv:2506.18315](https://arxiv.org/html/2506.18315)
- **PGS component ablation (LiveCodeBench, DeepSeek-R1-Distill-32B) [big-only].** Raw I/O feedback 64.4; + structural minimization 67.2; + property generation 68.5; + property check against public tests 71.6; + iterative refinement 76.5. Property generation alone adds 1.3 points; filtering properties against public tests adds 3.1. — [arXiv:2506.18315](https://arxiv.org/html/2506.18315)
- **PGS fix rate.** On HumanEval with DeepSeek-Coder-V2, the baseline fix rate plateaus at 23.1%, PGS reaches 53.8%, and the oracle ceiling is 76.9%. A smaller Tester (Qwen2.5-Coder) paired with the 32B generator costs little (HumanEval 96.8 vs 97.6, MBPP 86.6 vs 87.2). The paper states that generated properties may contain "hallucinations or logical flaws" and relies on public tests to filter them. — [arXiv:2506.18315](https://arxiv.org/html/2506.18315)
- **Property-based tests for library APIs [big-only].** With GPT-4, Gemini-1.5-Pro and Claude-3-Opus on 40 Python API methods, a valid and sound property-based test took 2.4 samples on average, and the best model produced correct tests for 21% of the properties extractable from the documentation. — [Can LLMs Write Good Property-Based Tests?, arXiv:2307.04346](https://arxiv.org/abs/2307.04346)
- **Metamorphic prompt testing [big-only].** The description is paraphrased (signature and examples untouched), programs are generated from each paraphrase, a fuzzer makes up to 20 inputs for the target, and the target is flagged if more than half of the paraphrase programs disagree on any input. GPT-4 on HumanEval (24 wrong programs), 5 prompts: recall 75.0%, false positive rate 8.6%, precision 60.0%. The no-paraphrase control (same prompt five times, same cross-check): recall 58.3%, false positive rate 7.1%, precision 56.5%. With 7 prompts precision falls to 52.9% and false positives rise to 11.4%. — [arXiv:2406.06864](https://arxiv.org/html/2406.06864v1)
- **Metamorphic spec mutation [snippet].** CodeMetaAgent uses metamorphic relations to rewrite the problem description and drive test generation; it reports up to 17% higher accuracy on HumanEval-Pro, MBPP-Pro and SWE-Bench-Lite with GPT-4o, Mistral Large, GPT-OSS and Qwen3-Coder. — [arXiv:2511.18249](https://arxiv.org/abs/2511.18249v1)

### Inferences
- A property never requires the model to compute an output, which is the step that fails most often (assertion errors dominate in TestChain and 2409.09464). Real execution computes the output; the property only has to be a true statement about the task. This is why properties are the natural complement to output prediction for a small model.
- Properties are weaker evidence than exact outputs. Many of our "convention the task never states" failures (return type, ordering, rounding, tie-breaking) satisfy every generic property. Properties will mostly catch real misreadings and gross errors, the 6-of-22 group, not the 11-of-22 group.
- A property written by the same model can encode the same misreading. PGS handles this by rejecting any property that the public tests violate; its ablation shows the filter is worth more than property generation itself. For us the docstring examples are that filter, which means MBPP (one example) gets a much weaker filter than HumanEval (mean 2.81).
- The paraphrase control in 2406.06864 is the cleanest published measurement that same-prompt resampling under-detects errors relative to a changed prompt (58.3% vs 75.0% recall), at a small cost in false positives. It is on GPT-4; whether a 9B model can paraphrase without changing meaning is untested.

### Gaps
- No property-based or metamorphic result on HumanEval+/MBPP+ with a 6-9B model was found.
- No study compares, on the same wrong programs, how many are caught by properties vs by predicted-output tests.
- PGS's property accuracy before filtering is not reported in the text read.

## 3. Docstring and public examples as free ground truth: how much of the pipeline gain comes from them?

### Takeaway
Public examples are the only evidence in our setting that is fully independent of the model, and several results show model-written tests add little or nothing beyond them for a 7B model. Published agent pipelines rarely isolate the public-test share, so the exact fraction is not established.

### Cited Findings
- **Public tests vs generated tests for a 7B model [small].** S* on LiveCodeBench v4 (N=8): Qwen2.5-Coder-7B scores 42.3 with public tests only and 42.3 after adding generated tests; only execution-grounded pairwise comparison adds anything (44.5). For the 32B model, generated tests add 3.2 points (54.6 → 57.8). — [S*, arXiv:2502.14382](https://arxiv.org/html/2502.14382)
- **Full S* gains for small models [small].** LiveCodeBench v2 Pass@1, zero-shot → majority vote → self-debugging → S*: Qwen2.5-Coder-7B 29.4 → 40.5 → 39.9 → 54.4; 14B 44.8 → 50.8 → 51.5 → 64.6. Oracle selection on CodeContests is only slightly above S* for the 7B model (12.1 vs 10.9), with a larger gap at 14B (27.9 vs 21.8). — [arXiv:2502.14382](https://arxiv.org/html/2502.14382)
- **CodeT removed the examples.** CodeT stripped the docstring examples from HumanEval prompts "to avoid exposing real test cases"; its appendix says scores rise substantially when the original context is kept, because real tests leak into test generation. CodeT pass@1 without examples: code-davinci-002 HumanEval 47.0 → 65.8, MBPP 58.1 → 67.7; InCoder-6B HumanEval 16.4 → 20.6; CodeGen-Mono-16B 29.7 → 36.7. — [CodeT, arXiv:2207.10397](https://ar5iv.labs.arxiv.org/html/2207.10397)
- **Test quality drives CodeT, and weak models write weak tests.** Giving the weaker models tests written by code-davinci-002 raised HumanEval pass@1 by 6.2 points (InCoder-6B) and 11.0 points (CodeGen-Mono-16B). Scoring by code-agreement count only vs test count only: code-cushman-001 41.2 vs 29.9; code-davinci-002 55.9 vs 58.4. For the weaker model, agreement among programs was the better signal and its own tests were the worse one. — [arXiv:2207.10397](https://ar5iv.labs.arxiv.org/html/2207.10397)
- **When agreement-based selection fails [small].** B4 shows that CodeT's score (solutions × tests in a consensus set) works when most solutions are correct and "struggles under the condition of few correct solutions"; MaxPass accuracy converges to 0 as incorrect solutions grow. B4 gains 6.1-7.5% relative over CodeT on average and 10.1-12.0% on problems where fewer than half the solutions are right; models include CodeLlama-7B-Python and DeepSeek-Coder-6.7B-Instruct. Its assumptions (independent samples, outcomes depending only on correctness) break when wrong solutions share failure patterns. — [B4, arXiv:2409.08692](https://arxiv.org/html/2409.08692)
- **AlphaCodium treats public tests as anchors.** It iterates on public tests first, then on AI-generated tests, and requires every fix to keep passing the tests already trusted, because "some AI-generated tests will be wrong". Pass@5 on CodeContests: DeepSeek-33B 7% → 20% (validation), 12% → 24% (test); GPT-4 19% → 44%, 12% → 29%. The paper gives no numeric ablation separating public-test iteration from generated-test iteration. — [AlphaCodium, arXiv:2401.08500](https://arxiv.org/html/2401.08500)
- **Public tests gate model-written evidence in PGS.** The property check against public tests is the second-largest single component (+3.1). — [arXiv:2506.18315](https://arxiv.org/html/2506.18315)

### Inferences
- For a 7-9B model the ranking of evidence quality that the sources support is: executed docstring examples, then agreement among executed programs, then model-predicted outputs or model-written tests. CodeT's cushman row and S*'s 7B row both show the third tier adding little for weaker models.
- Our finding that 3 of 4 HumanEval failures violate the docstring's own examples means the example gate should be applied before any vote. The anchor idea from AlphaCodium transfers directly: a proposal may never replace an answer that passes examples the proposal fails.
- B4's analysis explains our collapsed tasks: when no sample is correct, or wrong samples agree, consensus scoring has nothing to select, and better scoring rules cannot help.

### Gaps
- No paper reports the share of an agent pipeline's HumanEval/MBPP gain that comes from public tests alone. S* Table 3 is the closest and it is on LiveCodeBench.
- How often HumanEval/MBPP misreadings are consistent with all docstring examples is still unmeasured in the literature (also flagged in `verification_limits.md`).

## 4. Different-view generation: brute-force reference, another language, round-trip, formal checks

### Takeaway
A second view helps when it is easier to get right than the first (a brute-force oracle for an optimization problem) or when a prover checks it (Clover). On HumanEval/MBPP the direct solution usually is the brute-force solution, so this route offers little there, and all strong results are on GPT-4-class models.

### Cited Findings
- **Brute-force oracle [big-only].** ALGO has the model write a slow, exhaustive reference solution and uses it to produce expected outputs for candidate programs. Oracle correctness: 88.5% on LeetCode, 72% on CodeContests; verdict agreement with the online judge 75%. Agreement of test cases with the system judge on CodeContests rose from 57.39% (example tests) to 94.78% (ALGO tests). One-submission pass rates: Codex 0.70% → 5.60%, CodeT 2.10% → 5.60%. Gains plateau after about 30 test cases. Models: Codex, ChatGPT Code Interpreter. — [ALGO, arXiv:2305.14591](https://ar5iv.labs.arxiv.org/html/2305.14591)
- **Another programming language [snippet, abstract only].** MPLE generates the solution in several languages and combines them, treating each language as a "weak expert"; the abstract reports up to 17.92% improvement on HumanEval/HumanEval-plus and 96.25% on HumanEval with reflection and tree search. Models are not named in the abstract. — [MPLE, arXiv:2409.04114](https://arxiv.org/abs/2409.04114)
- **Closed-loop consistency with a verifier [big-only, Dafny].** Clover checks consistency among code, docstring and formal annotations. On CloverBench (textbook-level Dafny programs) it accepts up to 87% of correct instances with no false positives on adversarial incorrect ones, and found 6 incorrect programs in MBPP-DFY-50. — [Clover, arXiv:2310.17807](https://arxiv.org/abs/2310.17807)
- **Changing the prompt text changes the samples [big-only].** Paraphrased-prompt programs detect 75.0% of wrong GPT-4 programs vs 58.3% for same-prompt programs. — [arXiv:2406.06864](https://arxiv.org/html/2406.06864v1)

### Inferences
- ALGO's premise is that the oracle is easier than the solution. Its own numbers show the premise weakening with difficulty (88.5% → 72%). On HumanEval/MBPP, where failures are misreadings and unstated conventions and not algorithmic difficulty, a "naive reference" written from the same text inherits the same reading. It is another code sample under a different name.
- Views that change what the model reads (paraphrase, rewritten spec, a restated rule list) have measured decorrelation. Views that change only what the model writes (another language, a slower algorithm) have no HumanEval-level evidence of decorrelating misreadings.
- Clover-style checking needs a verifier and formal annotations that a 9B model is unlikely to write reliably. No Python or small-model result exists. The executable-postcondition form (nl2postcond, in `verification_limits.md`) is the feasible version.

### Gaps
- No study of brute-force-vs-direct differential testing on HumanEval/MBPP, and none with a 6-9B model.
- MPLE was read at abstract level only; whether its gain survives without reflection and tree search, and on small models, is unknown.
- Round-trip and back-translation results are in `example_grounded.md` (§3); no new small-model round-trip result was found.

## 5. Ambiguity detection and abstention with no human

### Takeaway
Small code models almost never notice underspecification when simply asked to solve the task, and forcing a clarification step on well-specified tasks is costly. Detection through execution disagreement works better than detection by prompting, and with no human to ask, the supported action on a detected ambiguity is to fall back to examples or keep the current answer.

### Cited Findings
- **Small models rarely flag a deliberately broken task [small].** HumanEvalComm rewrites HumanEval descriptions to be ambiguous, inconsistent or incomplete. Communication rate (share of responses that ask instead of coding): CodeQwen1.5-Chat 4.82%, CodeLlama-13B 10.16%, DeepSeek-Coder 30.76%, ChatGPT 14.21%. More than 60% of code-LLM responses still generate code. Pass@1 falls from 76.83% to 47.61% for CodeQwen1.5-Chat and from 71.78% to 45.68% for DeepSeek-Coder. — [HumanEvalComm, arXiv:2406.00215](https://arxiv.org/html/2406.00215v2)
- **By category [small].** For CodeQwen1.5-Chat the communication rate is 5.84% on ambiguity, 7.79% on inconsistency and 1.3% on incompleteness. Incompleteness gives the lowest pass rates across models. — [arXiv:2406.00215](https://arxiv.org/html/2406.00215v2)
- **Over-asking is expensive.** The Okanagan agent raises communication rate to 72.73% (ChatGPT base), but on the original, well-specified HumanEval its Pass@1 is 27.45% against ChatGPT's 65.58% (DeepSeek-Coder base: 21.25% against 71.78%), because it asks unnecessary questions. — [arXiv:2406.00215](https://arxiv.org/html/2406.00215v2)
- **Fine-tuning for clarification [snippet].** ClarifyCoder reports absolute gains of 40% in communication rate and 30% in good-question rate from clarification-aware fine-tuning on synthetic data. — [arXiv:2504.16331](https://arxiv.org/html/2504.16331v2)
- **Paraphrase disagreement as a detector [big-only].** Flagging a program when paraphrase-derived programs disagree with it gives 75.0% recall at an 8.6% false positive rate on GPT-4/HumanEval. — [arXiv:2406.06864](https://arxiv.org/html/2406.06864v1)
- **Negative feedback is only trustworthy when the base rate of failure is high.** Self-generated-test feedback helps GPT-4o on LiveCodeBench (46.0 baseline) and hurts every model on HumanEval/MBPP (70-90 baselines). — [arXiv:2501.12793](https://arxiv.org/html/2501.12793)

### Inferences
- Asking a 9B model "is this task ambiguous?" is not a usable detector (4.8% communication rate for a 7B Qwen model even on tasks edited to be ambiguous). A behavioural detector is needed: disagreement among programs from paraphrased prompts, a split in spec-only output predictions, or the model mispredicting a docstring example.
- With no human, a detected ambiguity cannot be resolved by more model evidence, because every model-derived channel fills the gap with the same default. Our own breakdown (11 of 22 no-correct-sample tasks are conventions the task never states) is the case where no independent evidence exists inside the task text. The decision-theoretic reading of 2501.12793 then applies: on benchmarks where the first answer is right most of the time, uncertain evidence should not trigger a change. Keeping the first answer on detected ambiguity is therefore a defensible rule, and it would have prevented the logged case where a same-model answer key broke a correct answer.
- The rule has a known cost: on a real misreading the first answer is wrong and abstention keeps it. Only the example gate can separate the two cases without a human.

### Gaps
- No paper evaluates "detect ambiguity, then abstain from switching" as a selection policy; this is our inference and should be tested on the logged tasks.
- No measurement of how often a small model's detected ambiguity coincides with real underspecification on unmodified HumanEval/MBPP.
- ClarEval (2026) was found but not read. — [arXiv:2603.00187](https://arxiv.org/pdf/2603.00187)

## 6. Token-level and internal signals as a separate channel

### Takeaway
Hidden-state probes on 7-8B models carry a real correctness signal that beats log-probability and self-reported confidence, but they need white-box access and a fitted direction, and nothing shows they detect a shared misreading. Raw output-level confidence (token probability, P(True), verbalized) is worse than a constant guess before calibration.

### Cited Findings
- **Raw confidence has negative skill on function synthesis.** For GPT-3.5 on HumanEval, Brier skill score: total probability −1.70, average token probability −0.18, Ask-T/F −0.47, normalized Ask-T/F +0.01, verbalized −0.24. CodeGen2-16B: total probability −0.30, average probability −2.39. After Platt scaling the best values are +0.15 (GPT-3.5 total probability, HumanEval) and +0.14 (Codex average probability). About 64 labelled points are needed before rescaling gives positive skill, and the parameters transfer poorly across tasks. — [Calibration and Correctness of Language Models for Code, arXiv:2402.02047](https://arxiv.org/html/2402.02047)
- **Hidden-state correctness direction on 7-8B models [small].** Models: Mistral-7B-Instruct, Qwen2.5-Coder-7B-Instruct, OpenCoder-8B-Instruct, CodeLlama-7B-Instruct. Picking the correct candidate in a multiple-choice setting on HumanEval: Qwen 63.0% vs 36.8% for the best baseline (sequence likelihood, verbalized confidence, P(True)-style). Reranking 10 samples on HumanEval: Qwen 85.1% vs 81.0% for RankEF; OpenCoder 80.2% vs 75.2%; Mistral 41.3% vs 34.7% pass@1; for CodeLlama plain likelihood (39.7%) beat the probe. — [On LLMs' Internal Representation of Code Correctness, arXiv:2512.07404](https://arxiv.org/html/2512.07404v3)
- **Fitting cost of that probe.** It needs paired correct/incorrect implementations for about 10% of tasks (about 15 for HumanEval), or out-of-distribution pairs (24 MBPP+ tasks, or 5 synthetic triplets); fitting takes about 3.75 s. Representations are model-specific; in-distribution variance is high (±10.6 points for Mistral on BigCodeBench). In the selection experiment the incorrect candidates came from other LLMs. — [arXiv:2512.07404](https://arxiv.org/html/2512.07404v3)
- **Correctness is decodable before generation [small].** For Qwen3-4B-Instruct on 444 LiveCodeBench tasks, a linear probe on the final prompt token predicts first-attempt correctness with held-out AUC 0.881 ± 0.008 (0.842 after removing prompt-length effects; prompt length alone 0.657). Single-author preprint. — [arXiv:2606.14530](https://arxiv.org/abs/2606.14530)
- **Probe transfer [snippet].** Linear correctness probes on Qwen3-8B, Llama-3.1-8B and Gemma-2-9B transfer better within a model family than across families, tested on MBPP and HumanEval among seven datasets. — [Do Correctness Probes Transfer?, AACL 2026](https://aclanthology.org/2026.aacl-long.227/)
- **Selective display by confidence [abstract only].** HonestCoder estimates confidence from multi-modal similarity among generated programs and reports AUROC 27.79% and AUCPR 63.74% above the best baseline on TruthCodeBench (2,265 Python/Java samples), with models including DeepSeek-Coder and Code Llama. This is a sample-agreement signal, not an internal one. — [arXiv:2410.03234](https://arxiv.org/abs/2410.03234)

### Inferences
- A pre-generation probe with AUC 0.88 mostly measures task difficulty as the model perceives it. That is useful for deciding when to distrust the first answer, which is the "trap-risk" role, and less useful for choosing between two candidates.
- Whether a probe fires on a shared misreading is unknown. A model that misreads confidently may show a "correct" internal state. The self-consistent-error work cited in `verification_limits.md` (arXiv:2505.17656) found that detectors built on the model's own signals struggle exactly there.
- Feasibility: Ollama exposes no hidden states, so a probe needs the model loaded through transformers or llama.cpp with activation access, plus labelled pairs. Labels from EvalPlus hidden tests would break the "scoring only" rule; pairs would have to come from a separate task set (for example a held-out split or synthetic pairs, as in 2512.07404).
- Output-level confidence needs about 64 labelled points to calibrate and transfers poorly, so it is not a free signal either.

### Gaps
- No probe result separates "wrong because of a misreading" from "wrong because of a bug".
- AutoProbe (arXiv:2510.02934), the robustness follow-up (arXiv:2608.08266) and Introspective Uncertainty Estimation (arXiv:2609.13975) were found but not read.
- No log-probability or P(True) calibration numbers for Qwen-class 7-9B models on HumanEval/MBPP were found.

## 7. Which evidence breaks the shared-misreading correlation, and what is feasible with one 9B model and no human?

### Takeaway
Ranked by independence from the model's reading: executed docstring examples (fully independent), then spec-only output prediction and public-test-filtered properties (partly independent, no code in view), then paraphrase-induced disagreement (decorrelated by changing the text), then more samples of the same prompt (not independent). For the largest group of our failures, conventions the task never states, no source offers any evidence channel that does not need outside information.

### Cited Findings
- Same-prompt resampling under-detects errors relative to paraphrased prompts: 58.3% vs 75.0% recall. — [arXiv:2406.06864](https://arxiv.org/html/2406.06864v1)
- Consensus selection fails when few solutions are correct. — [B4, arXiv:2409.08692](https://arxiv.org/html/2409.08692)
- Spec-only tests are 78.3% (HumanEval) and 71.9% (MBPP) accurate at test level; tests written beside incorrect code are 57.1% and 46.3%. — [arXiv:2409.09464](https://arxiv.org/html/2409.09464v3)
- A 7B model's predicted outputs are 84.85% (HumanEval) and 77.33% (MBPP) accurate per case, and acting on them lowers HumanEval+ from 81.7 to 78.0. — [arXiv:2501.12793](https://arxiv.org/html/2501.12793)
- Filtering model-written properties against public tests is worth +3.1 points, more than writing the properties (+1.3). — [PGS, arXiv:2506.18315](https://arxiv.org/html/2506.18315)
- For a 7B model, generated tests add nothing over public tests in selection (42.3 vs 42.3). — [S*, arXiv:2502.14382](https://arxiv.org/html/2502.14382)
- A 7B Qwen-family model asks for clarification on 4.82% of deliberately broken tasks. — [HumanEvalComm, arXiv:2406.00215](https://arxiv.org/html/2406.00215v2)

### Inferences
- **Mapping to our three failure groups (6 misreadings / 11 unstated conventions / 5 missing knowledge of 22).**
  - Misreadings: reachable. The example gate catches those that contradict an example (3 of 4 HumanEval failures in our data). Spec-only prediction and properties catch some of the rest, but can share the misreading, as our broken-answer case shows.
  - Unstated conventions: not reachable by any model-internal channel. Every channel fills the gap with the model's default. The supported policy is to detect the uncertainty and not switch.
  - Missing domain knowledge: the "knows more than it writes" result suggests output prediction can sometimes help, but when the fact is missing the predictor lacks it too. No source addresses this group.
- **Feasible now, in order of expected value per call:**
  1. Run both programs on the docstring examples; never switch to a program that fails an example the current answer passes. No model calls.
  2. Predict outputs from the task text and input only, never showing a candidate. Use the result as a veto on switching, not as a trigger for repair.
  3. Calibrate that predictor per task by hiding a docstring example's output and checking the prediction (the μFiX step in `example_grounded.md`); if it misses, treat the task as unverifiable and keep the first answer.
  4. Ask for 2-3 executable properties, discard any that a docstring example violates, and run the rest on both candidates.
  5. For tasks where all samples agree, generate from one or two paraphrases of the description and treat disagreement as an ambiguity flag, not as a vote.
- **Not feasible or not supported for this setup:** formal verification (Clover), brute-force reference oracles on tasks with no algorithmic gap, clarification questions, hidden-state probes without white-box access and clean labels, more samples of the same prompt.
- **Expected size of the gain.** The only same-size selection ablation (S*, Qwen2.5-Coder-7B) shows model-written evidence adding 0 to 2.2 points over public tests. Any design should expect most of the benefit to come from the example gate and from not making harmful switches, with a small remainder from prediction and properties.

### Gaps
- No published experiment combines these channels with a single 6-9B model on HumanEval+/MBPP+; the ordering above is assembled from separate studies on different models and benchmarks.
- No source quantifies how many HumanEval/MBPP failures are unstated conventions; our 11 of 22 is the only number available and comes from a small sample.
