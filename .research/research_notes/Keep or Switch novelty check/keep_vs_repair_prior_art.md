# Prior work on deciding whether to change an LLM's first code answer (keep vs. repair), 2023-2026

Verification legend used below: **[read]** = I fetched the primary page/PDF and the numbers come from it; **[snippet]** = seen only in a search-result summary of the source, not opened; treat as unverified until checked.

Corrections to the brief, up front:
- The "ICLR 2026 iterative-refinement regression paper" is an ICLR 2026 **workshop** poster ("I Can't Believe It's Not Better" workshop), not main conference.
- arXiv 2604.10508 ("How Many Tries Does It Take?") does **not** report that repair lowers accuracy or breaks correct code. It uses benchmark tests as feedback, stops at the first pass, and reports gains for every model. It is evidence against, not for, a "repair hurts" claim in the oracle-test setting.
- arXiv 2610.33450 (SecGent) does have a "Pareto gate", but it gates on generated-test scores on CWEval (security tasks, 5 languages), not on HumanEval/MBPP.

## Is there a published method whose default is "keep the first answer" with an evidence bar for switching (asymmetric decision, abstention)?

### Takeaway
Yes, in part: accept-only-if-better gates exist (SecGent's strict Pareto retention, Oct 2026; UTDebug's validate-and-backtrack, Feb 2025; a PRESERVE/REFINE decision stage in Kim, Oct 2026), so "keep the incumbent unless evidence improves" is not new as a principle. None found uses KoS's specific evidence (challenger chosen by agreement among fresh samples, switch only if the model's own output predictions from the task text back the challenger on differing inputs); all found gates trust the self-generated tests or a model's PRESERVE/REFINE label, which is exactly the signal KoS distrusts.

