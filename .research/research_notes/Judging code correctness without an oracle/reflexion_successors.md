# What has improved on Reflexion for code generation, and what holds for small (7-15B) models

Scope: function-level Python (HumanEval / MBPP / EvalPlus), one model in every role, no hidden tests in the loop. Anchoring and same-model verification are covered in `../Breaking small model generation bottleneck/semantic_diversity.md` (Q2) and `verification_limits.md`; this note only adds to them.

Reading notes that apply throughout:
- "Read in full" means the arXiv HTML was fetched and tables extracted. "Abstract only" and "search snippet" are marked where they apply.
- Several of the most relevant small-model papers are 2026 preprints by independent authors, not peer reviewed (2607.26117, 2604.10508, 2607.26922). They are marked.
- Numbers for the same method differ between papers (e.g. Reflexion with GPT-3.5 on HumanEval is 68.1 in LATS and CodeCoR, 71.95 in RethinkMCTS). Cross-paper comparisons are indicative only.

## Q1. Published critiques and replications of Reflexion and self-repair

### Takeaway
Reflexion's own paper already reports both failure modes we see: no gain with a weak model (starchat-beta 0.26 to 0.26) and a loss on MBPP with GPT-4 (80.1 to 77.1) that the authors blame on wrong self-written tests. The most direct replication for our setting, with Qwen2.5-Coder-7B and EvalPlus scoring, finds that repair driven by self-generated tests lowers pass rate on HumanEval and MBPP for all four models tested, including GPT-4o and Claude 3.5 Sonnet.

