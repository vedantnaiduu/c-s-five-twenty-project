# Example- and execution-grounded ways for one small code LLM to escape a wrong reading of a task

Scope: a single model (qwen3.5:9b, no thinking mode), HumanEval+/MBPP+, sandboxed execution, no hidden tests. In 20 of 31 tasks with a wrong first answer, all 4 resamples repeat the same misreading. Methods were picked for depth, not breadth. They are SpecFix, μFiX, Specine, TiCoder, ClarifyGPT, Self-Debugging, LDB, CodeMind, CRUXEval, counterfeit-program reasoning and RoundTrip. Tag used below: **[9B-OK]** means the method runs with one ~7-9B model, no fine-tuning and no oracle.

## 1. Programming-by-example / example-first solving: does deriving the rule from docstring examples (or predicting their outputs before coding) fix misreadings?

### Takeaway
Yes, but only when the examples are used as a checkable oracle rather than as more prompt text. The strongest evidence is μFiX (arXiv 2309.16120). It masks each example's expected output, has the model derive that output from its own stated understanding, and treats a mismatch as proof of a misreading. With a 6.7B model it raised HumanEval+ from 72.56 to 78.66 and beat self-repair by about 6 points. Just appending examples, or feeding back extra examples, helps small models very little.

### Cited Findings
- **μFiX method** (Tian & Chen, ICSE 2025), [arXiv 2309.16120](https://arxiv.org/html/2309.16120):
  - Phase 1, thought-eliciting: the LLM explains how the logic turns each test input into its expected output. The expected output is then masked, and the LLM must infer it from its own analysis. A mismatch marks the understanding as wrong, and the LLM is asked to fix its analysis (up to N times, default N=1).
  - Phase 2 runs only if the code fails the spec's own tests. The LLM summarizes its code into a "summarized understanding", compares it with the refined understanding plus the test results, and revises (up to M times, default M=1).
  - The final generation prompt appends the refined understanding with "pay attention to the specification understanding".
  - Source for all of the above: [arXiv 2309.16120](https://arxiv.org/html/2309.16120)
- **μFiX results, DeepSeek-Coder-6.7B-Instruct, Pass@1** (zero-shot → μFiX): HumanEval 76.22 → 83.54; HumanEval+ 72.56 → 78.66; HumanEval-ET 69.51 → 75.00; MBPP-ET 55.75 → 63.35; APPS 4.00 → 14.00. Self-repair alone gave HumanEval+ 72.56, no gain, and SCoT+Self-repair gave 73.78. — [arXiv 2309.16120](https://arxiv.org/html/2309.16120)
- **μFiX results, ChatGPT (gpt-3.5-turbo-0613), Pass@1:** HumanEval+ 66.46 → 80.49, versus 75.00 for the best baseline (SCoT+Self-repair). Cost was 3.44K tokens and 22.75 s per task, versus 3.31K tokens for SCoT+Self-repair. — [arXiv 2309.16120](https://arxiv.org/html/2309.16120)
- **μFiX ablation (ChatGPT, HumanEval+):**
  - Full method: 80.49.
  - Without the feedback phase: 76.83.
  - With the thought phase replaced by SCoT: 76.22.
  - Without self-improvement (no masked-output check and fix): 73.78, the largest drop.
  - With N=M=2 instead of 1: about 4.46 points higher on average, for about 41% more tokens.
  - Source: [arXiv 2309.16120](https://arxiv.org/html/2309.16120)
- **Appending one ground-truth test to the prompt barely helps small models on HumanEval** (CodeMind "Specification Reasoning", [arXiv 2402.09664](https://arxiv.org/html/2402.09664)):
  - DeepSeekCoder-Inst-6.7B: 76.83 → 76.83.
  - SemCoder-S-6.7B: 76.83 → 75.00.
  - CodeLlama-Inst-13B: 46.34 → 48.17.
  - Average gains were 0.94% on HumanEval and 9.78% on the more ambiguous ClassEval.
- **Pure programming-by-example with ~7B models is weak, and iterative example feedback adds little** ([arXiv 2411.06774](https://arxiv.org/html/2411.06774v2)):
  - With I/O examples only, DeepSeek-Coder-6.7B reached pass@10 of 0.34 in round 1. Over 95% of successes came in the first round, because "LLMs struggle to effectively utilize the iteratively supplemented requirements".
  - Natural language plus examples is far better (GPT-4o-mini: 0.90).
- **Models can ignore clarifying examples when the text is ambiguous.** In SpecFix's motivating case, all 20 DeepSeek-V3 samples failed the embedded example (example consistency = 0) yet formed a single behavioral cluster. This is exactly the "every resample repeats the misreading" pattern. — [arXiv 2505.07270](https://arxiv.org/html/2505.07270v3)
- **Example coverage:** 161 of 164 HumanEval+ problems embed at least one example (mean 2.81). Each MBPP+ problem has one. — [arXiv 2505.07270](https://arxiv.org/html/2505.07270v3)

### Inferences
- **[9B-OK]** μFiX's masked-output check is the most direct example-first fix for our failure mode. For each docstring example, the model states the rule, predicts the masked output from that rule, and compares it with the true output. A mismatch pinpoints the misread clause before any code exists, and the true output plus the model's wrong prediction becomes concrete repair evidence. Fresh samples cannot supply this, because they lack the contradiction.
- Its key ingredient, by ablation, is the contradiction-and-fix step, not "explain the examples". A plain "derive the rule from the examples" prompt without masking and comparing will likely behave like SCoT, which gave only +1.2 on HumanEval+ for the 6.7B model.
- On MBPP+ (one example per task) the signal is thin. A single example often cannot separate two readings, which is a likely reason MBPP gains are smaller.

### Gaps
- No paper reports μFiX on Qwen-family 7-9B models or on MBPP+ (only MBPP-ET).
- The μFiX prompt templates appear only in figures, which I did not extract.
- I found no study isolating "predict example outputs before coding" without the rest of the μFiX pipeline.

## 2. Test-driven generation and self-debugging with execution traces: which help when the error is a SPEC misreading rather than a bug?

### Takeaway
Trace-based debuggers (Self-Debugging, LDB) mostly fix implementation bugs, and their gains shrink with weaker models. They help with spec misreadings only when a correct visible test contradicts the code, and even then the model has to re-interpret the task rather than patch lines. Methods that act on the specification itself (Specine, SpecFix, μFiX phase 2) are the ones built for misreadings, and they beat code-level repair.

### Cited Findings
- **Self-Debugging on MBPP (one visible test, two hidden)** ([arXiv 2304.05128](https://arxiv.org/html/2304.05128)):

  | Model | Baseline | Simple | Unit test | UT + Expl. | UT + Trace |
  |---|---|---|---|---|---|
  | StarCoder-15B | 47.2 | 50.6 | 52.2 | 52.2 | 53.2 |
  | GPT-3.5 | 67.6 | 70.8 | 72.2 | 74.2 | 72.8 |
  | GPT-4 | 72.8 | 78.8 | 80.6 | 80.4 | 80.2 |

  - Without execution, MBPP results are about flat or lower. For example, Codex with simple feedback scores 57.6, against a 61.4 baseline.
  - About 69% of fixed MBPP errors (GPT-4) were output mismatches; the rest were runtime errors.
  - Source for the above: [arXiv 2304.05128](https://arxiv.org/html/2304.05128)
- **LDB** ([arXiv 2402.16906](https://arxiv.org/html/2402.16906)):
  - Mechanism: the program is split into basic blocks and run on one failing visible test. The LLM gets the variable states before and after each block and gives a True/False verdict per block with an explanation. Long traces are cut to 10 blocks (first 5 and last 5). Up to 10 iterations, greedy decoding.
  - Pass@1, HumanEval / MBPP:
    - GPT-3.5: 73.8 → 82.9 / 67.6 → 76.0.
    - CodeLlama-34B: 49.4 → 55.5 / 51.2 → 57.4.
    - StarCoder-15B: 39.0 → 39.6 on HumanEval; Self-Debugging with explanation went to 38.4, a slight drop.
  - The authors say Self-Debugging is limited because LLMs are unreliable at computing variable values and predicting control flow, and that LDB needs correct visible tests.
  - Source: [arXiv 2402.16906](https://arxiv.org/html/2402.16906)
- **LDB on a misreading:** in the case study, the seed program misread a duplicate rule ("no duplicates" instead of "at most 2"). LDB located the block and changed `lst.count(x) > 1` to `> 2`. A narrowly scoped misreading can therefore be fixed by trace debugging when a visible test exposes it. — [arXiv 2402.16906](https://arxiv.org/html/2402.16906)
- **Repair without execution often loses to resampling.** In the counterfeit-program study, repair without execution feedback was usually worse than resampling from scratch. Open models (CodeLlama-34B, DeepSeek-33B) check correctness at only about 60% on balanced sets (50% is chance) and are biased toward calling wrong programs correct. — [arXiv 2402.19475](https://arxiv.org/html/2402.19475v1)
- **Specine** (ICSE 2026, [arXiv 2509.01313](https://arxiv.org/html/2509.01313v2)):
  - A coder agent writes code; a tester agent writes tests from the spec only.
  - If the code fails the public or generated tests, a lifter agent translates the code into a requirement DSL, i.e. the spec the model actually perceived.
  - An aligner compares the lifted spec with the original and rewrites the spec using 10 rules. The rules include "Examples with Explanations", "Edge/Corner Cases", "Input/Output Requirements" and "Key Concepts".
  - The code is regenerated and a new spec is kept only if the pass ratio improves (public tests first, then generated tests). Up to N=10 iterations, temperature 0.8.
  - Source: [arXiv 2509.01313](https://arxiv.org/html/2509.01313v2)
- **Specine with 7B models (Pass@1 vs best of 10 baselines, which include Self-repair, μFiX, AgentCoder and PairCoder):**
  - Qwen2.5-Coder-7B-Instruct, APPS: 37.67 vs 30.33.
  - DeepSeek-Coder-7B-v1.5, APPS: 35.33 vs 24.33.
  - Generated tests were only 60–73% accurate.
  - Of 60 failures, 23 were tester errors and 25 were misapplied rules.
  - HumanEval and MBPP were not evaluated (the paper says they are saturated).
  - Source: [arXiv 2509.01313](https://arxiv.org/html/2509.01313v2)

### Inferences
- **[9B-OK]** For misreadings, "debug the code" is the wrong level of the problem. Whole-program misreadings need a spec-level loop:
  1. Lift the failing code to an explicit "what this code assumes" statement.
  2. Diff that statement against the docstring and examples.
  3. Rewrite the task statement.
  4. Regenerate code from the rewritten statement.
- Specine shows this loop works with Qwen2.5-Coder-7B. In our setup the docstring examples are the trustworthy public tests. Model-written tests are a noisy second tier (only 60–73% accurate even in Specine).
- LDB-style traces are worth adding only as evidence attached to a re-interpretation prompt ("on input X your code did A at step k, but the example requires B"). On weak backbones the LDB/Self-Debugging gains are small (StarCoder +0.6).
- Regenerating from a rewritten spec changes the prompt and therefore the sampling distribution. This is the mechanism that can break "all 4 samples identical", which resampling from the same prompt cannot.

### Gaps
- No paper isolates trace debugging's success rate on spec misreadings versus bugs.
- I did not read NExT (arXiv 2404.14662). It requires fine-tuning (PaLM-2), so it is not [9B-OK] anyway.
- Specine has no HumanEval+/MBPP+ numbers.

## 3. Round-trip / back-translation checks: can a mismatch GENERATE a different interpretation, not only rank?

### Takeaway
Yes. The 2025 methods (SpecFix, Specine, μFiX phase 2) use code→description lifting to rewrite the task text, which then generates new code. RoundTrip correctness (arXiv 2402.08699) is evaluation-only. Older rerankers (Coder-Reviewer, LEVER, CodeT) only choose among existing samples, so they cannot help when every sample shares the misreading.

### Cited Findings
- **SpecFix** ([arXiv 2505.07270](https://arxiv.org/html/2505.07270v3), Jia, Morris, Ye, Sarro, Mechtaev). The same LLM does every step.
  - It samples N=20 programs at nonzero temperature, generates test inputs, and clusters programs by identical outputs. Ambiguity is measured as semantic entropy over the clusters.
  - It extracts the description's I/O examples and scores each cluster's example consistency (EC).
  - If no cluster has EC=1, it takes the most probable cluster as "rejected" and runs self-refine program repair with test-failure feedback until it gets an example-consistent "selected" program.
  - A contrastive prompt then gets the selected and rejected programs with their outputs, diagnoses the ambiguity, and minimally rewrites the description. A rewrite is kept only if EC rises and entropy falls. K=3 iterations was best in the sweep.
  - Source: [arXiv 2505.07270](https://arxiv.org/html/2505.07270v3)
- **SpecFix results, Pass@1 original → repaired description** ([arXiv 2505.07270](https://arxiv.org/html/2505.07270v3)):

  | Model | HumanEval+ | MBPP+ | LiveCodeBench |
  |---|---|---|---|
  | Qwen2.5-Coder-32B | 84.4 → 87.7 | 79.2 → 82.3 | 29.4 → 33.1 |
  | GPT-4o-mini | 81.6 → 87.6 | 75.8 → 78.5 | 28.6 → 32.6 |
  | DeepSeek-V3 | 87.8 → 92.0 | 79.4 → 82.1 | 37.5 → 40.8 |

  - On the modified subset (HumanEval+), same-model repair gave Qwen2.5 43.86 → 59.12 and DeepSeek 45.76 → 66.57.
  - Share of descriptions modified: HumanEval+ 20.7% and MBPP+ 16.9% for Qwen.
  - Most incorrect modifications came from majority votes between clusters of similar probability.
- **Specine lifting:** code is lifted to a DSL "perceived spec", which is compared with the original and used to rewrite the spec and regenerate (details in Q2). — [arXiv 2509.01313](https://arxiv.org/html/2509.01313v2)
- **μFiX phase 2:** the code is summarized into an understanding and compared with the refined understanding and the test results; the description is then adjusted and the code regenerated. Removing this phase cost 3.66 points on HumanEval+ (ChatGPT). — [arXiv 2309.16120](https://arxiv.org/html/2309.16120)
- **RoundTrip correctness** ([arXiv 2402.08699](https://arxiv.org/html/2402.08699)):
  - Mechanism: the same model describes the code in at most 128 characters, re-synthesizes code from that description, and unit tests check equivalence.
  - RTC correlates with HumanEval pass@1 at Pearson r = 0.96, but the paper uses it only as an evaluation metric, not to improve generation.
  - Weaker models have tiny "lift" (PaLM 2-S: −0.2%), meaning their descriptions carry little usable information.
- **Rerankers on MBPP** (as tabulated in the Self-Debugging paper):
  - MBR-Exec: 63.0 (n=25).
  - Coder-Reviewer: 66.9 (n=25).
  - LEVER: 68.9 (n=100); it needs a trained verifier.
  - Self-Debugging (Codex): 75.6 with UT+Expl.
  - Source: [arXiv 2304.05128](https://arxiv.org/html/2304.05128)

### Inferences
- **[9B-OK, with caveats]** SpecFix's "no cluster has EC=1" branch matches our 20-of-31 case exactly. The model's samples collapse into one example-inconsistent cluster, so the fix is:
  1. Repair one program until it passes the docstring examples.
  2. Show the model both programs and their differing outputs.
  3. Have it rewrite the task description.
  4. Regenerate from the rewritten description.

  Changing the description, not the selector, is what moves the sampling distribution.
- The caveat is that SpecFix's smallest model is 32B, and repair-to-examples may produce example-overfitted code (hard-coded cases). Guard against that by checking the rewritten spec with fresh samples rather than shipping the repaired program.
- Code→NL description from a 9B model may be lossy (RTC lift is low for weaker models). Asking for a structured "assumptions list" or a DSL, as Specine does, is likely more reliable than a free-form summary. This is inference, not tested.

### Gaps
- No paper reports SpecFix with a 7-9B model.
- I did not read the full texts of Coder-Reviewer (2211.16490), LEVER (2302.08468) or CodeT (2207.10397). They are rankers and do not address the all-samples-wrong case.
- BeSpec ([arXiv 2607.02949](https://arxiv.org/pdf/2607.02949)), a 2026 behavior-level spec alignment framework, was found but not read.

## 4. Input-output disagreement as a question (TiCoder, ClarifyGPT): numbers when the "user" is replaced by the model itself

### Takeaway
Disagreement-driven clarification gives large gains, but every published number uses an oracle: the reference implementation, ground-truth tests or a human. I found no TiCoder-style numbers where the same model answers its own queries. With one model, the only legitimate oracle is the docstring examples, which is what SpecFix uses as its stand-in. The bigger obstacle for us is that disagreement requires diversity, which our 20 collapsed tasks lack.

### Cited Findings
- **TiCoder mechanism** ([arXiv 2404.10100](https://arxiv.org/html/2404.10100)):
  - The model generates 100 code candidates and 50 test candidates at temperature 0.8. Every test runs on every candidate.
  - Tests are ranked by how evenly they split the candidates (min(|pass|, |fail|) / max), and the user answers Pass, Fail, Undefined, or gives the correct output.
  - Candidates inconsistent with the answer are pruned, and the rest ranked by number of passing tests.
  - The simulated user is the hidden reference implementation. No variant has the LLM answer the queries.
- **TiCoder pass@1@m** (m = number of queries; [arXiv 2404.10100](https://arxiv.org/html/2404.10100)):

  | Model | Dataset | m=0 | PassFail m=1 | PassFail m=5 | Output m=1 | Output m=5 |
  |---|---|---|---|---|---|---|
  | CodeGen2.5-7B | MBPP | 28.32 | 50.27 | 69.58 | 62.78 | 80.42 |
  | CodeGen2.5-7B | HumanEval | 21.39 | 32.82 | 52.33 | 35.86 | 68.25 |
  | GPT-4-turbo | MBPP | 69.80 | 80.71 | 83.12 | 83.91 | 85.65 |

  - The average absolute gain is reported as 45.97 in the abstract and 45.73 in the body.
- **TiCoder user study (15 programmers):** correctness of judging the AI code was 0.40 for control vs 0.84 with PassFail (p = 0.001). — [arXiv 2404.10100](https://arxiv.org/html/2404.10100)
- **ClarifyGPT** ([arXiv 2310.10996](https://arxiv.org/html/2310.10996)):
  - It generates seed inputs and applies type-aware mutation, samples n solutions, and flags the requirement as ambiguous if their outputs differ.
  - It clusters solutions by output, then the LLM reasons about why they differ and writes questions.
  - A simulated user (an LLM given the ground-truth tests) answers, and the Q&A pairs are appended to the docstring.
  - Results, Default → ClarifyGPT: GPT-4 HumanEval 78.86 → 87.80; ChatGPT HumanEval 64.63 → 74.39; ChatGPT MBPP-sanitized 65.57 → 74.08. Real human answers (GPT-4) gave MBPP-sanitized 70.96 → 80.80.
  - 140 of 427 MBPP-sanitized problems (32.8%) were flagged ambiguous, with 2.85 questions per flagged problem.
- **Asking the same model to resolve ambiguity directly is unreliable.** The SpecFix authors note that direct prompting to detect and resolve ambiguities produces irrelevant or inconsistent clarifications. — [arXiv 2505.07270](https://arxiv.org/html/2505.07270v3)
- **SpecFix with a simulated user choosing between clusters** cut the incorrect-modification rate from 3.23% to 1.58%. — [arXiv 2505.07270](https://arxiv.org/html/2505.07270v3)

### Inferences
- **[9B-OK only with the examples as oracle]** A self-answering TiCoder loop works like this:
  1. Generate candidates and probe inputs.
  2. Pick the probe that splits the candidates most evenly.
  3. Have the model answer it.

  The answer is only trustworthy when it can be derived from a docstring example. Otherwise the model answers with the same misreading that produced the candidates.
- The TiCoder Output variant (the "user" supplies the correct output) is the analog of "docstring example says the output is Y". Its m=1 jump for a 7B model (+34 points on MBPP) shows how much one correct I/O pair can prune. But that assumes the candidate pool already contains a correct program, which our collapsed cases lack.
- To create disagreement where there is none, diversify interpretations deliberately. For example, prompt for 2-3 explicitly different readings of the docstring, or regenerate from Specine/SpecFix rewritten specs. Then apply disagreement and example checks. This is inference.

### Gaps
- I found no numbers for TiCoder or ClarifyGPT where the questioner and answerer are the same small model with no oracle.
- ClarifyGPT's n (number of samples) is not stated in the extracted text.
- I found no HumanEval+/MBPP+ numbers for either method.

## 5. Output-prediction ability of small models (CRUXEval-O etc.) and how it degrades

### Takeaway
7-13B models predict program outputs correctly only about 36-56% of the time (CRUXEval-O). The figure is about 56 for Qwen2.5-Coder-7B with CoT. Accuracy drops on more complex programs. Models also tend to predict the output the intended (correct) program would give rather than what the buggy code actually does. So a 9B model's mental execution is not a reliable verifier: real execution should supply outputs, and the model should only compare them with example outputs.

### Cited Findings
- **CRUXEval-O pass@1** ([arXiv 2401.03065](https://arxiv.org/html/2401.03065)):
  - CodeLlama-7B: 36.4; CodeLlama-13B: 38.4; StarCoder-Base-7B: 31.1; WizardCoder-13B: 37.9; CodeLlama-34B: 41.1.
  - GPT-4: 63 without CoT and 81.9 with CoT.
  - CoT did not help CodeLlama-13B.
  - Functions are at most 13 lines, and failures include string concatenation, counting to about 30, and loop-based swaps.
  - Distilled models with high HumanEval scores do not gain on CRUXEval. Phi-1 is strong on HumanEval but among the worst on CRUXEval.
- **Qwen2.5-Coder-7B:** CRUXEval-I-CoT 56.5 and CRUXEval-O-CoT 56.0. Attribution is ambiguous: one third-party table labels these as base-model numbers, while llm-stats labels 56.0 as the self-reported Instruct number. — [Qwen2.5-Coder Technical Report, arXiv 2409.12186](https://arxiv.org/pdf/2409.12186); [llm-stats](https://llm-stats.com/benchmarks/cruxeval-output-cot)
- **CodeMind IER (explicit output prediction), overall** ([arXiv 2402.09664](https://arxiv.org/html/2402.09664)):

  | Model | Overall |
  |---|---|
  | DeepSeekCoder-Inst-6.7B | 45.54% |
  | SemCoder-S-6.7B | 55.19% |
  | StarCoder2-15B | 51.11% |
  | CodeLlama-Inst-13B | 41.93% |

  - On the most complex set, Avatar, scores fall to about 22–33% (DeepSeekCoder-Inst-6.7B: 22.09% vs 61.11% on HumanEval).
  - Complexity metrics correlate negatively with accuracy. Nested constructs, long loops and non-primitive types hurt, but no per-category numbers are given.
- **Models can pass an example yet fail to predict that example's output when reasoning through their own code**, i.e. specification understanding and execution reasoning are decoupled. — [arXiv 2402.09664](https://arxiv.org/html/2402.09664)
- **Counterfeit programs** ([arXiv 2402.19475](https://arxiv.org/html/2402.19475v1)):
  - When predicting the execution of subtly wrong programs, models other than GPT-4 often output what the correct program would return.
  - Models handle their own counterfeits no differently from other models' counterfeits.
- **LDB** attributes Self-Debugging's limits to LLMs being unreliable at computing variable values. — [arXiv 2402.16906](https://arxiv.org/html/2402.16906)

### Inferences
- **[9B-OK]** Split the work by strength.
  - **Real execution** produces actual outputs, traces and disagreement inputs.
  - **The model** compares a concrete actual output with a concrete expected output, then explains which clause of the task the gap implies.

  Avoid any step where the 9B model must simulate execution of its own code to verify it. Its roughly 45-56% output-prediction accuracy, plus its bias toward predicting the intended output, would hide exactly the misreadings we want to expose.
- μFiX's masked-output step is a different skill: predicting the output from the spec, not from code. It is closer to LiveCodeBench's "test output prediction" task. It errs in the useful direction, because a wrong prediction reveals the misreading. Keep the masked examples short; accuracy falls with input length and complexity.

### Gaps
- I found no small-model CRUXEval-O numbers for qwen3.5:9b or Qwen3 8B.
- No source gives accuracy curves against input length; CRUXEval caps functions at 13 lines.
- I did not read LiveCodeBench's test-output-prediction numbers for 7B models ([arXiv 2403.07974](https://arxiv.org/pdf/2403.07974)), nor DUET ([ACL Findings 2026](https://aclanthology.org/2026.findings-acl.2144.pdf)).