### Cited Findings
- **SecGent** (Md Afif Al Mamun, Gias Uddin; arXiv 2610.33450v1, 24 Oct 2026; cs.CR/SE) **[read]**. Retention rule: "A repair proposal is retained only if it preserves every test category already passed by the current candidate and converts at least one failing category into a pass"; proposal replaces the retained candidate only when its generated-test score "strictly Pareto-dominates" it; "Thus, ties and regressions are rejected." Tests are generated and frozen before code generation, "without candidate access". Models: GPT-OSS-20B, Gemma-4-26B, Qwen2.5-Coder-14B, Qwen3-Coder-30B, Claude Sonnet 5.5. Benchmark: CWEval, 119 tasks, 5 languages, 5 samples per task. — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450)
- SecGent outcome numbers (Table 3, 595 samples per model) **[read]**: totals 2555 usable, 1292 repair tried, 291 repairs kept, 71 joint improvements, 11 joint regressions ("3.8% of the 291 retained repairs"). Qwen2.5-Coder-14B: 510 usable, 385 tried, 34 kept, 5 improved, 2 regressed. Qwen3-Coder-30B: 470 / 305 / 30 / 7 / 0. GPT-OSS: 500 / 259 / 130 / 13 / 7. Gemma4: 485 / 270 / 45 / 30 / 1. Sonnet-5.5: 590 / 73 / 52 / 16 / 1. Repair raises mean FS@1 by 2.6% on open-weight models and 3.0% on Sonnet-5.5. — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450)
- SecGent's gate still lets false alarms through **[read]**: "Seven of the 11 joint regressions occur with GPT-OSS. In each case, the original code passes both CWEval tests but fails a generated security test." Of the ten open-weight regressions, "three involve incorrect functional expectations, five involve security assertions that reward unsafe behavior, and two involve incomplete functional coverage." The authors call for "future work on adapting existing methods for test validation". — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450)
- **UTGen / UTDebug** (Prasad, Stengel-Eskin, Chen, Khan, Bansal; arXiv 2502.01619, Feb 2025; a search summary says COLM 2025, venue not confirmed on the arXiv page) **[read]**. Gate: "accept edits only if the pass rate on the entire set improves", "otherwise, we backtrack" to the previous code. Models: Llama3 8B, Llama3.1 8B, Qwen2.5-Coder 7B, Qwen2.5-Coder 32B. Benchmarks: HE+Fix (158), MBPP+Fix (325), MBPP+Fix Hard (170); these are debugging benchmarks that start from known-buggy code. Ablation (Qwen2.5 7B, MBPP+Fix, pass@1): UTGen 37.54, without backtracking 34.38; random UTs 34.77, without backtracking 32.61. The paper states wrong test outputs can produce "false positives, introducing errors to otherwise correct code" but does not quantify it. — [arXiv 2502.01619](https://arxiv.org/html/2502.01619)
- **Kim, "Understanding Regression in Code Self-Refinement: A Study of Refinement Protocols Without Execution Feedback"** (AI (MDPI) 7(10):416, 10 Oct 2026) **[read, first 100k chars]**. Tests a Decision stage where the model outputs PRESERVE or REFINE: "The Decision label therefore acts as a gate on whether the subsequent refinement calls are performed." Six open-weight models incl. Qwen2.5-7B and Qwen2.5-14B; HumanEval+, MBPP+ (EvalPlus 0.3.1), BigCodeBench-Instruct; 9,984 model-task pairs. The decision gate improved critique-based protocols (+3.89 pp vs CR, +5.10 pp vs CPR) but did not beat plain direct revision. Conclusion: "refinement designs should prioritize preserving already correct code over adding reasoning stages." No execution, no tests, no challenger sampling. — [MDPI AI 7(10):416](https://www.mdpi.com/2673-2688/7/10/416)
- **Kim, "Reassessing One-Round Test-Time Refinement for Code Generation"** (AI (MDPI) 7(9):353, 8 Sep 2026) **[read, first 100k chars]**: proposes no accept/reject gate; Self-Debug has a built-in "keep" output (@@NO_CHANGE_NEEDED@@); adding an explicit no-issue option to Self-Refine raised regressions from 425 to 659. Future work named: candidate retention, independent verification, calibrated decisions about whether to revise. — [MDPI AI 7(9):353](https://www.mdpi.com/2673-2688/7/9/353)
- Arimbur (arXiv 2604.10508) proposes no keep-or-repair gate; it only suggests that for assertion-dominated failures "alternative strategies (e.g., sampling multiple independent solutions) may be more cost-effective" **[read]**. — [arXiv 2604.10508](https://arxiv.org/html/2604.10508v1)
- Chen et al. (ACL 2025) propose no gate that decides whether to trust the test or keep the code **[read]**. — [arXiv 2501.12793](https://arxiv.org/html/2501.12793v1)
- A self-healing-systems paper argues a retry policy "must not relax acceptance criteria or overwrite the original evidence" **[snippet]**; general guidance, not a code-generation method. — [arXiv 2504.20093](https://arxiv.org/pdf/2504.20093)

### Inferences
- Closest prior art to KoS as a mechanism: SecGent's Pareto gate (incumbent kept unless the proposal strictly dominates) and UTDebug's backtracking. Difference: both use self-generated test pass counts as the evidence, so a wrong test can both trigger the repair and approve it (SecGent documents this: 11 regressions passed the gate). KoS's evidence is independent of the failing test (fresh-sample agreement plus output predictions from the task text). Neither prior method reports zero broken answers.
- Closest prior art to KoS as a framing: Kim (Oct 2026), "prioritize preserving already correct code", with a model-issued PRESERVE/REFINE gate. Difference: no execution, no self-tests, no alarm setting, and the gate is a single model judgment rather than an evidence threshold.
- The asymmetric "first answer is the default; switching needs corroboration on differing inputs" rule, applied to the self-test false-alarm setting on a small model, was not found in any source.

### Gaps
- I did not search OpenReview directly or walk the Semantic Scholar citation graphs of Reflexion/CodeT/LDB/AgentCoder/MapCoder; coverage relies on web search. A gate paper could exist that these queries missed.
- Not checked: whether AlphaCodium, LDB, MapCoder, AgentCoder, or TiCoder contain an explicit "keep original unless" rule. No claim is made about them here.
- UTDebug's venue (COLM 2025) is from a search summary only.

## Which papers report that self-repair/Reflexion lowers accuracy or breaks correct code? Exact figures, especially 7B-15B and EvalPlus.

### Takeaway
"Self-debugging with self-generated tests lowers EvalPlus accuracy, including on a 7B model" is already published (Chen et al., ACL 2025: Qwen2.5-Coder-7B HumanEval+ 81.7 to 75.6-79.3). Regression counting (correct-to-wrong flips) is published for Self-Refine and for gated generated-test repair, but I found no paper that counts flips for Reflexion-style self-test repair on a small model or conditions on the alarm subset as KoS does.

### Cited Findings
- **Chen et al., "Revisit Self-Debugging with Self-Generated Tests for Code Generation"** (arXiv 2501.12793, 22 Jan 2025; ACL 2025 Long, anthology id 2025.acl-long.881) **[read]**. Models: GPT-4o, Claude-3.5-Sonnet, LLaMA-3-70B-Instruct, Qwen2.5-Coder-7B-Instruct. Table 2, one-pass vs post-execution self-debugging after 2 iterations (Base / Plus):
  - Qwen2.5-Coder-7B HumanEval: 86.0 / 81.7 one-pass; label feedback 84.1 (-1.9) / 79.3 (-2.4); detailed feedback 83.5 (-2.5) / 75.6 (-6.1).
  - Qwen2.5-Coder-7B MBPP: 84.7 / 70.6 one-pass; label 83.9 (-0.8) / 69.8 (-0.8); detail 85.4 (+0.7) / 69.0 (-1.6).
  - LLaMA-3-70B HumanEval: 79.9 / 73.8; label 75.6 / 69.5; detail 73.8 (-6.1) / 67.1 (-6.7). MBPP: 84.4 / 71.2; detail 80.2 / 63.8 (-7.4).
  - Claude-3.5-Sonnet HumanEval: 94.5 / 89.0; detail 87.2 (-7.3) / 79.3 (-9.7).
  - GPT-4o HumanEval: 92.1 / 87.8; label 91.5 / 86.6; detail 91.5 / 85.4. GPT-4o MBPP improves slightly (91.5 / 76.5 to 92.9 / 77.5 with label).
  - LiveCodeBench (Table 4) Qwen2.5-Coder-7B: 35.8 one-pass; label 34.7 (-1.1); detail 32.0 (-3.8).
  — [arXiv 2501.12793](https://arxiv.org/html/2501.12793v1); [ACL Anthology](https://aclanthology.org/2025.acl-long.881.bib)
- Chen et al. do **not** report correct-to-wrong counts; only aggregate pass-rate changes **[read]**. Their mitigation is in-execution debugging (Qwen2.5-Coder-7B MBPP+ 70.6 to 72.0 at iteration 2). — [arXiv 2501.12793](https://arxiv.org/html/2501.12793v1)
- **Reflexion** itself (Shinn et al., NeurIPS 2023) reports underperforming its own baseline on MBPP Python: "outperforms all baseline accuracies except for MBPP Python"; secondary summaries give 80.1 baseline vs 77.1 Reflexion with GPT-4, and on StarChat-beta both baseline and Reflexion at 0.26 pass@1 (no gain) **[snippet of primary PDF]**. — [arXiv 2303.11366](https://arxiv.org/pdf/2303.11366)
- **Olausson et al., "Is Self-Repair a Silver Bullet for Code Generation?"** (ICLR 2024; Code Llama, GPT-3.5, GPT-4; HumanEval and APPS) **[abstract read]**: gains are "often modest", vary across subsets, and are sometimes absent once repair cost is counted. The abstract does not report regressions or self-test noise. — [arXiv 2306.09896](https://arxiv.org/abs/2306.09896)
- **Arimbur, "How Many Tries Does It Take?"** (arXiv 2604.10508v1, 12 Apr 2026, independent researcher) **[read]**. Feedback from benchmark test cases, not self-generated; no EvalPlus. All models gain: Llama 3.1 8B HumanEval 67.1 to 76.8 (+9.8), MBPP 55.6 to 71.6 (+16.0); Llama 4 Scout 17B 75.6 to 89.6 and 65.4 to 83.3; Qwen3 32B 87.8 to 92.7 and 70.8 to 88.3. Reports no regressions (a problem counts as solved at first passing round). Only negative for small models: Llama 3.1 8B self-repair 76.8% vs resampling pass@5 79.9% on HumanEval. It describes Chen et al. as finding "limited or negative gains" for Qwen2.5-Coder-7B. — [arXiv 2604.10508](https://arxiv.org/html/2604.10508v1)
- **Borges and Rios, "One Step Forward, Two Steps Back: Regression Errors and Cost Inefficiencies in LLM Iterative Refinement for Code Generation"** (ICLR 2026 workshop poster, ICBINB workshop) **[abstract page read]**: Self-Refine and "Asymmetric Self-Refine" (smaller critic) on LiveCodeBench "fails to reliably improve Pass@1 scores and often degrades them"; critics hallucinate flaws in correct code and the actor then introduces bugs. No numbers or model names on the page. — [ICLR 2026 virtual](https://iclr.cc/virtual/2026/10014641)
- **Kim (Sep 2026)**, HumanEval+ / MBPP+ / BigCodeBench-Instruct, 7 models incl. Qwen2.5 7.61B **[read]**. Self-Debug with **benchmark-provided** diagnostic tests: regressions in 3 of 21 cells (one each); when diagnostics passed, "only six revised candidates differed from their initial candidates" across 8145 cases; among 6,317 initially correct candidates four changed, three regressed (99.95% retention). Self-Refine (no execution): regressions in 17 of 21 cells, gain -8.07 to +1.22 pp; overall 134 repairs vs 425 regressions, -2.49 pp; GPT-4o mini MBPP+ 8 repairs / 27 regressions (-5.04 pp); Qwen2.5 BigCodeBench 23 repairs / 33 regressions. — [MDPI AI 7(9):353](https://www.mdpi.com/2673-2688/7/9/353)
- **Kim (Oct 2026)**, no execution feedback, EvalPlus scoring **[read]**: direct revision 55 repairs / 20 regressions (+0.35 pp); critique + revision 220 repairs / 605 regressions (-3.86 pp); critique + plan + revision 206 repairs / 719 regressions (-5.14 pp). — [MDPI AI 7(10):416](https://www.mdpi.com/2673-2688/7/10/416)
- **SecGent** (see above): 11 regressions vs 71 improvements among 291 gate-approved repairs, driven by wrong generated tests **[read]**. — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450)
- ECCO: self-refine breaks correctness of more programs than execution-guided refinement **[snippet]**. — [arXiv 2407.14044](https://arxiv.org/pdf/2407.14044)
- An ICML 2026 entry reports that adding full refinement history does not improve recovery and degrades it on harder benchmarks (-7.5 pp on APPS-Comp) **[snippet]**. — [ICML 2026 virtual](https://icml.cc/virtual/2026/77879)
- A blog (not peer reviewed) reports that at 7B blind retries passed 143 of 164 HumanEval+ tasks vs 144 for test-feedback repair (p = 1.0) **[snippet]**. — [leanlm.ai blog](https://leanlm.ai/blog/llm-self-correction)

### Inferences
- The direction of KoS's motivating result (self-test repair below the first answer on a small model under EvalPlus) is anticipated by Chen et al. for Qwen2.5-Coder-7B. What Chen et al. lack: per-task flip counts, the alarm-subset view (KoS: 45 vs 51 of 84, 18 broken), and any remedy that decides whether to act on the alarm.
- Regression counts exist for (i) no-execution Self-Refine (Kim x2, Borges and Rios) and (ii) oracle/benchmark-test Self-Debug (Kim Sep 2026, near-zero regressions). KoS's setting, self-generated tests on a small model, sits between them and has aggregate numbers (Chen) but no published flip counts that I found.
- Arimbur shows repair helps when the tests are the benchmark's own; this supports the reading that the harm comes from test noise, not repair as such.

### Gaps
- Olausson et al.: only the abstract was read; I could not confirm figures, the i.i.d.-sampling comparison details, or whether tests were oracle. Do not quote numbers from it without opening the paper.
- Borges and Rios: no numbers obtained (OpenReview forum id LeFnGXqPhG not opened).
- Reflexion's 80.1 / 77.1 and StarChat 0.26 figures come from a search summary of the PDF, not a direct read.
- No peer-reviewed figures found for 9B-15B models with Reflexion-style self-test repair on HumanEval+/MBPP+ other than SecGent's Qwen2.5-Coder-14B (different benchmark).

## Any work on validating or filtering self-generated tests before using them for repair?

### Takeaway
Yes: test filtering/validation is an established line (CodeT-style dual execution agreement, VALTEST token-probability filtering, UTGen's trained test generator, SecGent's frozen pre-validated suite), and the false-alarm rate of self-tests has been measured since Reflexion (FN 0.40 on HumanEval Python). These works improve or select tests; none found uses the alarm as a trigger for a keep-vs-switch decision that bypasses the test.

### Cited Findings
- **Reflexion Table 2** (GPT-4 self-tests) **[snippet of primary PDF]**: HumanEval (PY) FN 0.40, FP 0.01; MBPP (PY) FN 0.59, FP 0.16; HumanEval (RS) FN 0.37 / FP 0.13; MBPP (RS) FN 0.51 / FP 0.16. FN is defined as "unit tests fail, solution pass", i.e. KoS's false alarm. The paper highlights the 16.3% MBPP false-positive rate vs 1.4% for HumanEval. — [arXiv 2303.11366](https://arxiv.org/pdf/2303.11366)
- **Chen et al. Table 3**, self-generated test accuracy (input / output / whole-suite) **[read]**: Qwen2.5-Coder-7B HumanEval 97.19% / 84.85% / 44.50%, MBPP 94.35% / 77.33% / 44.44%; GPT-4o HumanEval 97.63% / 89.77% / 59.15%; LLaMA-3-70B HumanEval 94.53% / 84.69% / 49.39%. Qualitatively, self-tests yield more false negatives than true negatives on HumanEval and MBPP, reversed on LiveCodeBench; no numeric FN/FP rates in the text (Figure 2 only). — [arXiv 2501.12793](https://arxiv.org/html/2501.12793v1)
- **UTGen** output accuracy of generated tests on MBPP+Fix (Hard) **[read]**: Qwen2.5 7B random 57.25, prompted 40.78, UTGen 58.04; Llama3.1 8B 39.80 / 26.86 / 47.75; Qwen2.5 32B 47.25 / 48.43 / 59.22. UTGen handles noise by test-time scaling plus backtracking. — [arXiv 2502.01619](https://arxiv.org/html/2502.01619)
- **CodeT** uses token probability or dual-execution consistency to drop invalid tests; **VALTEST** predicts test validity from token probabilities before execution, filters, then repairs remaining tests with chain-of-thought **[snippet]**. — [survey, arXiv 2511.21382](https://arxiv.org/html/2511.21382v2)
- UTGen authors report CodeT-generated tests lag the prompted baseline in nearly half of settings for debugging, by up to 7.54 points on MBPP+Fix **[snippet]**. — [arXiv 2502.01619](https://arxiv.org/pdf/2502.01619)
- **SecGent** validates and freezes tests before code generation, yet still records regressions from incorrect test expectations **[read]**. — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450)
- Tests generated for incorrect code have a 47% worse bug detection rate; with task description plus incorrect code, test accuracy drops to 57.1% **[snippet]**. — [arXiv 2409.09464](https://arxiv.org/pdf/2409.09464v3); [ACM DL](https://dl.acm.org/doi/10.1145/3744916.3764532)
- Code-then-test workflows cut fault detection from ~25% to ~14% through error propagation **[snippet]**. — [arXiv 2607.05139](https://arxiv.org/pdf/2607.05139)
- Multi-agent JUnit work uses independent LLM judges plus an aggregator to fix tentative oracles **[snippet]**. — [arXiv 2506.02943](https://arxiv.org/pdf/2506.02943)
- Search found no paper on a model predicting expected outputs from the task text to arbitrate between a failing test and the code, and none on blame assignment for small models. — [arXiv 2604.10508 search context](https://arxiv.org/pdf/2604.10508)

### Inferences
- KoS's "61% of self-test failures are false alarms on a 9B model" is a new data point but not a new kind of finding: Reflexion (FN 0.40 / 0.59 for GPT-4) and Chen et al. (suite accuracy 44.5% for Qwen2.5-Coder-7B) already establish that most self-test alarms can be false. Note the metrics differ: Reflexion's FN is P(tests fail | solution passes), KoS's 61% is P(code right | test fails); they are not directly comparable.
- KoS's components have ancestors: majority agreement among samples (CodeT-style consensus) and using model-predicted outputs as oracle. The combination as a switch criterion, rather than as a test filter or a ranker, was not found.

### Gaps
- CodeT, VALTEST, and B4 were not opened; their exact mechanisms and numbers here are from a survey snippet. B4 did not surface at all.
- No source found reporting P(code correct | self-test fails) for a 7B-15B model as a headline number.

## Selective prediction / abstention / confidence gating in code generation: any that gate between an original and a revised answer?

### Takeaway
Abstention work in code generation decides whether to answer at all, with statistical guarantees, not whether to replace a first answer with a revised one. The only original-vs-revised gates found are the three in the first section (SecGent, UTDebug, Kim's PRESERVE/REFINE stage).

### Cited Findings
- **Selective code generation** (Jeong, Kim, Park; arXiv 2505.13553; published as "Towards Functional Correctness of Code Models with Selective Generation", ICML 2026, PMLR 306) **[snippet]**: learns to abstain on unsure generations and controls the false discovery rate among non-abstained answers, using generated unit tests as the signal. — [arXiv 2505.13553](https://arxiv.org/abs/2505.13553); [PMLR](https://proceedings.mlr.press/v306/jeong26a.html)
- **Task Abstention for LLMs in Code Generation** (Zhou, Tan, Xu et al.; arXiv 2605.17029) **[snippet]**: decides whether the model should abstain from a task, based on multiple hypothesis testing over execution-outcome consistency of generated code and generated tests. — [arXiv 2605.17029](https://arxiv.org/pdf/2605.17029)
- Kim (Oct 2026) PRESERVE/REFINE decision gate, the one model-confidence-style gate between original and revision **[read]**. — [MDPI AI 7(10):416](https://www.mdpi.com/2673-2688/7/10/416)

### Inferences
- KoS can be positioned as selective prediction over the action "switch" rather than over "answer": the abstention option is the first answer. That framing was not found in the abstention papers.

### Gaps
- Both abstention papers are known only from search summaries; models, benchmarks, and numbers were not verified.

## Is "Reflexion is worse than no repair on small models with strict scoring" already a published finding?

### Takeaway
Partially. The equivalent finding for generic post-execution self-debugging with self-generated tests is published at ACL 2025 for Qwen2.5-Coder-7B under EvalPlus (HumanEval+ 81.7 to 75.6-79.3; MBPP+ 70.6 to 69.0-69.8), and Reflexion's own paper shows it below baseline on MBPP with GPT-4. I found no paper that runs Reflexion by name on a 7B-15B model with EvalPlus and reports it below the no-repair baseline.

### Cited Findings
- Chen et al. ACL 2025, Qwen2.5-Coder-7B, post-execution self-debugging below one-pass on HumanEval+, MBPP+ and LiveCodeBench **[read]**; they attribute it to self-test bias and note Reflexion "evaluates the code before repair with hidden oracle tests", which inflates its reported gains **[snippet for the last clause]**. — [arXiv 2501.12793](https://arxiv.org/html/2501.12793v1)
- Reflexion on MBPP Python below GPT-4 baseline; StarChat-beta no gain (0.26 vs 0.26) **[snippet]**. — [arXiv 2303.11366](https://arxiv.org/pdf/2303.11366)
- A targeted search for Reflexion on HumanEval+/MBPP+ with 7B open models returned no direct study. — [search context: arXiv 2604.02776](https://arxiv.org/pdf/2604.02776)
- Counter-evidence for the general claim: with benchmark tests as feedback, an 8B model gains +9.8 pp (HumanEval) and +16.0 pp (MBPP) from repair **[read]**. — [arXiv 2604.10508](https://arxiv.org/html/2604.10508v1)

### Inferences
- The paper should not claim the degradation finding as new. It can claim a replication on a different small model with a per-task decomposition (alarm subset, false-alarm share, broken-answer count) that the ACL paper does not give.
- The claim should be scoped to self-generated tests; with oracle tests the published evidence points the other way.

### Gaps
- Chen et al.'s self-debugging prompt is not Reflexion's exact pipeline; whether their numbers transfer to Reflexion by name is unverified.

## Verdict per claim: novel / partially anticipated / already published

### Takeaway
The diagnosis is largely published; the decision rule is the novel part. Safest framing: KoS is a new evidence source for an existing idea (gated acceptance), and the first to report zero broken answers in the self-test alarm setting, subject to the search gaps above.

### Cited Findings
- Claim "self-test failures are mostly false alarms": **already published in kind**. Closest: Reflexion Table 2 (FN 0.40 HumanEval PY, 0.59 MBPP PY) — [arXiv 2303.11366](https://arxiv.org/pdf/2303.11366); Chen et al. Table 3 (Qwen2.5-Coder-7B suite accuracy 44.50%) — [arXiv 2501.12793](https://arxiv.org/html/2501.12793v1). The 61% figure on a 9B model is a new measurement.
- Claim "Reflexion-style repair scores below keeping the first answer on a small model under strict scoring": **partially anticipated to already published**. Closest: Chen et al., ACL 2025 — [arXiv 2501.12793](https://arxiv.org/html/2501.12793v1).
- Claim "repair breaks correct answers; we count the flips": **partially anticipated**. Flip counts published for Self-Refine and gated repair, not for self-test repair on small models. Closest: Kim Sep 2026 (134 repairs vs 425 regressions) — [MDPI AI 7(9):353](https://www.mdpi.com/2673-2688/7/9/353); SecGent (71 vs 11) — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450); Borges and Rios — [ICLR 2026 workshop](https://iclr.cc/virtual/2026/10014641).
- Claim "treat the first answer as default and gate the switch": **partially anticipated**. Closest: SecGent strict Pareto retention — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450); UTDebug backtracking — [arXiv 2502.01619](https://arxiv.org/html/2502.01619); Kim's PRESERVE/REFINE gate and "prioritize preserving already correct code" — [MDPI AI 7(10):416](https://www.mdpi.com/2673-2688/7/10/416).
- Claim "the specific KoS rule (4 fresh samples, most-agreed challenger, switch only if output predictions from the task text back it on 2 differing inputs)": **novel as far as this search found**. Nearest components: CodeT/VALTEST consensus filtering — [arXiv 2511.21382](https://arxiv.org/html/2511.21382v2); Arimbur's suggestion to resample on assertion failures — [arXiv 2604.10508](https://arxiv.org/html/2604.10508v1).
- Claim "zero correct answers broken": **novel as a result as far as found**. Published gates still regress: SecGent 11 of 291 kept repairs — [arXiv 2610.33450](https://arxiv.org/pdf/2610.33450).

### Inferences
- Must-cite set: Reflexion; Olausson et al.; Chen et al. ACL 2025; UTGen/UTDebug; SecGent; both Kim 2026 papers; Borges and Rios; CodeT; the two abstention papers; Arimbur (as the oracle-test contrast).
- A reviewer's likely objection: "UTDebug backtracking and SecGent's Pareto gate already keep the incumbent." The answer supported by the sources is that those gates are approved by the same noisy tests (documented failures in SecGent), whereas KoS's evidence does not pass through the failing test.
- KoS's 84-task alarm set is small; the prior papers report on full benchmarks, so head-to-head numeric comparison is not possible from published figures.

### Gaps
- Novelty verdicts are bounded by roughly 20 web queries; OpenReview and citation-graph sweeps were not done. A dedicated check of papers citing arXiv 2501.12793 and 2502.01619 is the most likely place to find a closer competitor.
- Items marked [snippet] need a primary-source read before being quoted in the paper.