### Cited Findings
- **Reflexion (Shinn et al., arXiv 2303.11366), read in full.**
  - GPT-4 pass@1: HumanEval Python 80.1 to 91.0; MBPP Python 80.1 to **77.1** (worse than baseline); Leetcode Hard 7.5 to 15.0.
  - Weak model (Appendix A): starchat-beta on HumanEval Python, baseline 0.26 and Reflexion 0.26. The authors conclude that the ability to specify self-corrections is an emergent quality of stronger, larger models.
  - Internal test table as reported (TP / FN / FP / TN): HumanEval Python 0.99 / 0.40 / 0.01 / 0.60; MBPP Python 0.84 / 0.59 / 0.16 / 0.41. The authors attribute the MBPP loss to the false positive rate of the internal tests (16.3% on MBPP vs 1.4% on HumanEval).
  - The authors state that "false negatives are preferred over false positives", on the assumption that the agent can use reflection to spot a faulty test and keep the code. Our pilot (18 correct answers broken) contradicts that assumption for a 9B model.
  - Ablation on the 50 hardest HumanEval Rust problems: base 0.60; without test generation 0.52; without self-reflection 0.60; full 0.68.
  - Source: [Reflexion](https://arxiv.org/html/2303.11366)
- **Revisit Self-Debugging with Self-Generated Tests (arXiv 2501.12793), read in full.** Models: GPT-4o, Claude 3.5 Sonnet, Llama-3-70B, **Qwen2.5-Coder-7B-Instruct**. Scored on HumanEval/MBPP base and plus (EvalPlus).
  - Qwen2.5-Coder-7B, HumanEval base / plus: one-pass 86.0 / 81.7; post-execution repair with pass/fail labels 84.1 / 79.3; with detailed failure feedback 83.5 / **75.6**; in-execution (trace) debugging 86.6 / 82.3.
  - Qwen2.5-Coder-7B, MBPP base / plus: one-pass 84.7 / 70.6; label 83.9 / 69.8; detail 85.4 / 69.0; in-execution 85.2 / 72.0.
  - Larger models also lose: Llama-3-70B HumanEval 79.9 / 73.8 to 73.8 / 67.1 with detailed feedback; Claude 3.5 Sonnet 94.5 / 89.0 to 87.2 / 79.3; GPT-4o 92.1 / 87.8 to 91.5 / 85.4.
  - Quote: "post-execution self-debugging struggles with basic programming tasks like HumanEval and MBPP." Quote: "testing on self-generated tests is more likely to result in false negative labels than true negative ones on both HumanEval and MBPP."
  - On LiveCodeBench the picture is mixed: GPT-4o 46.0 to 49.3 (label), Qwen2.5-Coder-7B 35.8 to 34.7 (label) and 32.0 (detail).
  - Source: [Chen et al. 2025](https://arxiv.org/html/2501.12793v1)
- **Is Self-Repair a Silver Bullet? (Olausson et al., ICLR 2024, arXiv 2306.09896), read in full for numbers not in the earlier note.**
  - Pass rate of repaired programs on HumanEval: Code Llama (13B) repairing itself 9.1%; Code Llama with GPT-3.5 feedback 20.1%; with GPT-4 feedback 39.3%; GPT-3.5 22.4%; GPT-4 49.6%. On APPS: Code Llama 1.1%, GPT-3.5 4.7%, GPT-4 10.8%.
  - Relative gains over equal-budget resampling: Code Llama on HumanEval up to 10%; GPT-3.5 on HumanEval up to 3%; GPT-4 on APPS up to 8%.
  - This study assumes the full executable unit-test suite is available, i.e. correct tests. Even with correct tests, repair is barely better than resampling for a 13B model.
  - Source: [Olausson et al.](https://arxiv.org/html/2306.09896v5)
- **MapCoder (ACL 2024, arXiv 2405.11403)** states that for Reflexion-style methods "8% of failures in HumanEval and 15% in MBPP" were caused by incorrect AI-generated test cases, and that swapping GPT-4 for ChatGPT in self-reflection dropped performance 26.3% on HumanEval. — [MapCoder](https://arxiv.org/html/2405.11403)
- **Reproduction failures of AgentCoder.** CodeSim excluded AgentCoder because its reproduction reached 56.7% with ChatGPT and 17.7% with GPT-4 on HumanEval (paper claims 79.9 and 96.3). — [CodeSim](https://arxiv.org/html/2502.05664). AdaCoder's rerun on open models has AgentCoder below direct generation on most models (Q4 below). — [AdaCoder](https://arxiv.org/html/2504.04220)
- **Large Language Models Cannot Self-Correct Reasoning Yet (Huang et al., ICLR 2024, arXiv 2310.01798), abstract only.** Without external feedback, LLMs struggle to self-correct and "performance even degrades after self-correction". — [Huang et al.](https://arxiv.org/abs/2310.01798)
- **Counter-evidence: "How Many Tries Does It Take?" (arXiv 2604.10508, April 2026, single independent author, single greedy run).** Self-repair helps every model, including Llama 3.1 8B (HumanEval 67.1 to 76.8; MBPP 55.6 to 71.6). But the feedback comes from running the **benchmark's own test cases**, regressions are not measured, and EvalPlus is not used. Two rounds capture 76-95% of the gain. — [Arimbur 2026](https://arxiv.org/html/2604.10508v1)

### Inferences
- The split in the literature is explained by where the tests come from. Papers that report gains from repair feed it correct tests (benchmark tests or the prompt's examples). Papers that use self-written tests on HumanEval/MBPP report losses or noise. Our pilot result (45 vs 51 for keep) is the expected result, not an anomaly, and 2501.12793 is the paper to cite as independent confirmation with the same model family.
- The claim in Reflexion that false negatives are harmless is the specific assumption our data falsifies. That is a clean, citable framing for the paper.
- Positive results that use benchmark tests as feedback (2604.10508) are not comparable to our setting and should be cited as an upper bound with an oracle, not as evidence that repair works.

### Gaps
- 2501.12793 gives the false-negative vs true-negative split only in a figure; I could not extract the numbers. It does not report how many correct programs were broken.
- I found no peer-reviewed paper that reproduces Reflexion itself across several small open models with EvalPlus and reports broken/fixed counts. The nearest are 2501.12793 (one 7B model) and LessonL (one 14B model, Q8).

## Q2. Successor methods and their gains, by model strength

### Takeaway
On GPT-3.5/GPT-4 class models, successors report 5 to 20 points over Reflexion on HumanEval, but the gains come with search (LATS, RethinkMCTS), with trusted sample I/O instead of self-written tests (MapCoder, CodeSim, LDB), or with both. On open models at or below 34B the reported gains are smaller and inconsistent, and for StarCoder-15B on HumanEval they are about zero. A plain 16-sample baseline beats Reflexion, LATS and LDB with GPT-3.5 in one paper's table.

### Cited Findings

Strong closed models (HumanEval pass@1 on original tests unless stated):
- **LATS (arXiv 2310.04406):** GPT-3.5 HumanEval: Reflexion 68.1, LATS 83.8; MBPP: Reflexion 70.0, LATS 81.1. GPT-4 HumanEval: Reflexion 91.0, LATS 92.7. Feedback is an LM-generated assert suite (4 to 6 tests); 5 samples per expansion for 8 iterations. — [LATS](https://arxiv.org/html/2310.04406)
- **RethinkMCTS (arXiv 2409.09584):** GPT-3.5 HumanEval: base 70.12, **base with 16 samples 81.71**, Reflexion 71.95, LATS 79.88, LDB 81.09, RethinkMCTS 89.02. GPT-4o-mini: base 87.20, base with 16 samples 93.29, Reflexion 90.85, LATS 93.29, LDB 90.85, RethinkMCTS 94.51. Search uses only public tests. No open models. — [RethinkMCTS](https://arxiv.org/html/2409.09584)
- **AgentCoder (arXiv 2312.13010):** claims GPT-3.5 79.9 HumanEval / 89.9 MBPP and GPT-4 96.3 / 91.8, vs Reflexion GPT-4 91.0 / 77.1. No open-model results. Reproduction disputed (Q1). — [AgentCoder](https://arxiv.org/html/2312.13010)
- **MapCoder (arXiv 2405.11403):** GPT-4 HumanEval 93.9, MBPP 83.1; about 3 points over Reflexion on HumanEval with GPT-4. Uses only sample I/O for debugging. — [MapCoder](https://arxiv.org/html/2405.11403)
- **CodeSim (arXiv 2502.05664):** GPT-4o HumanEval 95.1, HumanEval+ (EvalPlus) 87.2, MBPP 90.7. Uses only sample I/O; plan is checked by step-by-step simulation before coding. About 13,640 tokens per task vs about 560 for direct prompting. — [CodeSim](https://arxiv.org/html/2502.05664)
- **CodeCoR (arXiv 2501.07811):** GPT-3.5 HumanEval 86.6, MBPP 79.2 vs Reflexion 68.1 / 70.0, MapCoder 80.5 / 78.9, Self-Collaboration 74.4 / 68.2, CodeChain 62.8 / 59.1. GPT-4 HumanEval 94.5 vs MapCoder 93.9. — [CodeCoR](https://arxiv.org/html/2501.07811)
- **INTERVENOR (arXiv 2311.09868), search snippet only:** GPT-3.5 HumanEval 75.6, MBPP 69.8. — [INTERVENOR](https://arxiv.org/html/2311.09868)
- **LDB (ACL Findings 2024, arXiv 2402.16906):** GPT-3.5 HumanEval 73.8 to 82.9, MBPP 67.6 to 76.0. Starting from Reflexion's solutions (91.5), LDB with GPT-3.5 reaches 95.1. Uses the prompt's example tests on HumanEval and the first test on MBPP. — [LDB](https://arxiv.org/html/2402.16906v6)
- **QualityFlow (arXiv 2501.17167):** Claude 3.5 Sonnet v2, MBPP 94.2, MBPP+ 79.9, HumanEval 97.6, HumanEval+ 87.8. — [QualityFlow](https://arxiv.org/html/2501.17167)

Mid-size open models (15-70B):
- **LDB:** CodeLlama-34B HumanEval 49.4 to 55.5 (+6.1), MBPP 51.2 to 57.4 (+6.2). **StarCoder-15B HumanEval 39.0 to 39.6 (+0.6)**, MBPP 51.6 to 55.4 (+3.8). Self-Debugging on StarCoder HumanEval: -0.6 (explanation) and 0.0 (trace). — [LDB](https://arxiv.org/html/2402.16906v6)
- **Self-Debugging (Chen et al., arXiv 2304.05128):** StarCoder MBPP 47.2 to 53.2 with trace feedback; GPT-3.5 MBPP 67.6 to 74.2; GPT-4 72.8 to 80.6. One given unit test is used on MBPP. — [Self-Debugging](https://arxiv.org/html/2304.05128)
- **CodeCoR on CodeLlama-34B:** HumanEval CodeCoR 43.9, MapCoder 42.7, CodeCoT 34.1. — [CodeCoR](https://arxiv.org/html/2501.07811)
- **CodeSim:** Llama-3.1-70B HumanEval 90.2, EvalPlus 76.2. — [CodeSim](https://arxiv.org/html/2502.05664)

Small open models (at or below about 14B): see Q8.

### Inferences
- The "base with 16 samples" row in RethinkMCTS is the most useful single number here: with GPT-3.5, plain sampling filtered by public tests (81.71) beats Reflexion (71.95), LATS (79.88) and LDB (81.09). This supports our Keep-or-Switch design of spending the budget on fresh samples plus selection, and it argues for including an equal-budget resample baseline in our paper.
- Every successor that reports a large gain differs from Reflexion in the evidence source, not just in the agent layout: it either drops self-written tests in favour of the prompt's examples, or adds search. None shows that better reflection text alone is the driver.
- Headline numbers on the original HumanEval tests are near saturation (93-98) for strong models, so differences of 1 to 2 points there are one to three tasks and should not be read as method differences.

### Gaps
- I did not read SemCoder (arXiv 2406.01006) beyond a search snippet (6.7B trained model, 81.1 HumanEval, 79.9 MBPP). It is a fine-tuned model, not a prompting method, so it is outside our no-training setting.
- CodeChain and Self-Collaboration numbers above are as reported in CodeCoR's table, not from the original papers.
- PlanSearch is covered in `semantic_diversity.md` and was not re-read.
- CodeSim and MapCoder baseline tables did not render in the fetched HTML, so per-baseline rows (including Reflexion on EvalPlus) are missing.

## Q3. Which components carry the gain

### Takeaway
The published ablations point to three carriers: trusted tests (the prompt's examples or other correct tests), more independent candidates, and a decision step that keeps good answers. Reflection text and role-play add little on their own. Self-written tests help only in systems whose tests are mostly right, and they are the main source of harm otherwise.

### Cited Findings
- **Trusted tests vs generated tests.**
  - CodeSim tried adding self-generated I/O examples chosen by self-consistency: ChatGPT HumanEval accuracy fell to 78% (a 9.3-point drop). Adding 5 real extra I/Os from HumanEval-ET raised it from 86% to 89%. Quote: "generating additional I/Os is a non-trivial task that may negatively impact final outcomes." — [CodeSim](https://arxiv.org/html/2502.05664)
  - MapCoder: "Debugging Agent does not require any additional test case generation in the pipeline"; removing the debugging agent (which uses sample I/O) drops HumanEval by 17.5%; removing planning drops it 16.7% on average. — [MapCoder](https://arxiv.org/html/2405.11403)
  - AdaCoder uses only the sample tests from the prompt and says this avoids noise from incorrect generated tests. — [AdaCoder](https://arxiv.org/html/2504.04220)
  - LDB's limitation section says correct test cases are mandatory for the method. — [LDB](https://arxiv.org/html/2402.16906v6)
  - RethinkMCTS: for the case where public tests pass, direct LLM self-evaluation gave HumanEval 94.51 vs 93.29 with self-generated tests. — [RethinkMCTS](https://arxiv.org/html/2409.09584)
- **Self-written tests, when they do carry gain.** CodeCoR without its test agent: HumanEval 86.6 to 45.1; without test pruning 86.6 to 77.4; without repair agent 86.6 to 75.6 (GPT-3.5). AgentCoder: programmer alone 61.0; plus test designer 64.0; plus executor 64.6; full system 79.9. — [CodeCoR](https://arxiv.org/html/2501.07811), [AgentCoder](https://arxiv.org/html/2312.13010)
- **Writing tests separately from the code.** AgentCoder: one agent writing both code and tests gets test accuracy 61.0% vs 87.8% for a separate test designer, and pass@1 71.3 vs 79.9 on HumanEval (GPT-3.5). — [AgentCoder](https://arxiv.org/html/2312.13010)
- **Reflection text.** Reflexion's own ablation: removing self-reflection but keeping tests gives 0.60, equal to base. RethinkMCTS: "rethink" (rewrite the erroneous thought) vs reflection: HumanEval 94.51 vs 93.29 and lower tokens (36,678 vs 57,027). "Try Again, Don't Look Back": feedback minus placebo is +0.000, +0.026, +0.008 at 1.5B, 3B, 7B, none significant. — [Reflexion](https://arxiv.org/html/2303.11366), [RethinkMCTS](https://arxiv.org/html/2409.09584), [Try Again](https://arxiv.org/html/2607.26117)
- **More samples.** Olausson et al. attribute the efficacy of repair mainly to "the diversity of the base samples that are generated up-front". RethinkMCTS's 16-sample base row (Q2). Self-Debugging claims the opposite for its setting: it matches baselines that generate more than 10 times as many candidates (reported for Spider text-to-SQL). — [Olausson et al.](https://arxiv.org/html/2306.09896v5), [Self-Debugging](https://arxiv.org/html/2304.05128)
- **Planning.** CodeSim and MapCoder credit planning (ablation numbers above for MapCoder). For a 7B model without fine-tuning, MapCoder-Lite reports chain-of-thought (5.66%) and self-planning (9.43%) below direct prompting (18.87%) on xCodeEval. — [MapCoder-Lite](https://arxiv.org/html/2509.17489)
- **Multi-agent roles.** "Two Calls Beat Five Agents" (independent preprint, Qwen2.5-7B-Instruct): direct 96.3% on HumanEval, five-role pipeline 56.0% with JSON hand-offs and 81.7% with plain text. — [Two Calls](https://arxiv.org/html/2607.26922v1)
- **The keep decision.** QualityFlow: "Perhaps for program synthesis, what matters is not to produce the correct solution somewhere in the workflow, but rather to identify and retain them as the final answers." Its code quality checker (imagined execution) vs a yes/no critic: MBPP 94.2 vs 78.8. — [QualityFlow](https://arxiv.org/html/2501.17167)

### Inferences
- Ranking for our setting, from strongest to weakest support: (1) evidence from the docstring's own examples, (2) more independent samples with a selection rule, (3) a conservative accept/keep step, (4) execution traces, (5) planning, (6) reflection text, (7) role decomposition. Items 5 to 7 have negative or null evidence at 7B.
- The CodeCoR and AgentCoder ablations that show big gains from test agents are on GPT-3.5 and HumanEval original tests; they do not transfer to a model whose test suites are fully correct less than half the time (Q4).

### Gaps
- No paper ablates all of these in one harness with one small model under EvalPlus. That is a gap our paper could fill at small scale.

## Q4. False alarms: how often self-written tests are wrong, and methods that validate tests first

### Takeaway
For a 7-8B model, roughly 15-37% of individual generated test cases are wrong and more than half of generated test suites contain at least one wrong test. A wrong test in the loop is very costly: one system lost 36 points on MBPP at the first debug round when it trusted its tests. Published test validators either need labels and token probabilities (VALTEST), or have weak precision (QualityFlow's test checker at about 61%), so the more reliable published fix is to avoid acting on test failures unless a separate check agrees.

### Cited Findings
- **Per-model test accuracy, 2501.12793 (tests written from the spec).** Share of test outputs that are correct / share of problems where the whole suite is correct:
  - Qwen2.5-Coder-7B: HumanEval 84.85% / **44.50%**; MBPP 77.33% / **44.44%**.
  - Llama-3-70B: HumanEval 84.69% / 49.39%; MBPP 82.08% / 51.85%.
  - GPT-4o: HumanEval 89.77% / 59.15%; MBPP 85.60% / 58.73%.
  - Claude 3.5 Sonnet: HumanEval 89.14% / 56.71%; MBPP 87.37% / 58.47%.
  - Generated inputs are valid 94-98% of the time; the errors are in expected outputs.
  - Source: [Chen et al. 2025](https://arxiv.org/html/2501.12793v1)
- **VALTEST (arXiv 2411.08254v2), validity rate of generated tests before filtering.** HumanEval: GPT-4o 0.83, GPT-3.5 0.74, **Llama 3.1 8B 0.63**, Qwen2.5-Coder 0.84. MBPP: 0.70, 0.60, **0.53**, 0.67. — [VALTEST](https://arxiv.org/html/2411.08254v2)
- **QualityFlow:** "62% of LLM-synthesized tests are incorrect" (Sonnet, MBPP; 70.62% for Opus). Trusting them without the code quality checker: MBPP pass@1 at self-debug epoch 1 fell from 93% to 56.8%; HumanEval from 98.17% to 79.88%; final MBPP 80.2% without the checker vs 94.2% with it. — [QualityFlow](https://arxiv.org/html/2501.17167)
- **AgentCoder test designer accuracy** (share of tests that pass the canonical solution): GPT-3.5 87.8% HumanEval / 89.9% MBPP; GPT-4 89.6% / 91.4%; plain GPT-3.5 47.0% / 57.2%. The paper has no mechanism for detecting wrong tests. — [AgentCoder](https://arxiv.org/html/2312.13010)
- **Seeing wrong code makes tests worse (Huang et al., arXiv 2409.09464).** 11 models including Llama3-8B, CodeLlama-7B, DeepSeek-Coder-6.7B, StarCoder2-7B. Test accuracy averaged over HumanEval/MBPP/APPS: task plus correct code 73.9% vs task plus incorrect code 47.1%. Tests written while seeing incorrect code pass that incorrect code more often (34.8% vs 26.3%). Recommendation: if code correctness is not guaranteed, give the test writer only the task description. Models are less misled by their own code (gap 8.5%) than by external code (17.1%). — [Huang et al.](https://arxiv.org/html/2409.09464v3)
- **Methods that validate tests:**
  - *VALTEST:* entropy over the top-5 token probabilities of the test's input and expected-output tokens, fed to a trained ensemble classifier. Validity after filtering: HumanEval Llama 3.1 8B 0.63 to 0.77, Qwen2.5-Coder 0.84 to 0.94; MBPP 0.53 to 0.61 and 0.67 to 0.82. Expected-output features matter most. Cost: mutation score falls 3-7% and line coverage falls (HumanEval 0.95 to 0.90). Training labels come from ground-truth solutions. Plugged into Reflexion with o3-mini on BigCodeBench: pass@1 0.30 to 0.37 (Hard) and 0.56 to 0.67 (Full). Repairing invalid tests with chain-of-thought instead of dropping them gave slightly lower validity than filtering (HumanEval 0.91 vs 0.92; MBPP 0.78 vs 0.83) with higher mutation score. — [VALTEST](https://arxiv.org/html/2411.08254v2)
  - *QualityFlow test quality checker:* recall about 79%, precision about 61%, accuracy about 55% (Sonnet, MBPP). Removing it changes MBPP only 94.2 to 93.4. The component that protects the result is the code quality checker (accuracy 96.2, precision 97.68, recall 98.30 on MBPP), which emulates execution in chain-of-thought and accepts code before any debugging can touch it. — [QualityFlow](https://arxiv.org/html/2501.17167)
  - *CodeCoR:* a prompt classifies generated tests and prunes empty-input, incomplete and invalid ones; removing pruning drops HumanEval 86.6 to 77.4 (GPT-3.5). No accuracy of the pruning step is reported. — [CodeCoR](https://arxiv.org/html/2501.07811)
  - *CodeT (arXiv 2207.10397), abstract only:* dual execution agreement between sampled programs and sampled tests; HumanEval pass@1 65.8% with code-davinci-002, +18.8 absolute. It selects among candidates rather than repairing. — [CodeT](https://arxiv.org/abs/2207.10397)
  - *ConVerTest and CoCoEvo:* seen only in search snippets (self-consistency plus verification prompts plus dual execution agreement; co-evolution of programs and tests). Not read. — [search result, survey](https://arxiv.org/html/2511.21382v2)

### Inferences
- Our pilot's false-alarm rate fits these numbers. If only about 44% of a 7B model's suites are fully correct, then "failed at least one own test" is weak evidence that the code is wrong; in our 84 flagged tasks, 51 first answers were in fact correct (61%).
- Two label-free versions of VALTEST's signal are available to us with Ollama: (a) sample the expected output for a fixed input several times and keep the test only if the outputs agree, and (b) use output-token log-probabilities if the runtime exposes them. VALTEST's finding that expected-output uncertainty is the informative feature supports (a). Neither has been evaluated in the literature at 7-9B without a trained classifier.
- QualityFlow's result generalises our design choice: the test checker is too weak to carry the system, so the system protects correct code by accepting it early through a separate spec-only check. That is the same shape as "keep by default plus spec-only output prediction".
- Because the model is less misled by its own code than expected but still misled, the test writer should never see the candidate code (2409.09464 and AgentCoder's single-agent ablation agree).

### Gaps
- No paper reports the test-suite-level false-alarm rate (correct code flagged) for Qwen 7-9B under EvalPlus as a number; 2501.12793 has it only in a figure.
- Whether sampling agreement on expected outputs reaches VALTEST-level precision at 9B without labels is untested.
- "Shared misreading" (model's tests and code wrong in the same way, giving false passes) is not separated from false alarms in any of these papers. See `verification_limits.md` Q3.

## Q5. Anchoring, repair vs fresh resampling, and the explore-exploit view

### Takeaway
Beyond the anchoring evidence already in `semantic_diversity.md`, the new material is quantitative: per-condition accuracies at 7B show blind resampling within about 1 point of the best repair condition at less than half the tokens; debugging effectiveness decays within one or two attempts for small models; and clearing the context and restarting recovers 4 to 10 points for 7-8B models on HumanEval. REx gives a principled budget rule but was only tested on large models.

### Cited Findings
- **"Try Again, Don't Look Back" (arXiv 2607.26117, July 2026, single independent author; now read in full).** Qwen2.5-Coder 1.5B/3B/7B (Q4_K_M), MBPP+ (378 tasks), pass@1 after up to 8 retries at T=0.8:
  - 7B: resample 0.820 (49k output tokens); placebo (failed code shown, no diagnosis) 0.802 (59k); execution feedback 0.810 (55k); reflect 0.828 (122k).
  - 3B: resample 0.778; placebo 0.709; feedback 0.735; reflect 0.743.
  - 1.5B: resample 0.749; placebo, feedback and reflect all 0.688.
  - Replication on DeepSeek-Coder: placebo minus resample is -0.138 at 1.3B and -0.045 at 6.7B. The anchoring penalty correlates with baseline pass@1 at r=0.96 over six configurations (descriptive).
  - Caveat stated by the author: feedback quotes failing inputs from the scoring suite, i.e. it uses correct hidden tests, which should favour the feedback arm.
  - Source: [Try Again](https://arxiv.org/html/2607.26117)
- **Debugging Decay Index (arXiv 2506.18403), 18 models on HumanEval.** Fitted decay constants give a half-life of debugging effectiveness of about 0.6 attempts for Llama3.1 8B and about 1.5 attempts for DeepSeek-Coder 6.7B and Qwen2.5-Coder. A "fresh start" (clear history, restart from the problem, same six-attempt budget) gave: Llama3.1 8B 72.56 to 82.32; CodeGemma 7B 66.46 to 71.95; Granite3.3 8B 82.32 to 86.59; Mistral Instruct 54.27 to 62.80; DeepSeek-Coder-V2 16B 84.15 to 92.07; Qwen2.5-Coder 94.16 to 95.12; Codestral 22B 89.02 to 88.41. The paper's text and tables disagree in places on the decay constants, and the abstract's "60-80% within 2-3 attempts" is not broken out per model. — [DDI](https://arxiv.org/html/2506.18403)
- **REx (NeurIPS 2024, arXiv 2405.17503).** Treats each candidate program as a bandit arm with prior Beta(1 + C·h, 1 + C·(1 − h)), where h is the fraction of tests passed; each failed refinement of a program adds 1 to the second parameter, so heavily refined programs are chosen less. Thompson sampling picks what to refine next. Reported savings: about 2x fewer LLM calls on APPS-Competition, 2-5x on loop invariants, 1.1-1.6x on ARC; "only modestly more effective" in the large-compute limit. Models: GPT-4, GPT-3.5, Claude 3.5 Sonnet, Llama-3.1-405B. The paper restates that with basic policies refinement's gains are "marginal compared to repeatedly sampling i.i.d. programs". — [REx](https://arxiv.org/html/2405.17503v3)
- **Rounds of repair.** 2604.10508: two rounds capture 76-95% of the achievable gain (with benchmark tests as feedback). LDB: Self-Debugging nearly stops improving after about 2 iterations. AdaCoder: "Iterative refinement offers no substantial effectiveness but causes significant increase in inference cost." — [Arimbur 2026](https://arxiv.org/html/2604.10508v1), [LDB](https://arxiv.org/html/2402.16906v6), [AdaCoder](https://arxiv.org/html/2504.04220)

### Inferences
- At 7B the best published repair arm (reflect, 0.828) and blind resampling (0.820) differ by 3 tasks out of 378, with correct tests as feedback. With self-written tests the repair arm can only do worse. Fresh resampling is the right default generator of challengers for our model.
- A REx-like rule adapted to our setting: the heuristic h should be computed only on trusted evidence (docstring examples, agreement cluster size), and any single candidate should get at most one or two repair attempts before the budget goes back to fresh samples.
- If we keep any repair step at all, the DDI and "two rounds" results say to cap it at 1-2 rounds and restart from the spec afterwards.

### Gaps
- REx has no small-model result and no result with noisy (self-written) tests in the heuristic.
- 2607.26117 and 2506.18403 are not peer reviewed as far as I could find; 2506.18403 has internal inconsistencies.

## Q6. When not to revise: gating and keep-or-revise decisions

### Takeaway
The literature that measures revision as a policy finds that unconditional revision breaks many correct answers, that raw uncertainty signals are poor gates for code, and that the gates that work are either execution-based verification or a strong default toward keeping. No published code paper offers a label-free keep-or-revise gate validated on a 7-9B model with EvalPlus; this is open ground.

### Cited Findings
- **"When Uncertainty Isn't Enough" (arXiv 2608.14659).** Llama-3.2-3B, Qwen2.5-Coder-3B, DeepSeek-Coder-1.3B on HumanEval (only 31 held-out problems) and BigCodeBench (155 tasks). Five uncertainty signals (mean token entropy, verbalized confidence, P(True), prompt-ensemble entropy, semantic entropy probes). Uncertainty-triggered self-correction changed HumanEval pass@1 by -9.68, -3.23 and -3.23 points for the three models; verification-based self-correction (execution feedback) changed it by +6.45, +6.45 and +25.81. Quote: "Only verification-based self-correction reliably improves Pass@1." Broken/fixed counts are not reported. — [Rakasi et al.](https://arxiv.org/html/2608.14659)
- **"Two Calls Beat Five Agents" (arXiv 2607.26922, independent preprint, Qwen2.5-7B-Instruct, HumanEval original tests).** Ungated critique-and-revise second call: **fixed 4, broke 51**, 95.1% to 66.5%. A gate that skips the second call for any complete code block, plus a prompt that answers CORRECT unless a specific bug is identified: 0 fixed, 0 broken. No gate but the non-coercive prompt: 2 fixed, 0 broken (96.3%). Gate with a force-rewrite prompt: 1 broken. — [Two Calls](https://arxiv.org/html/2607.26922v1)
- **"When Should LLMs Trust Their Own Revisions?" (arXiv 2609.35832), abstract only, QA not code.** 29 open-weight models on BoolQ, GSM8K, Corr2Cause; compares keep-initial, always-revise, and an instance-level gate. Llama-3.1-8B gains 25.5 points on GSM8K from refinement while 19.1% of initially correct answers become wrong. Learned gating helps in some settings; an unconditional policy is better in others. Quote: "Aggregate accuracy can conceal substantially different revision behavior". — [Zhang 2026](https://arxiv.org/abs/2609.35832)
- **QualityFlow** gates debugging behind a code quality checker and adds a "revert" step; removing revert gives MBPP 93.6 vs 94.2. — [QualityFlow](https://arxiv.org/html/2501.17167)
- **AdaCoder** only enters its planning/repair phase if the first, plan-free attempt fails the prompt's sample tests. — [AdaCoder](https://arxiv.org/html/2504.04220)
- **CoRefine (arXiv 2602.08948), search snippet only, reasoning benchmarks:** a small learned controller decides halt / re-examine / try another approach; 92.6% precision when it halts confidently. — [CoRefine](https://arxiv.org/html/2602.08948v1)

### Inferences
- The fixed-4-broke-51 result with a 7B Qwen model is the closest published analogue of our 12-fixed-18-broken result and shows the same asymmetry, more strongly, when the revise prompt presumes a bug.
- Prompt wording acts as part of the gate: "answer CORRECT unless you can name a specific bug" turned 51 breaks into 0. Any reviewer or reflector prompt we keep should have that default.
- Reporting fixed and broken counts separately, as we already do, is itself uncommon; several papers here (2604.10508, 2608.14659, 2501.12793) do not report regressions. It is worth stating as a methodological contribution.
- The gates with support are evidence-based (execution on trusted tests) rather than confidence-based. For tasks where the docstring has no examples, no supported gate exists and keep-by-default is the defensible choice.

### Gaps
- 2609.35832's gate features and full results were not read.
- I found no code-generation paper that learns or calibrates a keep-or-switch threshold without ground-truth labels.

## Q7. Feeding execution evidence rather than opinions

### Takeaway
Runtime evidence (variable states, traces) is the one feedback form that did not hurt Qwen2.5-Coder-7B in the self-generated-test setting, but its measured gain there is tiny (about one task on HumanEval). Larger gains from trace debugging (LDB) come with correct visible tests and shrink to about zero on a 15B model on HumanEval.

### Cited Findings
- **In-execution debugging, 2501.12793.** The model is shown intermediate runtime states and judges them against the spec, without relying on the self-written expected outputs. Qwen2.5-Coder-7B: HumanEval 86.0 / 81.7 to 86.6 / 82.3; MBPP 84.7 / 70.6 to 85.2 / 72.0. Llama-3-70B: HumanEval 79.9 / 73.8 to 83.5 / 74.4, but MBPP+ 71.2 to 69.6. Claude 3.5 Sonnet HumanEval 94.5 / 89.0 to 93.9 / 87.2 (slightly worse). Quote: in-execution self-debugging "consistently outperforms post-execution approach on both basic and competitive tasks". — [Chen et al. 2025](https://arxiv.org/html/2501.12793v1)
- **LDB.** Splits the program into basic blocks, records variable values after each block on a failing visible test, and has the model judge each block. Block-level beats line-level and function-level (GPT-3.5 HumanEval 82.9 vs 80.5 vs 79.9; CodeLlama-34B 55.5 vs 53.7 vs 53.7). Cost: about 23K tokens and 6.2 turns per task for GPT-3.5, 52K tokens and 7.8 turns for CodeLlama-34B. Bug localization accuracy 93.7% on HumanEval. StarCoder-15B HumanEval gain +0.6. — [LDB](https://arxiv.org/html/2402.16906v6)
- **Self-Debugging without execution.** With Codex on MBPP and no code execution, simple feedback dropped accuracy to 57.6 (baseline 61.4), while model-simulated trace feedback reached 66.2. — [Self-Debugging](https://arxiv.org/html/2304.05128)
- **Simulated execution as a checker.** QualityFlow's imagined-execution checker vs a yes/no critic: 94.2 vs 78.8 on MBPP (Sonnet). CodeSim verifies the plan by simulating it on the sample I/O before coding, and debugs by simulating the code on failing sample I/O. — [QualityFlow](https://arxiv.org/html/2501.17167), [CodeSim](https://arxiv.org/html/2502.05664)
- **RethinkMCTS** block-level analysis of the failing public test: HumanEval 89.1 vs 86.6 without it (GPT-3.5). — [RethinkMCTS](https://arxiv.org/html/2409.09584)

### Inferences
- Execution evidence helps in proportion to how trustworthy the trigger is. With correct visible tests it gives +6 to +9 on GPT-3.5; with self-written tests on a 7B model it gives about +0.6. The trace does not remove the false alarm; it only gives the model a chance to notice the test is wrong.
- The useful transfer for us is the direction of the question. Instead of "the test failed, fix the code", show real computed values on a spec-like input and ask whether each value follows from the spec. Our spec-only output-prediction check already does the output-level version of this; a trace version would add intermediate values for the cases where the two candidates disagree.
- Small-model trace reading is expensive in tokens and may hit the same truncation problem noted in `verification_limits.md`. Any trace shown should be short (final value plus a few named intermediates on a short input).

### Gaps
- No ablation isolates "real trace on a disagreement input, judged against spec" as a selection signal between two candidates (as opposed to a repair signal) at 7-9B.
- Counterexample-guided approaches that use candidate disagreement inputs are covered in `verification_limits.md` Q2; I found nothing new here beyond those.

## Q8. What is reported for small open models, and whether gains survive EvalPlus

### Takeaway
At 7-14B the reported effect of agentic methods ranges from clearly negative to modestly positive, and depends more on whether trusted sample tests are used and on output-format robustness than on the agent design. Under EvalPlus the gains that exist are roughly halved. No dedicated multi-method replication at this scale under EvalPlus was found.

### Cited Findings
- **Reflexion on Qwen2.5-Coder-14B (LessonL paper, arXiv 2505.23946).** Single-shot 0.866 HumanEval / 0.817 HumanEval+ / 0.831 MBPP / 0.741 MBPP+. Reflexion 0.902 / 0.841 / 0.889 / 0.765. MapCoder 0.890 / 0.823 / 0.862 / **0.679**. MoA 0.909 / 0.872 / 0.897 / 0.770. LessonL 0.915 / 0.878 / 0.899 / 0.765. So Reflexion's gain is +3.6 on HumanEval but +2.4 on HumanEval+, and +5.8 on MBPP but +2.4 on MBPP+. The fetched text does not say which tests Reflexion's loop used in this reimplementation. — [LessonL](https://arxiv.org/html/2505.23946)
- **Self-debugging on Qwen2.5-Coder-7B under EvalPlus (2501.12793):** all post-execution variants at or below one-pass on HumanEval+ (81.7 to 79.3 / 75.6) and MBPP+ (70.6 to 69.8 / 69.0). The loss is larger on plus than on base for the detail variant on HumanEval (-2.5 base, -6.1 plus). — [Chen et al. 2025](https://arxiv.org/html/2501.12793v1)
- **Multi-agent frameworks on open models (AdaCoder, arXiv 2504.04220), HumanEval original tests, pass@1: direct / AgentCoder / MapCoder / INTERVENOR / Self-Collaboration.**
  - CodeLlama-Python-7B: 32.69 / 31.71 / 52.44 / 40.85 / 31.71.
  - CodeLlama-Python-13B: 36.65 / 35.98 / 59.15 / 48.17 / 41.46.
  - DeepSeek-Coder-1.3B: 49.39 / 34.15 / 60.37 / 53.05 / 42.07.
  - DeepSeek-Coder-6.7B: 58.54 / 60.37 / 67.68 / 67.68 / 40.85.
  - DeepSeek-Coder-33B: 64.63 / 46.95 / 67.68 / 67.07 / 45.12.
  - Average change: AgentCoder -8.29%, Self-Collaboration -10.55%, MapCoder +38.86%, INTERVENOR +18.59%. Token cost multiples: 10.44x, 20.53x, 23.02x, 10.65x.
  - AdaCoder itself (plan-free first try, then rule-based fixes for superficial errors and an LLM-written plan from real error feedback, sample tests only, at most five iterations): CodeLlama-Python-7B 32.69 to 63.41; DeepSeek-Coder-1.3B 49.39 to 76.83.
  - Quote: "AgentCoder and Self-Collaboration show poor generalizability with degraded performance."
  - Note: the frameworks that hurt (AgentCoder, Self-Collaboration) rely on generated tests or role-play; those that help (MapCoder, INTERVENOR, AdaCoder) use the prompt's sample tests. The direct baselines here are low for these models, and AdaCoder's headline figures are not fully consistent with its tables.
  - Source: [AdaCoder](https://arxiv.org/html/2504.04220)
- **MapCoder on Qwen2.5-7B without fine-tuning (MapCoder-Lite, arXiv 2509.17489).** xCodeEval: direct 18.87% vs MapCoder 13.21% (29 format failures). HumanEval: MapCoder 70.73% with 14 format failures; MBPP 67.51% with 68 format failures. After LoRA distillation: HumanEval 82.93%, MBPP 84.63%. Quote: existing multi-agent solutions "either rely on costly large-scale (>30B) models or collapse when downsized to small open-source models." — [MapCoder-Lite](https://arxiv.org/html/2509.17489)
- **CodeSim with Gemma2-9B:** average 75.8% over its basic benchmarks (the per-benchmark and baseline rows did not render). — [CodeSim](https://arxiv.org/html/2502.05664)
- **Starchat-beta with Reflexion:** 0.26 to 0.26 (Q1). **StarCoder-15B with LDB on HumanEval:** +0.6 (Q2).
- **Small models with correct tests as feedback:** Llama 3.1 8B +9.8 HumanEval and +16.0 MBPP with benchmark tests (2604.10508); DeepSeek-Coder-1.3B +25.81 with verification-based correction on 31 HumanEval problems (2608.14659). — [Arimbur 2026](https://arxiv.org/html/2604.10508v1), [Rakasi et al.](https://arxiv.org/html/2608.14659)
- **Local-model pipeline result:** Qwen2.5-7B-Instruct direct 96.3% vs five-agent pipeline 81.7% on HumanEval (Q3). — [Two Calls](https://arxiv.org/html/2607.26922v1)

### Inferences
- Three separate causes of small-model failure appear in these papers, and they are worth distinguishing in our write-up: wrong self-written tests (2501.12793, AgentCoder rows in AdaCoder), anchoring on failed code (2607.26117), and format or protocol breakage in multi-step pipelines (MapCoder-Lite, Two Calls). Only the first two are about reasoning.
- The EvalPlus effect has a simple reading: a loop that only sees a few visible or self-written tests can fix what those tests show, while EvalPlus mostly adds edge cases those tests never exercise. Gains measured on original HumanEval/MBPP tests therefore overstate true correctness gains. LessonL's Reflexion row (+3.6 base vs +2.4 plus; +5.8 vs +2.4) is the cleanest published example I found.
- MapCoder's results conflict across papers at small scale (large gains in AdaCoder's table on original tests; a loss on MBPP+ at 14B in LessonL; format collapse at 7B in MapCoder-Lite). Treat MapCoder at 7-9B as unproven.

### Gaps
- No dedicated replication study was found that runs Reflexion, LDB, MapCoder, LATS etc. on several 7-15B models and scores all of them with EvalPlus. This appears to be a real gap as of this search.
- "Code in Harmony: Evaluating Multi-Agent Frameworks" (OpenReview id URUMBfrHFy) could not be read (blocked by a verification page).
- CodeSim's and MapCoder's small-model tables (Gemma2-9B, Mistral-7B) were not extractable.

## Q9. Concrete design ideas to test with one 9B model

### Takeaway
The literature supports extending Keep-or-Switch along four lines: make the docstring's examples the only tests that can trigger a change, validate any self-written test by output agreement before it counts, replace repair with capped fresh restarts under a simple budget rule, and use short real-execution evidence judged against the spec for the final decision. Each idea below is an inference from the cited findings; none has been shown at 9B under EvalPlus.

### Cited Findings
(Evidence is cited in Q1-Q8; the pointers below name the supporting source for each idea.)
- Sample-I/O-only loops outperform generated-test loops, and adding generated I/O cost CodeSim 9.3 points. — [CodeSim](https://arxiv.org/html/2502.05664)
- Expected-output uncertainty separates valid from invalid tests. — [VALTEST](https://arxiv.org/html/2411.08254v2)
- Accepting code through a spec-only emulated-execution check before debugging protects correct answers (94.2 vs 80.2 on MBPP). — [QualityFlow](https://arxiv.org/html/2501.17167)
- A non-coercive review prompt removed breakage for a 7B model (51 broken to 0). — [Two Calls](https://arxiv.org/html/2607.26922v1)
- Fresh restarts beat continued debugging for 7-8B models. — [DDI](https://arxiv.org/html/2506.18403), [Try Again](https://arxiv.org/html/2607.26117)
- Tests written without seeing the code are more accurate. — [Huang et al.](https://arxiv.org/html/2409.09464v3), [AgentCoder](https://arxiv.org/html/2312.13010)
- A rule-based fixer for superficial errors plus plan-free first attempt worked on 1.3-7B models. — [AdaCoder](https://arxiv.org/html/2504.04220)
- Thompson-sampling budget allocation with a penalty per failed refinement. — [REx](https://arxiv.org/html/2405.17503v3)

### Inferences
Ideas, ordered by expected value for effort:

1. **Two-tier evidence, with only tier 1 allowed to overturn the kept answer on its own.** Tier 1: the docstring's own examples, executed. Tier 2: everything self-generated. A candidate that fails a tier-1 example is discarded outright; tier-2 failures only open a challenge. Test: count how many of our 84 flagged tasks have a tier-1 failure, and what share of those are real alarms.
2. **Vote on tests before voting on code.** Write test inputs from the spec only (never show code). For each input, sample the expected output k times from the spec; keep the test only if the outputs agree (for example all of 3, or at least 4 of 5). Report test validity before and after against the canonical solution, as VALTEST does, plus the lost coverage. This is a label-free form of VALTEST and directly targets the 44% suite-correctness figure.
3. **Report the false-alarm rate as a first-class result.** For each method: share of flagged tasks whose first answer was correct, then fixed and broken counts, on base and plus tests. Add the equal-budget baseline "n fresh samples plus the same selection rule" (as in Olausson et al. and RethinkMCTS's 16-sample row), so any gain is not just a sampling effect.
4. **Replace the repair loop with capped restarts.** At most one repair attempt per candidate, then return to fresh blind samples from the spec. A light REx-style rule: priority = trusted evidence (tier-1 passes, agreement cluster size) minus a penalty per failed repair. Compare against pure resampling at equal tokens.
5. **Non-coercive reviewer wording.** Wherever the model is asked to judge the kept answer, the prompt should default to "correct unless you can name a specific input and the wrong output it produces", and that named input should then be executed. A claim that does not reproduce is dropped. This turns an opinion into a checkable counterexample.
6. **Short real-execution evidence for the final decision.** On the disagreement inputs already chosen by Keep-or-Switch, show each candidate's actual return value (and optionally two or three named intermediate values) and ask which follows from the spec, rather than asking the model to predict the output from scratch. Compare with the current spec-only prediction check; keep both blind to which candidate is the incumbent. Risk: the model may rationalise the shown value, so the spec-only prediction should stay as the primary check and the trace as a tie-breaker.
7. **Deterministic fixer for superficial failures.** Syntax errors, missing imports, wrong function name, and truncation can be repaired or retried by rules without any LLM judgment. This recovers real alarms at zero false-alarm cost and removes them from the pool the risky decision has to handle.
8. **Plain-text hand-offs.** Keep every inter-role message as plain text or a single code block; avoid JSON or XML schemas, which caused 14 to 68 pipeline failures per benchmark for a 7B model in MapCoder-Lite and a 25-point gap in "Two Calls".
9. **Stratify by whether the docstring has examples.** My understanding (not checked against a source here; verify in our own data) is that HumanEval prompts usually carry docstring examples while MBPP prompts carry at most one assert. If so, tier-1 evidence is much thinner on MBPP, and results should be reported separately. Reflexion's own MBPP loss and the larger MBPP+ losses in 2501.12793 suggest this is where keep-by-default matters most.

Honest expectations: on HumanEval-style tasks with a 7-9B model, the published ceiling for label-free gains over one-pass under EvalPlus is small (about +0.6 to +2.4 points in 2501.12793 and LessonL). Avoiding the losses that Reflexion-style loops incur (2 to 6 points on plus tests) is itself a publishable result, and our 57-vs-45 comparison with 0 broken is in line with that.

### Gaps
- None of ideas 1-9 has a published evaluation at 7-9B with EvalPlus scoring and no hidden tests; the supporting numbers come from larger models, from original-test scoring, or from loops with correct tests.
- The interaction between idea 2 (test voting) and shared misreadings is unknown: agreement on an expected output filters unstable tests but not consistently wrong ones (see `verification_limits.md` Q1 and Q3).
