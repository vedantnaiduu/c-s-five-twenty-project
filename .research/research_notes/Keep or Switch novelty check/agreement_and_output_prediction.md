# Agreement-based selection and spec-only output prediction: prior work vs Keep-or-Switch

Reading notes on method: facts below were read from arXiv HTML/abstract pages or (for LLMCodeChoice) the extracted PDF text. Where only an abstract or a search snippet was read, the item is marked "(abstract only)" or "(search snippet only, unverified)". ExPairT-LLM (arXiv 2511.10855) was deliberately not read; another researcher covers it.

## 1. Agreement-based selection (CodeT, MBR-exec, AlphaCode, B4, S*, rerankers, 2025-2026 work): what is the same as ours, and what do they say about shared misreadings and small models?

### Takeaway
Picking the candidate with the highest behavioural agreement on generated inputs is fully standard (AlphaCode clustering, MBR-exec, CodeT, B4, S* stage 1, DiffCodeGen 2026, which even uses fuzzed inputs). Every one of these papers that discusses limits concedes the same failure: if most candidates share a misreading, agreement confidently picks the wrong program; B4 and DiffCodeGen state it as an explicit unhandled assumption, and LLMCodeChoice measures it (per-input majority correct only 68.2% of the time).

### Cited Findings
- CodeT (Chen et al., arXiv 2207.10397; ICLR 2023 per common citation, venue not shown on the arXiv page): the same model generates tests; "dual execution agreement" scores a sample by agreement with generated tests and with other samples. HumanEval pass@1 raised to 65.8%, an absolute gain of 18.8% over code-davinci-002. (abstract only) — [arXiv 2207.10397](https://arxiv.org/abs/2207.10397)
- MBR-exec (Shi et al., EMNLP 2022): runs candidates on a small number of test inputs and selects the program whose execution results agree most with the others; no expected outputs needed. (abstract only; no numbers on the page) — [arXiv 2204.11454](https://arxiv.org/abs/2204.11454)
- B4 (arXiv 2409.08692) frames selection as MAP inference over a solutions-by-tests passing matrix with Beta priors. Stated assumptions: correct solutions pass the same tests; solution and test correctness are independent; each pass/fail depends only on its own solution and test. Its limitations say independence "may be broken by other unobserved factors hidden in the code", e.g. incorrect solutions with similar structure and error types, and leaves this to future work. It also acknowledges that when an LLM misreads a problem, incorrect tests may match incorrect solutions. — [arXiv 2409.08692](https://arxiv.org/html/2409.08692)
- B4 theory: CodeT needs a high fraction of correct solutions; under a low fraction its error probability converges to 1 as the number of solutions grows. MaxPass needs many correct tests. — [arXiv 2409.08692](https://arxiv.org/html/2409.08692)
- B4 small-model coverage: evaluated with CodeLlama-7B-Python and DeepSeek-Coder-6.7B-Instruct (plus Codex, CodeGen-16B, StarCoder) on HumanEval, MBPP, APPS, with 100 solutions and 100 tests per task. Reported gains vs CodeT: 6.1%-7.5% relative on discriminative problems, 10.1%-12.0% on hard problems, up to 50% over the strongest heuristic on APPS competition. — [arXiv 2409.08692](https://arxiv.org/html/2409.08692)
- S* (arXiv 2502.14382): stage 1 clusters N candidates by outputs on LLM-generated inputs; stage 2, for each pair of clusters, has the LLM write "adaptive" distinguishing inputs, runs both samples, and has the LLM pick the better one from the execution results; top-scoring cluster wins. The paper states the design avoids having the model predict outputs. — [arXiv 2502.14382](https://arxiv.org/html/2502.14382)
- S* with Qwen2.5-Coder-7B on LiveCodeBench v2 (zero-shot / majority vote / self-debugging / S*): 29.4 / 40.5 / 39.9 / 54.4. On CodeContests: 1.8 -> 10.9 (oracle 12.1). — [arXiv 2502.14382](https://arxiv.org/html/2502.14382)
- S* selection-policy ablation, LiveCodeBench v4, N=8, Qwen2.5-Coder-7B (public tests only / generated tests / LLM judge / adaptive input synthesis): 42.3 / 42.3 / 42.3 / 44.5; average over models 53.8 / 53.1 / 55.6 / 57.5. The paper says generated tests "frequently fail to provide reliable outputs" and that "LLM-based judging alone often struggles to predict program behavior accurately". — [arXiv 2502.14382](https://arxiv.org/html/2502.14382)
- DiffCodeGen, "Code Generation by Differential Test Time Scaling" (He et al., arXiv 2605.20473, 19 May 2026): candidates are run on coverage-guided fuzzer inputs (about one minute), pairwise distance is the fraction of inputs with differing outputs, hierarchical clustering into two clusters, medoid of the larger cluster is returned; no LLM in selection. Qwen2.5-Coder-7B on LiveCodeBench release-v2: 29.4 -> 38.9; GPT-4o-mini 40.9 -> 54.4. — [arXiv 2605.20473](https://arxiv.org/html/2605.20473)
- DiffCodeGen limitation (Section 5.2): the method assumes the largest behavioural cluster is correct; if most candidates share a misconception it "may confidently select an incorrect solution". Its ablation with pointwise/pairwise LLM judges (gpt-4.1-mini) over the differential signal gave 50.85 vs clustering 46.42 for GPT-4.1-nano, within about one point for stronger models; pairwise cost about 100M extra tokens. — [arXiv 2605.20473](https://arxiv.org/html/2605.20473)
- LLMCodeChoice (Fan, Ruan, Mechtaev, Roychoudhury, ISSTA 2024) measured the majority directly: on distinguishing inputs, choosing the output produced by the majority of samples was correct 71.3% (HumanEval+), 66.8% (MBPP+), 68.2% overall. The authors write "the majority is often incorrect". GPT-4, 10 samples per task. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- LLMCodeChoice on CodeT's tests: with GPT-4, over 80% of tasks had at least one wrong generated test, and nearly 25% of generated tests were wrong (about 23 of about 85 per task). — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- AID / TrickCatcher (arXiv 2404.10304): the authors say it is common for LLM-written program variants to produce the same erroneous output as the program under test, which is why they do not use majority voting; 23.2% (TrickyBugs) and 15.0% (EvalPlus) of "useful" variants were themselves buggy. — [arXiv 2404.10304](https://arxiv.org/html/2404.10304)
- BACE (Silva and Perera, arXiv 2603.28653, GECCO 2026): co-evolves code and test populations with Bayesian belief updates; differential tests come from an LLM-written input generator, and each divergent output is stored as a candidate test (one of them "necessarily incorrect"), to be filtered by Bayesian reciprocity rather than by an LLM oracle. Qwen2.5-Coder-7b on an 80-problem LiveCodeBench v6 subset: direct 11.3, CodeSIM 24.2, BACE 29.6. — [arXiv 2603.28653](https://arxiv.org/html/2603.28653)
- MPSC (Huang et al., ACL 2024, arXiv 2309.17272): agreement across solutions, specifications and test cases in a 3-partite graph; with ChatGPT, +15.91% HumanEval, +6.43% MBPP, +9.37% CodeContests. (abstract only) — [arXiv 2309.17272](https://arxiv.org/abs/2309.17272)
- Learned rerankers (different family from ours): LEVER (ICML 2023) trains a verifier on the NL input, program and execution result, gains 4.6% to 10.9% with code-davinci-002 (abstract only) — [arXiv 2302.08468](https://arxiv.org/abs/2302.08468); RankEF, "Sifting through the Chaff" (ASE 2024) trains a ranker with execution-feedback generation, no execution at ranking time, outperforming CodeRanker (abstract only, no numbers) — [arXiv 2408.13976](https://arxiv.org/abs/2408.13976)
- Correlated errors, 2025-2026: "Wisdom and Delusion of LLM Ensembles for Code Generation and Repair" (arXiv 2510.21513) reports consensus-based selection falls into a "popularity trap" that amplifies common but incorrect outputs, while a diversity-based strategy realises up to 95% of the ensemble upper bound (abstract only) — [arXiv 2510.21513](https://arxiv.org/abs/2510.21513). Semantic Triangulation (arXiv 2511.12288, shares author Mechtaev with LLMCodeChoice) argues LLM-generated tests "often corroborate rather than catch errors, especially when the model exhibits correlated errors"; 16% higher probability of selecting a correct program on LiveCodeBench/CodeElo with GPT-4o, DeepSeek-V3, Gemini 2.5 Flash (abstract only) — [arXiv 2511.12288](https://arxiv.org/abs/2511.12288)
- "Consensus is Not Verification" (arXiv 2603.06612), "Semantic Voting" (arXiv 2605.08680), an N-version programming study (arXiv 2606.20158): reported to find strongly correlated errors across samples/models. (search snippet only, unverified) — [search result for arXiv 2603.06612](https://arxiv.org/pdf/2603.06612)

### Inferences
- Our step "run 4 fresh solutions on model-written plus fuzzed inputs, take the most-agreeing one" is MBR-exec/AlphaCode clustering with DiffCodeGen-style fuzzed inputs. It is not novel on its own and should be cited as such.
- The shared-misreading failure is acknowledged everywhere but, in the papers read, is quantified only by LLMCodeChoice (GPT-4) and AID. A small-model measurement of how often the agreement winner is wrong would be a modest empirical addition.
- Our pipeline differs structurally from all of the above in having an incumbent (the first answer, already failing a self-test) and a single challenger, with an asymmetric rule that defaults to keeping. The agreement papers select from a flat pool.

### Gaps
- AlphaCode (arXiv 2203.07814), CodeRanker (arXiv 2206.03865) and "self-consistency for code" were not fetched; statements about them here rest on how other papers describe them.
- I found no paper that reports, for a 7B-9B model, the rate at which the agreement winner is wrong because candidates share a misreading.
- B4's Table 1 per-model numbers were not extracted; the fetch tool flagged that text and table labels were ambiguous.

## 2. Output prediction from the specification (no code shown): who does it and how accurate is it by model size?

### Takeaway
Spec-only output prediction is an established task (LiveCodeBench "test output prediction", TestChain, DuET) and is also what CodeT-style test generation does implicitly. Reported accuracy for 7B-8B models ranges from about 15-34% on LiveCodeBench problems to about 65-80% on HumanEval/MBPP-level tasks, so our 73% (235/324) is in the published range for function-level Python.

### Cited Findings
- LiveCodeBench (arXiv 2403.07974) defines test output prediction: the model gets the problem statement, function signature and a test input and must complete the assertion; zero-shot, no chain-of-thought, no code. Pass@1: GPT-4-Turbo-2024-04-09 66.10, Claude-3-Opus 58.70, GPT-4-0613 52.90, GPT-3.5-Turbo-0125 35.40, DSCoder-33b-Ins 28.30, DSCoder-6.7b-Ins 26.50, CodeLlama-13b-Ins 24.40, CodeLlama-34b-Ins 23.00, CodeLlama-7b-Ins 15.30, DSCoder-1.3b-Ins 12.50. — [arXiv 2403.07974](https://arxiv.org/html/2403.07974)
- Same paper, code generation Pass@1 (total): GPT-4-Turbo-2024-04-09 41.10, DSCoder-6.7b-Ins 17.60, CodeLlama-7b-Ins 10.40. Cross-scenario Pass@1 correlations are above 0.88; test output prediction vs code execution 0.96. — [arXiv 2403.07974](https://arxiv.org/html/2403.07974)
- "Measuring the Influence of Incorrect Code on Test Generation" (Huang, Zhang, Harman, Du, Cui; arXiv 2409.09464): accuracy of assert-style tests written from the task description only, HumanEval / MBPP: Llama3 8B 68.5 / 75.2; CodeLlama 7B 65.1 / 57.2; DeepSeek 6.7B 79.8 / 74.2; StarCoder2 7B 76.9 / 70.7; Codestral 22B 75.5 / 74.6; GPT-4-turbo 87.2 / 82.3; overall 78.3 / 71.9; APPS overall 67.1. — [arXiv 2409.09464](https://arxiv.org/html/2409.09464)
- Same paper, effect of showing code (HumanEval overall): task only 78.3; task + correct code 80.4; task + incorrect code 57.1; incorrect code only 57.2. For Llama3 8B: 68.5 task only vs 26.9 with incorrect code. Averaged across datasets, correct vs incorrect code context is 73.9% vs 47.1%. — [arXiv 2409.09464](https://arxiv.org/html/2409.09464)
- TestChain (arXiv 2404.13340), examples removed from prompts, 1-shot direct generation accuracy on HumanEval-no-exp / LeetCode-no-exp: StarChat 41.10 / 12.31; CodeLlama-13b 67.07 / 28.72; GPT-3.5 74.02 / 38.97; GPT-4 84.63 / 57.95. Wrong expected output (assertion error) is the most common error type for every method. — [arXiv 2404.13340](https://arxiv.org/html/2404.13340)
- DuET (Han et al., Findings of ACL 2026, arXiv 2604.11514): task is exactly "problem description + test input -> output". LiveCodeBench May 2023-Apr 2024 (442 problems), GPT-4-Turbo-2024-04-09: direct prediction 65.7; with functional majority voting (n=10) 74.2; TestChain 69.4, +FMV 75.5; DuET 81.1. Leaderboard Llama-3-8B-Instruct 27.2. — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- DuET small model (76 problems, Jan-Apr 2024, FMV applied to all): Llama-3.1-8B-Instruct no grounding 34.0, TestChain 46.3, DuET 53.3; Llama-3.1-70B 64.5 / 71.5 / 78.3. — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- DuET used for candidate filtering (Llama-3.1-8B, LiveCodeBench-Easy, Pass@1): no filtering 33.9, CodeT 54.2, TestChain 48.6, DuET 57.4. HumanEval / HumanEval+ with Llama-3.1-70B: no filtering 79.2 / 69.9, CodeT 84.7 / 75.0, DuET 85.1 / 75.4. — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- A secondary summary reported DuET's margin over prior state of the art as 6.9 pp while the paper's abstract says 13.6 pp; the tables read here give 81.1 vs 67.5 (leaderboard GPT-4-Turbo, 13.6 pp) and 81.1 vs 74.2 (GPT-4-Turbo + FMV, 6.9 pp), so both numbers are consistent with different baselines. — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- "Self-Execution Simulation Improves Coding Models" (Maimon et al., arXiv 2604.03253, March 2026) is NOT spec-only prediction: all prediction experiments take code and stdin as input. Models are trained (SFT on natural-language execution traces + RL) to simulate their own code; candidates predicted to pass the most public tests are submitted, with gains of about 2-8 points (abstract: up to 5.5). Qwen2.5-7B output prediction after RL: 79.7 (LCB-IO) / 77.3 (DMC-Test); CruxEval-O for Qwen2.5-7B 48.5 -> 75.5 after SFT. Applying the scaffold at inference without training hurt Qwen3-32B (-10.6 DMC, -20.1 LCB-IO pass@1). — [arXiv 2604.03253](https://arxiv.org/html/2604.03253)
- CRUXEval (arXiv 2401.03065) is also code-given, not spec-given. Direct output prediction pass@1: CodeLlama 7B 36.4%, 13B 38.4%, 34B 41.1%; StarCoder-Base 7B 31.1%; Phi-1 23.3%; GPT-4 with CoT 81.9%. — [arXiv 2401.03065](https://arxiv.org/html/2401.03065)
- TiCoder (arXiv 2404.10100): tests are ranked by how evenly they split candidates; the expected output comes from the user (or, in benchmarks, the hidden reference solution), not from the LLM. MBPP, text-davinci-003: 49.16 baseline; 68.04 after 1 pass/fail interaction, 78.08 after 5; with user-provided outputs 77.00 after 1, 83.75 after 5. — [arXiv 2404.10100](https://arxiv.org/html/2404.10100)
- A 2025 Findings of EMNLP paper is reported to list LiveCodeBench test output prediction at 26.02% for DeepSeek-Coder 6.7B and 25.11% for CodeLlama 7B. (search snippet only, unverified) — [ACL Anthology preview](https://preview.aclanthology.org/author-page-yu-wang-polytechnic/2025.findings-emnlp.592.pdf)

### Inferences
- Our 73% for a 9B model on function-level tasks sits beside the 65-80% that 6.7B-8B models reach on HumanEval/MBPP in arXiv 2409.09464, and far above LiveCodeBench-level numbers (15-34%). The benchmark's difficulty, not just model size, sets the level; accuracy claims should name the benchmark.
- Our choice not to show code to the predictor is directly supported by arXiv 2409.09464: showing incorrect code cut accuracy by about 21 points on HumanEval overall and by about 42 points for Llama3 8B.
- TiCoder is our pipeline with a human in the oracle seat; DuET/TestChain are our oracle step with tool-grounded prediction.

### Gaps
- TestEval was not located or read; no numbers from it are included.
- No source read reports spec-only output-prediction accuracy for Qwen2.5-Coder-7B or any 9B model specifically.
- LiveCodeBench per-difficulty breakdown for test output prediction is not in the table read.

## 3. Is the gap "predicts the right output but cannot write the right code" documented?

### Takeaway
Partly. DuET shows that on problems where the generated code is wrong, an LLM-side prediction path is still right 53.9% of the time (GPT-4-Turbo), and LLMCodeChoice shows the LLM picks the right output more often than the majority of its own programs produce it. I found no paper that reports the specific case we measured: tasks where every program the model wrote is wrong yet its spec-only prediction is right, and none for a small local model.

### Cited Findings
- DuET Figure 5 (GPT-4-Turbo, Pass@1 of output prediction, split by whether the generated code was correct): code correct: direct code execution 100, LLM pseudocode execution 86.7, DuET 97.3; code wrong: direct code execution 39.4, LLM pseudocode execution 53.9, DuET 51.1. The paper gives no count of problems solved by one path only. — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- DuET ablation (GPT-4-Turbo, 442 problems): ungrounded direct prediction with voting 74.2 vs generate-code-and-execute (TestChain + FMV) 75.5, i.e. predicting without code is about as accurate as writing code and running it. — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- LLMCodeChoice Table 2 (GPT-4, 381 selections where a correct option existed): multiple-choice selection 84.3% correct, direct inference from scratch 70.3%, majority of the model's own programs 68.2%. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- LLMCodeChoice explicitly excludes tasks where the generated programs are all correct or all wrong ("the program selection technique makes no difference"), leaving 89 HumanEval and 162 MBPP tasks. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- LiveCodeBench aggregate numbers: GPT-4-Turbo-2024-04-09 scores 66.10 on test output prediction vs 41.10 on code generation; DSCoder-6.7b-Ins 26.50 vs 17.60; CodeLlama-7b-Ins 15.30 vs 10.40. — [arXiv 2403.07974](https://arxiv.org/html/2403.07974)
- S* takes the opposite design stance: it supplies real execution results so the LLM can "avoid the need to predict outputs", and reports generated-test outputs as unreliable. — [arXiv 2502.14382](https://arxiv.org/html/2502.14382)

### Inferences
- The LiveCodeBench pair of numbers is not a clean measure of the gap: output prediction is scored per single test input, code generation per problem against all hidden tests, so the higher prediction score is expected by construction.
- Our measurement (right output on 7 of 11 failing inputs, including 2 tasks where all programs were wrong) is the per-task form of DuET's "code wrong" subset, for a small model, on exactly the tasks LLMCodeChoice excludes. Sample size (11 inputs, 2 tasks) is too small for a general claim; it is an existence observation.
- A search-result summary named SolidCoder (arXiv 2604.19825, "mental-reality gap") as arguing the reverse direction, that models hallucinate execution of their own buggy code; not read, unverified.

### Gaps
- No paper found that reports a per-task count of "all sampled programs wrong, spec-only prediction right". A targeted extended search returned none; absence is from a limited search, not an exhaustive one.
- DuET's remaining 29k characters (appendix) were not read; it may contain more complementarity analysis.

## 4. Does any paper use differing-output inputs between two programs plus an LLM vote to choose (besides ExPairT-LLM)?

### Takeaway
Yes. LLMCodeChoice (ISSTA 2024) is the closest published method: pairwise differential testing finds distinguishing inputs, and the LLM, given only the function signature and problem description, picks the correct output among the candidates' outputs. S* (2025) does pairwise comparison on distinguishing inputs too, but its LLM judges from execution results. Any novelty claim for our pair-plus-LLM-oracle step must be made against LLMCodeChoice.

### Cited Findings
- LLMCodeChoice method: for pairs of samples, a differential testing engine built on Hypothesis and CrossHair searches for an input where the two outputs differ; distinguishing inputs partition samples into clusters; for every distinguishing input the LLM is asked a multiple-choice question ("What should be the value of f(x)? y1 or y2 or y3?") with the function signature and description and an "explain step by step" request; clusters wrong on that input are ruled out. GPT-4, temperature 1, 10 programs per task. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- LLMCodeChoice results (tasks where selection matters, HumanEval+ / MBPP+ pass@1): random 57.0 / 58.1; AlphaCode clustering 75.6 / 71.4; CodeT 80.8 / 75.0; LLMCodeChoice-Vote (largest cluster) 73.1 / 72.0; LLMCodeChoice-Infer (free-form prediction) 79.6 / 76.9; LLMCodeChoice 87.7 / 78.6. Average tokens 1533 / 1331 vs 6319 / 5507 for CodeT. Abstract: pass@1 improved by 3.6-7% over CodeT. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- LLMCodeChoice notes ten programs on average represent no more than three distinct semantics, so two distinguishing inputs are usually enough. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- LLMCodeChoice was evaluated only with GPT-4; the authors list this as an external threat. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- S*: pairwise, LLM-written distinguishing inputs, LLM picks from execution results; no spec-only output prediction (see section 1). — [arXiv 2502.14382](https://arxiv.org/html/2502.14382)
- DiffCodeGen ablation: pointwise and pairwise LLM judges over the differential signal; the page read does not say whether judges see code, spec or only I/O pairs. — [arXiv 2605.20473](https://arxiv.org/html/2605.20473)
- AID / TrickCatcher: keeps inputs where variants disagree with the program under test and takes the most frequent differing variant output as the oracle; no LLM output prediction. Its DirectChat baseline (gpt-3.5 writing test cases directly) had precision of 6.31%, 8.85%, 8.28% across settings, with most false positives attributed to incorrect oracles. — [arXiv 2404.10304](https://arxiv.org/html/2404.10304)
- BACE: differential inputs between two candidates, but resolution is Bayesian, not an LLM oracle (see section 1). — [arXiv 2603.28653](https://arxiv.org/html/2603.28653)
- Mokav (arXiv 2406.10375) and Differential Prompting (arXiv 2304.11686) use LLMs to generate difference-exposing inputs between two programs; Mokav finds one for 81.7% (1,255/1,535) of pairs vs 4.9% for Pynguin. They target bug finding, not candidate selection. (search snippet only) — [arXiv 2406.10375](https://arxiv.org/html/2406.10375v2)
- TiCoder: discriminating tests plus a human oracle (see section 2). — [arXiv 2404.10100](https://arxiv.org/html/2404.10100)

### Inferences
- Same as LLMCodeChoice: differing-output inputs found by automatic testing; LLM oracle sees the description, not the code; the oracle's answer decides between programs.
- Different from LLMCodeChoice: (a) ours is free-form prediction compared to the challenger's output, theirs is multiple choice; (b) ours has an incumbent and one agreement-chosen challenger with a keep-by-default rule requiring both predictions to match, theirs eliminates clusters from a flat pool with no abstain; (c) ours is triggered by a self-test failure inside a repair loop; (d) ours picks the 2 shortest differing inputs, theirs uses whatever inputs the tools return; (e) ours votes 3 samples per input, theirs is one CoT query at temperature 1 as far as the text read shows; (f) ours uses a small local model, theirs GPT-4 only.
- ExPairT-LLM (arXiv 2511.10855) was not read. Its name suggests pairwise comparison with an LLM oracle, which LLMCodeChoice already did in 2024; whether ExPairT cites or compares against LLMCodeChoice should be checked by the researcher covering it.

### Gaps
- I did not find a paper combining an agreement-chosen challenger, an incumbent, and a spec-only LLM oracle as a veto. Search coverage: about six queries plus citation-adjacent reading; not exhaustive.
- The citation graph of LLMCodeChoice was not crawled; follow-ups from 2025-2026 may exist beyond those found here.

## 5. Techniques shown to raise output-prediction accuracy, with effect sizes

### Takeaway
The best-evidenced upgrade for our step is to turn free-form prediction into a choice between the two candidate outputs: +14.0 points with GPT-4 (70.3% -> 84.3%) in LLMCodeChoice. Next: keep code out of the prompt (about -21 points when incorrect code is shown), vote over samples (+8.5 points at n=10 for GPT-4-Turbo), and ground arithmetic in an interpreter or pseudocode (+5 to +14 points).

### Cited Findings
- Multiple choice vs free-form (GPT-4, with "explain step by step"): 84.3% vs 70.3% overall; HumanEval+ 87.6% vs 77.0%; MBPP+ 82.7% vs 68.2%. End-to-end pass@1: 87.7 vs 79.6 (HumanEval+), 78.6 vs 76.9 (MBPP+). The authors attribute the gain to the options pruning the answer space on complex inputs, "especially in math problems". Note: the paper says "321 (84.3%) of the 387 attempts" in one place and "381 selections" elsewhere; 321/381 = 84.3%, so 387 looks like a typo. — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- Failure analysis of the multiple-choice oracle: 60 of 381 selections wrong; 35.0% (21) were plain wrong choices with a clear spec, the rest fell in other categories including ambiguity and incomplete specification; of the 21, "incorrect calculation" was the largest type with 11 (8 arithmetic, 2 string manipulation, 1 logical). — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- Do not show candidate code: task only 78.3 vs task + incorrect code 57.1 (HumanEval overall); Llama3 8B 68.5 vs 26.9; DeepSeek 6.7B 79.8 vs 54.9. Showing correct code helps only slightly (80.4). — [arXiv 2409.09464](https://arxiv.org/html/2409.09464)
- Voting: functional majority voting over n=10 sampled predictions raised GPT-4-Turbo direct prediction from 65.7 to 74.2 on LiveCodeBench (DuET Table 1). DuET's path-weighted vote gives weight 2 to a path whose outputs are unanimous and 1 otherwise; removing path weighting costs 0.3 (80.8 vs 81.1). — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- Tool grounding: TestChain on LeetCode-no-exp with GPT-4: direct 57.95, decoupled input/output agents without interpreter 61.54, with Python interpreter 71.79; HumanEval-no-exp GPT-4 84.63 -> 90.24, GPT-3.5 74.02 -> 80.85. The authors say TestChain "demands high model capabilities" and leave weaker models to future work. — [arXiv 2404.13340](https://arxiv.org/html/2404.13340)
- Second prediction path: DuET adds LLM execution of pseudocode to code execution; Llama-3.1-8B 34.0 (ungrounded) -> 46.3 (code execution) -> 53.3 (DuET). Pseudocode beats code as the thing the LLM simulates (74.1 vs 72.2, GPT-4-Turbo). — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- Step-by-step vs direct: mixed, and worse for small models where measured. CRUXEval: CoT improves GPT-4 and CodeLlama 34B, GPT-3.5 only on output prediction, CodeLlama 13B on neither — [arXiv 2401.03065](https://arxiv.org/html/2401.03065). LiveCodeBench: open models often do worse with CoT than direct prompting on code execution while closed models improve — [arXiv 2403.07974](https://arxiv.org/html/2403.07974). Both are code-given tasks; no spec-only CoT ablation was found (DuET has no CoT baseline).
- Input complexity: the self-execution paper names exact arithmetic on large numbers and logarithms as a key failure mode of simulated execution — [arXiv 2604.03253](https://arxiv.org/html/2604.03253); LLMCodeChoice reports the LLM "struggles to handle complex inputs" under free-form prediction — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- Verification by a weak LLM judge adds little for small models: S* LLM-judge policy for Qwen2.5-Coder-7B equals public-tests-only (42.3 vs 42.3); adaptive inputs with real execution give 44.5. — [arXiv 2502.14382](https://arxiv.org/html/2502.14382)
- Confidence/calibration: general (non-code) results only. Certified Self-Consistency (arXiv 2510.17472) bounds the chance a majority vote misses the model's modal answer; arXiv 2605.03379 is reported to find that highly correlated samples gain little from voting. (search snippet only, unverified) — [arXiv 2510.17472](https://arxiv.org/html/2510.17472v1)

### Inferences
- Multiple choice is cheap for us because the step already has exactly two candidate outputs. Risk: forced choice removes our current implicit abstain (a free-form prediction matching neither program keeps the first answer). An option such as "neither" or running both formats and requiring agreement would preserve the conservative gate; this variant is untested in the literature read.
- The multiple-choice effect is measured only on GPT-4. Whether a 7B-9B model benefits equally, or is more easily anchored by a wrong option, is open; S*'s flat LLM-judge result for the 7B model is a caution.
- Our "2 shortest differing inputs" heuristic has indirect support only (arithmetic and complex inputs dominate oracle errors); no paper read ablates input length or simplicity for oracle accuracy.
- Our 3-sample vote is smaller than DuET's n=10; DuET's +8.5 points is for n=10 on a harder benchmark, with no curve over n in the text read. Unanimity as a confidence signal (DuET weight 2) matches our "both inputs must match" rule in spirit.
- Using docstring examples as few-shot for the predictor: no evidence found either way. TestChain deliberately removes examples and LiveCodeBench is zero-shot.

### Gaps
- No ablation found for: number of votes vs accuracy in spec-only prediction; short vs long inputs; docstring examples as few-shot; calibration of spec-only output predictions for code.
- No small-model (under 10B) result for multiple choice vs free-form oracle prompts.

## 6. Verdict: which parts of Keep-or-Switch are standard, a new combination, or apparently unpublished?

### Takeaway
Each component has a published precedent; the closest whole-method match is LLMCodeChoice (ISSTA 2024), followed by S* and DuET's filtering. What I did not find published is the keep-by-default incumbent-versus-challenger gate with a spec-only free-form prediction as veto, run with a small local model, and the per-task evidence on tasks where every written program is wrong.

### Cited Findings
- Standard: sampling several solutions and choosing by execution agreement on generated inputs (MBR-exec, EMNLP 2022) — [arXiv 2204.11454](https://arxiv.org/abs/2204.11454); with fuzzed inputs and 7B models (DiffCodeGen, 2026) — [arXiv 2605.20473](https://arxiv.org/html/2605.20473)
- Standard: model-written tests used to judge its own code (CodeT) — [arXiv 2207.10397](https://arxiv.org/abs/2207.10397)
- Published: distinguishing inputs between program pairs plus an LLM oracle that sees only the description (LLMCodeChoice, GPT-4, multiple choice) — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)
- Published: pairwise comparison on distinguishing inputs with small models (S*, Qwen2.5-Coder-7B), LLM judging from execution results — [arXiv 2502.14382](https://arxiv.org/html/2502.14382)
- Published: spec-only output prediction with sample voting, used to filter candidates, including an 8B model (DuET) — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- Published: withholding code from the test/oracle writer because incorrect code biases it — [arXiv 2409.09464](https://arxiv.org/html/2409.09464)
- Published: prediction can be right where generated code is wrong, at aggregate level (DuET Figure 5: 53.9% on the code-wrong subset) — [arXiv 2604.11514](https://arxiv.org/html/2604.11514)
- Published: majority of programs often wrong, so an oracle beyond agreement is needed (LLMCodeChoice: majority 68.2% vs oracle 84.3%) — [ISSTA 2024 PDF](https://zhiyufan.github.io/files/ISSTA2024b.pdf)

### Inferences
- Standard parts: 4 fresh samples; execution on model-written and fuzzed inputs; highest-agreement candidate; self-test failure as trigger (Reflexion-style loop); majority over 3 samples.
- New combination (each piece published, the assembly not found): agreement used only to nominate one challenger, then a spec-only LLM oracle on first-answer-vs-challenger differing inputs decides. Closest prior art is LLMCodeChoice; the honest framing is "LLMCodeChoice-style oracle applied as a conservative gate after MBR-exec-style nomination, inside a self-repair loop, on a 9B local model".
- Not found in the literature searched: (1) the asymmetric keep-or-switch rule (default keep, switch only on unanimous oracle agreement with the challenger across 2 inputs); (2) choosing the shortest differing inputs for the oracle; (3) a small-model evaluation of a spec-only oracle deciding between two programs; (4) per-task reporting of correct predictions on tasks where all generated programs are wrong. These are "not found", not "proven absent".
- The paper should compare against, or at least discuss, LLMCodeChoice's multiple-choice prompt, since that paper reports free-form prediction (our current design) as the weaker variant by 14.0 points on GPT-4.
- Weakest novelty claim to avoid: "first to use the model's own output prediction to select code" (false: CodeT implicitly, LLMCodeChoice and DuET explicitly) and "first to use differing-output inputs with an LLM vote" (false: LLMCodeChoice, S*).

### Gaps
- ExPairT-LLM's overlap with items (1)-(4) is unassessed here by design.
- Not read: AlphaCode, CodeRanker, TestEval, SolidCoder (2604.19825), Semantic Voting (2605.08680), "Consensus is Not Verification" (2603.06612), full text of Semantic Triangulation (2511.12288) and of arXiv 2510.21513. Any of these could contain a closer match than the abstracts suggest.
- Venue for CodeT and publication status of several 2026 arXiv ids (2605.20473, 2604.03253) were not confirmed beyond the arXiv listing.
