# Literature Review: Making Reflexion-style Self-Repair Work for a Small Local Code Model

Compiled 2026-12-08 for the Reflexion520 team (target model: Qwen3.5-9B on Ollama, M2 Max 64GB; one model plays every role; budget about 3000 to 8000 calls, one week).

**How to read the verification marks**
- **[V-abs]**: verified on the arXiv abstract page (title, authors, date, ID, the numbers from the abstract).
- **[V-search]**: ID, title and authors confirmed via search results and venue pages; numbers come from secondary summaries.
- **UNVERIFIED**: a claim I could not confirm from a primary page. Do not cite it without checking.
- I did not read full PDFs. Numbers come from abstracts unless stated otherwise. Check the tables before quoting effect sizes in a paper.

---

## 0. Executive summary

1. **For small models, the field has converged on what you measured.** Intrinsic self-correction does not work reliably. The bottleneck is the feedback and verification signal, not the repair step. Self-generated tests are a main source of harm.
2. **The strongest new evidence (2026) is placebo-controlled and matched-budget:**
   - Verma 2026 (arXiv:2607.26117) found that *blind resampling* beats self-repair at 1.5B and 3B and ties it at 7B on MBPP+. Execution feedback adds nothing measurable over a content-free "you failed" notice. Showing the model its own failed code makes it reproduce a near-identical program in 33 to 68% of retries (anchoring).
   - Liang et al. 2026 (arXiv:2608.19626) found that equal-budget independent resampling beats feedback-driven evolution by 6 to 19 points once oracle artifacts are audited.
   - Kadam 2026 (arXiv:2610.38977) re-evaluated 66 techniques. Only 1 beat budget-matched best-of-n on its own target, which is consistent with chance.
3. **Gating matters more than repairing.** On small code LLMs (arXiv:2608.14659), uncertainty-triggered self-correction *reduced* accuracy in 5 of 6 configurations (by 3 to 10 points). Verification-triggered correction improved it (+6 to +26 points on HumanEval). On the reasoning side (arXiv:2609.35832), refinement flips 19.1% of correct answers to wrong for Llama-3.1-8B on GSM8K.
4. **Qwen3.5 0.8B to 9B has already been studied** (arXiv:2608.04355, "The Calibration Floor"). Much apparent self-correction is *format repair*, and a confidence-gating protocol did not reproduce on Qwen3.5. Your harness must separate format fixes (syntax, extraction, missing function name) from content fixes.
5. **The gap you can fill.** Nobody has combined these pieces into one design for a single small model:
   - (a) oracle-free verification: input-only tests plus behavioural consensus, or properties instead of exact expected outputs
   - (b) an *asymmetric* keep-first revision policy that is judged on correct-to-wrong and wrong-to-correct flips
   - (c) anchoring-free retries that still carry *some* information from the failure

   No paper has done this with placebo and budget-matched controls. Section 5 has 7 hypotheses.

---

## A. Why small models fail at self-correction

### A1. Intrinsic self-correction does not work without external signal

- **Huang, Chen, Mishra, Zheng, Yu, Song, Zhou (2024).** *Large Language Models Cannot Self-Correct Reasoning Yet.* ICLR 2024. arXiv:2310.01798. https://arxiv.org/abs/2310.01798 [V-search]
  Without external feedback, LLMs struggle to self-correct and sometimes get worse. Earlier gains depended on *oracle labels* that told the model when to stop. This is directly analogous to your "5-try loop dropped 88%→72%": your stop signal (self-tests) is a noisy oracle.

- **Kamoi, Zhang, Zhang, Han, Zhang (2024).** *When Can LLMs Actually Correct Their Own Mistakes? A Critical Survey of Self-Correction of LLMs.* TACL 12:1417–1440. arXiv:2406.01297. https://arxiv.org/abs/2406.01297 [V-search]
  - No prior work shows that prompted self-correction works in general tasks.
  - Self-correction works when *reliable external feedback* exists, or after large-scale fine-tuning.
  - Section 8 has an experimental-design checklist. Use it: fair baselines, matched compute, and an explicit correct-to-wrong count.

- **Olausson, Inala, Wang, Gao, Solar-Lezama (2024).** *Is Self-Repair a Silver Bullet for Code Generation?* ICLR 2024. arXiv:2306.09896. https://arxiv.org/abs/2306.09896 [V-search]
  - Models: Code Llama, GPT-3.5, GPT-4. Benchmarks: HumanEval, APPS.
  - Once repair cost is counted, gains are modest, vary across data subsets, and sometimes vanish.
  - The bottleneck is *feedback quality*: substituting stronger-model or human feedback gives much larger gains.
  - It also shows that diverse initial samples matter more than deep repair.

- **Zhang, Khalifa, et al. (2024).** *Small Language Models Need Strong Verifiers to Self-Correct Reasoning.* Findings of ACL 2024. arXiv:2404.17140. https://arxiv.org/abs/2404.17140 [V-search]
  Even after self-correction fine-tuning (SCORE), small models improve mainly when paired with a *strong external verifier* (GPT-4). A weak self-verifier is the limit, specifically at the decision of *when* to correct.

- **Tsui (2025).** *Self-Correction Bench: Uncovering and Addressing the Self-Correction Blind Spot in Large Language Models.* NeurIPS 2025. arXiv:2507.02778. https://arxiv.org/abs/2507.02778 [V-search]
  - Across 14 open non-reasoning models, the models fail to correct errors *in their own output* 64.5% of the time on average, yet fix identical errors presented as external.
  - Appending "Wait" reduced the blind spot by 89.3%.
  - Takeaway: the *framing* of whose content is being checked matters. That suggests presenting the candidate as someone else's code (see H5).
  - Follow-up: *Spectral Origins of the Self-Correction Blind Spot in Autoregressive Generation*, arXiv:2607.09803 (2026). I confirmed only that it exists; the content is UNVERIFIED.

### A2. Anchoring / Degeneration-of-Thought

- **Liang, He, Jiao, Wang, Wang, Wang, Yang, Shi, Tu (2024).** *Encouraging Divergent Thinking in Large Language Models through Multi-Agent Debate.* EMNLP 2024. arXiv:2305.19118. https://arxiv.org/abs/2305.19118 [V-search]
  - Defines **Degeneration-of-Thought (DoT)**: once confident, an LLM cannot generate novel thoughts through self-reflection, even when it is wrong.
  - MAD (debaters plus a judge) increases divergence.
  - Caveat: tested on translation and arithmetic, not code. With one small model playing all roles, MAD's diversity comes only from prompting, so expect weaker effects.

- **Verma (2026).** *Try Again, Don't Look Back: Blind Resampling Outperforms Self-Repair in Small Code Models.* arXiv:2607.26117. https://arxiv.org/abs/2607.26117 [V-abs]. **This is the most relevant prior work to yours.**
  - Setup: MBPP+, 1.5B/3B/7B, two model families. Four matched-budget retry conditions: blind resample, content-free failure notice (placebo), real execution feedback, and feedback plus verbal reflection.
  - Blind resampling is best below 7B and statistically tied at 7B. It uses 2.5 to 5.5x fewer tokens.
  - Seeing its own failed attempt costs 6.1 points at 1.5B (p=0.006).
  - Execution feedback is no better than placebo.
  - Near-identical program reproduction is 33 to 68% when shown the previous attempt, versus 2 to 14% under blind resampling.
  - Reflection is the only condition that weakens the anchor, but it is dominated on cost.
  - The penalty size is predicted by baseline quality (r=0.96).
  - **What it does not test:** (i) self-generated tests as the trigger (it presumably uses benchmark-visible tests, UNVERIFIED); (ii) correct-to-wrong flips caused by wrong tests; (iii) any method that keeps failure *information* while dropping the *code*.

- **Adnan & Kuhn (2025).** *The Debugging Decay Index: Rethinking Debugging Strategies for Code LLMs.* arXiv:2506.18403 (later in Scientific Reports). https://arxiv.org/abs/2506.18403 [V-search]
  - Debugging effectiveness decays roughly exponentially. Most models lose 60 to 80% of their debugging capability within 2 to 3 attempts.
  - It proposes *strategic fresh starts* at a decay threshold.
  - The per-model numbers are UNVERIFIED.

- **Tang, Hu, Zhou, Zhong, Zheng, Si, Ellis (2024).** *Code Repair with LLMs gives an Exploration-Exploitation Tradeoff (REx).* NeurIPS 2024. arXiv:2405.17503. https://arxiv.org/abs/2405.17503 [V-search]
  - Chooses which program to refine with Thompson sampling, treating it as an arm-acquiring bandit.
  - Reports 1.5 to 5x fewer API calls.
  - Formalizes "repair deep vs. explore wide".

### A3. Wrong self-generated tests and the oracle problem

- **Chen, Tao, Zhang, et al. (2025).** *Revisit Self-Debugging with Self-Generated Tests for Code Generation.* ACL 2025. arXiv:2501.12793. https://arxiv.org/abs/2501.12793 [V-abs]
  - Post-execution self-debugging with self-generated tests *struggles on basic problems* (HumanEval/MBPP). The authors attribute this to bias from wrong tests.
  - **In-execution** debugging (intermediate runtime states, no pass/fail verdict from possibly-wrong assertions) reduces this bias.
  - A secondary summary says Qwen2.5-Coder-7B-Instruct shows *declines* with post-execution self-debugging. That matches your 7B data; confirm in the ACL tables.
  - Adding detailed (possibly wrong) feedback was worse than pass/fail labels alone. That is consistent with your 33% vs 12% abandonment finding.

- **Zhao, Zhou, Cohen (2026).** *Evaluating and Mitigating the Misguidance Effect of Buggy Code in LLM-Generated Unit Tests.* ISSTA 2026. arXiv:2607.22883. https://arxiv.org/abs/2607.22883 [V-abs]
  - When the code under test is in the prompt, LLMs write tests that *assert the code's (buggy) behaviour*, and fewer bug-finding tests.
  - Fix: generate tests from an LLM-written *specification docstring* instead of the code.
  - Implication: in your loop, the test writer must never see the candidate code.

- **Liang, Gan, Ying, Wei, Cui, Ni (2026).** *Auditing and Decomposing Feedback-Driven Evolution in LLM Test Generation under the Oracle Problem.* arXiv:2608.19626. https://arxiv.org/abs/2608.19626 [V-abs]
  - Generated outputs match a panel of 3 agreeing accepted implementations only 27.8% and 50.1% of the time.
  - A single-reference oracle inflates measured gains by 9.5 to 14.9 points.
  - After auditing, equal-budget resampling beats evolution by 6.0 to 18.8 points.
  - Real feedback minus placebo is about 0 (-0.5 to +2.0).
  - Of the inputs the panel disconfirmed, 94.4% were judged *invalid inputs* by human annotators. **Invalid inputs** (outside the spec's precondition) are a major, under-discussed source of false failures. Your "wrong tests" may be partly *invalid-input* tests, not wrong-expected-output tests. Measure this.

- **Taherkhani, Shin, Tahir, Misu, Gattani, Hemmati (2024; rev. 2026).** *Toward Automated Validation of Language Model Synthesized Test Cases using Semantic Entropy (VALTEST).* arXiv:2411.08254. https://arxiv.org/abs/2411.08254 [V-abs]
  - Builds semantic-entropy features over *test generations*, then trains an ML classifier.
  - Up to +29% test validity, with higher pass@1.
  - Needs a trained classifier and labelled data. Model sizes are not in the abstract.

- **Taherkhani, DaghighFarsoodeh, Chowdhury, Pham, Hemmati (2026).** *Consistency Meets Verification: Enhancing Test Generation Quality in LLMs Without Ground-Truth Solutions (ConVerTest).* arXiv:2602.10522. https://arxiv.org/abs/2602.10522 [V-abs]
  - Combines self-consistency majority voting for tests, Chain-of-Verification, and dual execution agreement.
  - Up to +39% test validity on BigCodeBench and LBPP. Models unstated.

- **Prasad, Stengel-Eskin, Chen, Khan, Bansal (2025).** *Learning to Generate Unit Tests for Automated Debugging (UTGen / UTDebug).* arXiv:2502.01619. https://arxiv.org/abs/2502.01619 [V-search]
  - Shows a *trade-off*: tests good at revealing errors are worse at predicting the correct output.
  - UTDebug uses test-time compute for output prediction and **validates and backtracks edits across multiple generated tests** to avoid overfitting to one wrong test.
  - This is the closest prior work to "regression-guarded acceptance" (H4).

- **Chen, Zhang, et al. (2024).** *B4: Towards Optimal Assessment of Plausible Code Solutions with Plausible Tests.* ASE 2024. arXiv:2409.08692. https://arxiv.org/abs/2409.08692 [V-search]
  - Theory for selecting a solution when both the code and the tests may be wrong.
  - Up to +50% relative over the strongest heuristic in the hardest settings.

- **Oracle-accuracy context.**
  - *Can we find bugs using LLM-generated oracles?* arXiv:2410.21136 [V-search; details UNVERIFIED]. LLMs classify assertions *less* accurately when the code is buggy, because they follow the implementation.
  - TrickyBugs, arXiv:2404.10304 [V-search; details UNVERIFIED]. Argues against majority voting as an oracle because program variants share defects. This is consistent with your finding that the execution vote is accurate only when the model can already solve the task.

### A4. Sycophancy to feedback, risk of revision, and measurement artifacts

- **Zhang (2026).** *When Should LLMs Trust Their Own Revisions? A Risk-Aware Study of Intrinsic Self-Correction.* arXiv:2609.35832. https://arxiv.org/abs/2609.35832 [V-abs]
  - Covers 29 open models on BoolQ, GSM8K and Corr2Cause.
  - Llama-3.1-8B gains +25.5 points on GSM8K from refinement, yet flips 19.1% of initially correct answers to wrong.
  - Compares three policies: keep-initial, always-revise, gated. Which policy wins depends on the task.
  - Argues that self-correction should be evaluated *as a revision policy* with both recovered and introduced errors. This matches your framing exactly.

- **Chen, Qu, Wang (2026).** *The Calibration Floor: Format Repair Can Masquerade as Self-Correction at Small-to-Mid Scale.* arXiv:2608.04355. https://arxiv.org/abs/2608.04355 [V-abs]
  - Uses **Qwen3.5 0.8B to 9B** (your exact model family) plus Gemma-4-12B.
  - Format effects (parseability changes) often exceed content effects. Grammar-constrained decoding closes a median 71% of the naive-vs-content gap.
  - A published confidence-gating protocol *did not reproduce* on Qwen3.5.
  - **Methodological must:** log whether each flip is a format or extraction change or a semantic change.

- **Rakasi, Lalwani, Srivastava, Palanivel, Adeleke, Li, Wu (2026).** *When Uncertainty Isn't Enough: An Empirical Study of Self-Correction in Code Generation.* arXiv:2608.14659. https://arxiv.org/abs/2608.14659 [V-abs]
  - Three small code LLMs (unnamed in the abstract) on HumanEval and BigCodeBench.
  - Multi-sample P(True) is the best uncertainty signal; the others, including semantic-entropy probes, are weak.
  - Uncertainty-triggered self-correction hurt accuracy in 5 of 6 configs (by 3 to 10 points).
  - Verification-triggered correction helped (+6 to +26 on HumanEval, +8 to +20 on BigCodeBench). Gains scale inversely with baseline strength.
  - Recommendation: use cheap uncertainty only as a gate for execution-based checks.

- **General sycophancy literature (non-code).** Regressive sycophancy (abandoning a correct answer under pushback) is well documented: SycEval; *Challenging the Evaluator*, arXiv:2509.16533 [V-search, details UNVERIFIED].
  - Casual or assertive feedback sways models more than justified feedback. That is consistent with your finding that verbal reflection increased abandonment 33% vs 12%: the reflection is a confident, persuasive narrative.
  - I found **no code-specific benchmark of regressive sycophancy to wrong tests**. Your 33%/12% measurement is itself a novel datum.

- **Song et al. (2025).** *Mind the Gap: Examining the Self-Improvement Capabilities of Large Language Models.* ICLR 2025. arXiv:2412.02674. https://arxiv.org/abs/2412.02674 [V-search]
  - Formalizes the generation-verification gap. It scales with pretraining FLOPs, so it is small for small models.
  - It also finds that cross-verification gaps grow with verifier strength.
  - Explains why a 9B model judging its own tests is near chance.

---

## B. Inference-time methods relevant to small (≤14B) code models

Effect sizes are from abstracts or secondary summaries. Model sizes are listed where reported.

| Method | Citation | Mechanism | Reported effect | Small-model evidence |
|---|---|---|---|---|
| **CodeT** | Chen et al. 2022, ICLR 2023, arXiv:2207.10397 [V-search] | Same model writes tests; RANSAC-style dual execution agreement picks the solution cluster | code-davinci-002 HumanEval pass@1 47.0→65.8; MBPP 58.1→67.7 | Tested on 5 models incl. smaller CodeGen/InCoder (sizes UNVERIFIED) |
| **MBR-exec** | Shi, Fried, Ghazvininejad, Zettlemoyer, Wang 2022, EMNLP, arXiv:2204.11454 [V-search] | Execute candidates on test *inputs*, select by output agreement (no expected outputs needed) | Consistent gains over execution-unaware selection | Codex-era models |
| **MPSC** | Huang, Lu, Chen, Wan, Duan 2024, ACL, arXiv:2309.17272 [V-search] | 3-partite consistency graph over solutions, specifications, tests | ChatGPT HumanEval +15.9, MBPP +6.4 (version-dependent) | ChatGPT-based |
| **S\*** | Li et al. 2025, Findings EMNLP, arXiv:2502.14382 [V-search] | Parallel samples + sequential debugging on public tests + **adaptive distinguishing inputs** with pairwise LLM-judged selection | 3B model outperforms GPT-4o-mini; R1-Distill-32B 85.7% LCB | 12 models incl. 3B and 7B Qwen (per-size numbers UNVERIFIED) |
| **SEP** | Cho, Wang, Sui, Grama 2026, arXiv:2604.06485 [V-abs] | Symbolic execution partitions candidates into equivalence classes; pick dominant class; no extra LLM calls | N=10: HumanEval+ 0.754→0.826; LCB 0.565→0.647 | Models UNVERIFIED |
| **Fewer Bits, More Tries** | Galanti, Susskind, Malach 2026, arXiv:2610.15372 [V-abs] | Parallel attempts + selection by public/model-generated tests on local hardware | Qwen 7B ×8 attempts ≈ 32B on MBPP+, beats it on 3 other benchmarks; 4x less memory | **Directly your setting** (single-user local HW) |
| **Self-Debugging** | Chen, Lin, Schärli, Zhou 2023, ICLR 2024, arXiv:2304.05128 [ID from memory, not re-fetched] | Rubber-duck explanation + execution feedback | Large gains for big models with oracle/visible tests | Weak for small models with self-tests (see 2501.12793) |
| **Reflexion** | Shinn et al. 2023, NeurIPS, arXiv:2303.11366 [ID from memory, not re-fetched] | Verbal reflection memory + self-generated tests | GPT-4 HumanEval 91% (reported) | Small-model replications negative (your data; 2607.26117) |
| **LDB** | Zhong, Wang, Shang 2024, Findings ACL, arXiv:2402.16906 [V-search] | Block-level runtime-state verification during debugging | Up to +9.8% on HumanEval/MBPP/TransCoder | Several backbones incl. CodeLlama-7B (UNVERIFIED) |
| **In-execution self-debug** | Chen et al. 2025, arXiv:2501.12793 [V-abs] | Use intermediate runtime states instead of pass/fail on self-tests | Beats post-execution; avoids test bias | **Qwen2.5-Coder-7B** included |
| **AlphaCodium** | Ridnik, Kredo, Friedman 2024, arXiv:2401.08500 [V-search] | Flow: self-reflection on problem, public-test iteration, AI-generated tests, "double validation" | GPT-4 CodeContests pass@5 19→44% | About 15 to 20 calls/solution; small-model results UNVERIFIED |
| **LATS** | Zhou et al. 2024, ICML, arXiv:2310.04406 [V-search] | MCTS + reflection + value function | GPT-4 HumanEval 92.7/94.4 (version-dependent) | Expensive; not small-model |
| **PlanSearch** | Wang et al. 2025, ICLR, arXiv:2409.03733 [V-search] | Search over NL observations/plans to raise *idea diversity* | Sonnet-3.5 LCB pass@200 77.0 vs 41.4 pass@1; diversity predicts search gains | Lowers pass@1 slightly, raises pass@k |
| **REx** | Tang et al. 2024, arXiv:2405.17503 [V-search] | Thompson-sampling which program to refine | 1.5 to 5x fewer calls | GPT-4-era |
| **Property-based (PGS)** | He et al. 2025, arXiv:2506.18315 [V-search] | Generator + Tester; tester writes *properties* (PBT), feedback from minimal counterexample | +23 to 37% relative pass@1 vs TDD baselines | HumanEval/MBPP/LCB; sizes UNVERIFIED |
| **Semantic triangulation** | Dai, Liang, Xu, Xie, Mechtaev 2025/26, arXiv:2511.12288 [V-abs] | Transform the problem into a *dissociative* variant (inversion, decomposition, enumeration); agreement between independent solutions to both certifies correctness | +16% correct-selection probability; +7% reliability with abstention | GPT-4o/DeepSeek-V3/Gemini Flash |
| **Task abstention** | Zhou et al. 2026, arXiv:2605.17029 [V-abs] | Calibrated abstention via multiple hypothesis testing on execution-outcome consistency; "sample-test dual filtering" prunes tests with high output disagreement | Better hallucination-task detection (numbers UNVERIFIED) | "Open-source code LLMs" |
| **VALTEST / ConVerTest** | arXiv:2411.08254, arXiv:2602.10522 [V-abs] | Validate generated tests (semantic entropy; consensus + dual execution) | +29% / +39% test validity | Sizes UNVERIFIED |
| **CodeRM-8B** | Ma et al. 2025, ACL, arXiv:2501.01054 [V-search] | Fine-tuned 8B unit-test generator; scale #tests with difficulty | +18.4% HumanEval+ for Llama3-8B best-of-N | Requires a second model, which breaks your one-model constraint |
| **Debugging decay restarts** | arXiv:2506.18403 [V-search] | Fresh start when decay crosses threshold | Gains reported (numbers UNVERIFIED) | 18 models (UNVERIFIED) |
| **Cross-Context Review** | Song 2026, arXiv:2603.12123 [V-abs] | Review in a fresh session with no production context | v2: not significant vs same-session review; only beats repeated self-review | Models unnamed |
| **Self-Contrast** | Zhang et al. 2024, ACL, arXiv:2401.02009 [V-search] | Multiple solving perspectives, then contrast disagreements into a checklist | Gains on math and translation | Reflection is overconfident/erratic otherwise |
| **Failure memory (agentic)** | Ye, Zhou, Yao, Ge 2026, arXiv:2610.41433 [V-abs] | Transcript / self-lesson / test signals vs notice-only | All memory +5.5 to +9.9 points vs plain retry, none significant; lesson ≤ transcript; seeing test results broke more other tests | gpt-5.4-mini |
| **Budget-matched re-evaluation** | Kadam 2026, arXiv:2610.38977 [V-abs] | 66 techniques vs best-of-n | Only 1 of 66 beat best-of-n beyond 95% CI | Warns about HumanEval+ contamination |
| **Iterative self-repair scale study** | Arimbur 2026, arXiv:2604.10508 [V-abs] | Execution-error feedback, up to 5 attempts | +4.9 to +17.1 HumanEval, +16 to +30 MBPP across 7 models incl. Llama-3.1-8B; most gain in first 2 attempts; assertion (logic) errors about 45% repairable | Likely benchmark tests (oracle), not self-tests (UNVERIFIED) |

**Synthesis for B.**
- Positive results for small models come almost entirely from **(i) sampling breadth plus (ii) execution-based selection that does not trust single expected outputs**: MBR-exec, CodeT, S*, SEP, Fewer-Bits, abstention.
- They also come from **in-execution signals** that avoid wrong assertions.
- Methods that rely on **verbal self-critique, or on repairing in the context of one's own failed code**, are neutral-to-harmful below about 10B.
- Positive repair results for 8B models (2604.10508) appear to use *correct* oracle feedback. The problem is the oracle, not the repair.

---

## C. Gaps and what has not been done

1. **No placebo-controlled study of self-repair where the trigger is *self-generated* tests**, scored as a revision policy (correct-to-wrong vs wrong-to-correct flips) with a keep-first arm. Verma 2607.26117 uses a non-self-test trigger (UNVERIFIED). 2609.35832 is not code. 2608.14659 doesn't break down flips.
2. **No method uses an asymmetric decision rule that encodes a keep-first prior** (switch only when evidence clears a high bar that scales with the observed false-alarm rate of self-tests). Abstention work (2605.17029) abstains rather than choosing between first and revised answers.
3. **Information without anchoring.** Verma shows code-in-context anchors and feedback content adds nothing. Nobody has tested *code-free failure information*: a failing input with no expected output, or an abstract "approach to avoid" summary, given to a *fresh* sample.
4. **Invalid-input tests vs wrong-expected-output tests** are not separated in small-model self-repair work. 2608.19626 shows invalid inputs dominate panel-disconfirmed cases in test generation.
5. **Behavioural-locality of true fixes.** Do correct repairs change behaviour on few inputs while spurious "fixes" rewrite broadly? This is untested. UTDebug backtracks on test regressions but does not use behavioural distance as an acceptance criterion.
6. **Properties vs example oracles for a single small model.** PGS uses properties, but nobody has measured whether property checks have a lower *false-alarm rate on correct code* than example tests for ≤10B models. False alarms are the dominant failure in your data.
7. **"External-framing" of self-review in code.** The Self-Correction Blind Spot suggests that presenting one's own code as third-party code changes correction behaviour. Untested for code repair and for sycophancy to wrong tests.

---

## 5. Hypotheses for a new method (falsifiable, one-week pilots)

**Shared setup for all pilots**
- **Model:** Qwen3.5-9B via Ollama, fixed temperature. Use T=0.2 for the first answer and T=0.8 for diverse samples. Fix thinking mode on or off throughout and report it.
- **Tasks:**
  - The 60 "first answer failed its own tests" tasks (the critical stratum).
  - Plus about 140 more tasks from HumanEval+ and MBPP+ to get about 200 total.
  - Where possible, add about 100 post-cutoff LiveCodeBench problems to check contamination (2610.38977 warns HumanEval+ is contaminated).
- **Metrics:**
  - EvalPlus pass@1 of the *final* answer.
  - Correct-to-wrong (C→W) and wrong-to-correct (W→C) flip counts relative to the first answer.
  - Net = W→C − C→W.
  - Calls/task.
  - A format-vs-content flag on each flip (per 2608.04355).
- **Statistics:** paired McNemar test on per-task final correctness vs keep-first. With about 200 tasks, a net gain needs roughly 12 or more more W→C than C→W flips to reach p<0.05, assuming about 20 to 30 discordant tasks. Report CIs.
- **Mandatory baselines (all budget-matched):**
  - B0: keep-first
  - B1: plain Reflexion (your current loop)
  - B2: blind resample + self-test selection (Verma-style)
  - B3: MBR-exec / CodeT selection at the same number of calls

  A new method must beat **B0 and B2**, not just B1.

### H1. Asymmetric behavioural-consensus gate ("burden of proof on the switch")
- **Mechanism.**
  1. Generate the first answer A0.
  2. Generate **input-only tests**: k=8 to 10 inputs written from the spec, with no expected outputs and without seeing code (2607.22883). Drop inputs that crash a majority of candidates; they are probably invalid (2608.19626).
  3. Draw n=4 to 6 *blind* fresh samples (no A0 in context).
  4. Cluster all n+1 programs by output vectors (MBR-exec).
  5. **Keep A0 unless** a cluster that excludes A0 holds ≥ τ of the samples *and* A0's cluster is a singleton. τ is set from the measured false-alarm rate, e.g. τ=0.6.
  6. Self-written assertions are used *only* as a tie-breaker, never as the trigger.
- **Closest prior:** MBR-exec arXiv:2204.11454; CodeT arXiv:2207.10397; Fewer-Bits arXiv:2610.15372; abstention arXiv:2605.17029; S* arXiv:2502.14382.
- **Novelty:** prior work does *selection* (symmetric argmax) or *abstention*. H1 is an asymmetric *revision policy* with an explicit keep-first prior. It is evaluated on C→W/W→C against placebo and blind-resample baselines, and it uses no expected outputs.
- **Prediction:**
  - C→W ≤ 2% (vs about 16% implied by your 88→72 drop).
  - Pass@1 ≥ keep-first + 2 points overall.
  - On the 60-task stratum, it beats keep-first and Reflexion.
  - It is no worse than symmetric MBR-exec on W→C while having fewer C→W.
- **Falsified if** net gain over keep-first is ≤ 0, or if symmetric MBR-exec matches it on C→W.
- **Pilot:**
  - Arms: B0, B1, B2, symmetric MBR-exec, H1 at τ∈{0.5, 0.67}.
  - Calls: about 1 input-gen + 5 samples = 6 per task; × 200 tasks × 2 τ values sharing samples, so about 1,200 calls. Baselines add about 2,000.

### H2. Code-free failure information beats both code-in-context repair and blind resampling ("forget the code, keep the clue")
- **Mechanism.** When a retry is triggered (e.g. by H1's gate), the fresh sample's prompt contains the spec plus:
  - (a) the *failing input only* (no expected output, no code), or
  - (b) a one-line *abstract description of the rejected approach* ("avoid: sorting then two-pointer"), written by a separate call that sees the code. Only the summary crosses into the generator.

  This removes the anchor (near-duplicates) while keeping a diversity hint.
- **Closest prior:** Verma arXiv:2607.26117 (blind vs feedback vs placebo); Ye et al. arXiv:2610.41433 (failure memory, n.s.); PlanSearch arXiv:2409.03733; DDI restarts arXiv:2506.18403.
- **Novelty:** Verma's conditions all either show the code or give no info. No one has tested information-carrying, code-free retries on a small model.
- **Prediction:**
  - Near-duplicate rate (normalized-AST or output-vector identity with A0) for (a) and (b) ≤ blind resample + 5 points, versus 33 to 68% for code-in-context.
  - W→C on truly-wrong tasks: (b) > blind resample by ≥ 5 points (e.g. 25% vs 18%, against your measured 14 to 20% with reflection).
- **Falsified if** (a)/(b) ≤ blind resample on W→C, consistent with Verma's "content adds nothing".
- **Pilot:**
  - Restrict to the tasks whose first answer is really wrong per EvalPlus. Pool your held-out set plus new failures, about 60 to 80 tasks.
  - Arms: notice-only placebo, blind resample, code+raw output, code+reflection, (a), (b).
  - 3 retries each, so 6 × 3 × 70 ≈ 1,260 calls, plus about 210 summary calls.

### H3. Property checks have a lower false-alarm rate on correct code than example tests for a 9B model
- **Mechanism.** Instead of `assert f(x)==y` (which requires the model to *solve* the task to write y), ask for oracle-free properties:
  - type/shape
  - invariants (e.g. output is a permutation of the input)
  - metamorphic relations (e.g. f(reverse(x)) relation)
  - idempotence
  - bounds

  Properties are run on the H1 inputs. Only property violations can trigger repair.
- **Closest prior:** PGS arXiv:2506.18315; metamorphic baselines in arXiv:2511.12288.
- **Novelty:** PGS measures end pass@1. Nobody has measured the *false-alarm rate on known-correct code* and *recall on known-wrong code* of properties vs example asserts for a single ≤10B model, or used them as the gate in a keep-first policy.
- **Prediction:**
  - False-alarm rate (fraction of EvalPlus-correct first answers flagged): properties ≤ 1/2 of example tests (e.g. 8% vs 20%).
  - Recall on wrong answers ≥ 0.6× that of example tests.
  - As a gate for H2-style retry, net pass@1 > keep-first.
- **Falsified if** the property false-alarm rate is not lower, or recall collapses below 0.4× example tests.
- **Pilot:**
  - 200 tasks. Write 5 properties and 5 example asserts each (2 calls).
  - Run both on first answers. The diagnostic itself needs no repair calls, about 400 calls.
  - Then gate retries for about 600 more.

### H4. Behavioural locality: true fixes change behaviour on few inputs, spurious "fixes" rewrite broadly (a regression-guarded acceptance rule)
- **Mechanism.** For any proposed revision A1, compute the fraction of H1's validated inputs on which A1 and A0 differ (Δ). Accept A1 only if:
  - it passes the triggering check, and
  - Δ ≤ δ (local change), or the A1-cluster has blind-sample support (H1).

  Hypothesis: C→W abandonment of correct code (your 33%) shows large Δ, because the model rewrites to satisfy a wrong test and changes behaviour elsewhere. Genuine W→C fixes have small Δ, because a bug usually affects a subset of inputs.
- **Closest prior:** UTDebug's validate-and-backtrack (arXiv:2502.01619); the observation in arXiv:2610.41433 that retries which saw test results broke more other tests.
- **Novelty:** using *behavioural distance to the original* as an acceptance criterion, without any trusted oracle, is untested as far as I found.
- **Prediction:** on logged flips from your existing Reflexion runs (zero new generation calls needed, only re-execution), the AUROC of Δ for separating C→W from W→C is ≥ 0.70.
- **Falsified if** AUROC ≤ 0.6.
- **Pilot:**
  - Phase 1: offline analysis on your existing logged revisions; about 100 calls for input generation only.
  - Phase 2: if it passes, plug it in as an acceptance rule, about 1,000 calls.

  **This is the cheapest high-information experiment. Do it first.**

### H5. External-framing de-anchors and de-sycophantizes the reviewer
- **Mechanism.** Present the candidate and failing test as "code written by a junior colleague; the test was written by a different colleague and may be wrong". Never reveal it is the model's own work. Present raw output only, with no verbal reflection. Ask for one structured verdict: {code bug, test bug, invalid input}, plus a minimal patch only if "code bug".
- **Closest prior:** Self-Correction Blind Spot arXiv:2507.02778; Cross-Context Review arXiv:2603.12123; sycophancy to casual feedback arXiv:2509.16533.
- **Novelty:** the blind-spot effect is untested on code repair, and untested on *abandoning correct code* under a wrong test.
- **Prediction:** the abandonment rate of correct code under wrong tests falls from about 12% (raw-output baseline) to ≤ 7%, without reducing W→C.
- **Caveat:** your LLM test-checker was near chance, so the prior is low. Include it because it is cheap and directly tests a published mechanism.
- **Pilot:**
  - Reuse your wrong-test/correct-code pairs (the 33%/12% set) plus truly-wrong pairs.
  - Arms: self-framed raw, self-framed reflection, external-framed raw.
  - About 3 arms × 3 seeds × 100 pairs ≈ 900 calls.

### H6. Diversity-forced re-plan for the truly-wrong case (plan-level, not code-level, retries)
- **Mechanism.** When H1's gate says A0 is unsupported:
  1. Generate m=4 short NL plans, each required to use a *different named strategy* from A0's extracted strategy and from each other (PlanSearch-style).
  2. Code each plan once.
  3. Select by the behavioural consensus among {plans' codes ∪ blind samples}.
- **Closest prior:** PlanSearch arXiv:2409.03733; MAD/DoT arXiv:2305.19118; semantic triangulation arXiv:2511.12288.
- **Novelty:** applied as a *conditional* branch for a single small model, inside a keep-first policy, with a matched-budget comparison to blind samples. PlanSearch reported lower pass@1 unconditionally; conditioning on a failure signal may avoid that.
- **Prediction:** on truly-wrong tasks, W→C for plan-diverse ≥ blind resample + 5 points at equal calls, and the number of distinct output-vector clusters is higher.
- **Falsified if** it is ≤ blind resample.
- **Pilot:** 70 truly-wrong tasks × (1 plan call + 4 code calls) vs 5 blind samples, so about 700 calls.

### H7. In-execution trace feedback instead of assertion verdicts closes the wrong-test channel
- **Mechanism.** When repair is triggered, give the model the *execution trace* of A0 on the failing input (intermediate variable values, LDB-style blocks) but **no expected output and no pass/fail verdict**. Ask: "Does this trace match what the spec requires?" Repair only if the model identifies a concrete divergent step.
- **Closest prior:** in-execution self-debugging arXiv:2501.12793 (includes Qwen2.5-Coder-7B); LDB arXiv:2402.16906.
- **Novelty:** 2501.12793 compared in-execution with post-execution, not with keep-first or blind resample. LDB used visible correct tests. Testing it as a sycophancy-proof channel (wrong expected outputs can't leak in) inside a keep-first policy is new.
- **Prediction:** C→W ≤ 1/2 of raw-output repair, with W→C ≥ raw-output repair.
- **Falsified if** C→W does not fall.
- **Pilot:** 200 tasks gated by self-tests; arms raw-output repair vs trace repair; about 2 × 200 × 2 ≈ 800 calls.

### Suggested combined method (if pilots H1/H4 pass): "Keep-First with Behavioural Burden of Proof" (KF-BBP)
1. Write A0, generate input-only tests, and draw blind samples (H1).
2. If A0 is in a supported cluster, stop. This should cover most tasks cheaply.
3. Otherwise, run code-free informed retries (H2) or plan-diverse retries (H6).
4. Accept a switch only with cluster support and/or locality (H4).

Expected cost is about 6 to 12 calls/task, so about 2,400 calls for 200 tasks per configuration. That fits the budget with ablations.

---

## 6. Recommended week plan (call budget about 6,000)

| Day | Work | Calls |
|---|---|---|
| 1 | Harness: input-only test gen, output-vector clustering, near-duplicate metric, format-vs-content flip logging, McNemar script. Re-run B0 and B2 on 200 tasks. | about 1,200 |
| 2 | **H4 offline** on existing logs (cheap, decisive). H3 diagnostic (false-alarm rates). | about 500 |
| 3 to 4 | H1 (with τ sweep) vs symmetric MBR-exec vs B1. | about 1,500 |
| 4 to 5 | H2 and H6 on truly-wrong stratum. | about 2,000 |
| 6 | Combined KF-BBP on held-out tasks plus about 100 LiveCodeBench post-cutoff problems. | about 1,000 |
| 7 | Analysis and write-up. | 0 |

**Pitfalls to pre-empt**
- **Format repair masquerading as content repair** (2608.04355). Use strict extraction and check that the function name and signature are present.
- **Contamination** on HumanEval and MBPP (2610.38977).
- **Single-reference oracle inflation** (2608.19626). EvalPlus is a strong oracle, so this is fine for final scoring, but never use self-tests for scoring.
- **Not matching budgets.** Every method must be compared to blind best-of-n at equal calls (2610.38977; 2607.26117).
- **Thinking mode.** Qwen3.5's thinking mode changes token cost and possibly anchoring. Fix it per arm and report.

---

## 7. Reference list (alphabetical by first author; arXiv IDs)

- Adnan & Kuhn 2025. The Debugging Decay Index. arXiv:2506.18403. https://arxiv.org/abs/2506.18403
- Arimbur 2026. How Many Tries Does It Take? Iterative Self-Repair in LLM Code Generation Across Model Scales and Benchmarks. arXiv:2604.10508. https://arxiv.org/abs/2604.10508
- Chen, B. et al. 2022. CodeT: Code Generation with Generated Tests. arXiv:2207.10397. https://arxiv.org/abs/2207.10397
- Chen, M. et al. 2024. B4: Towards Optimal Assessment of Plausible Code Solutions with Plausible Tests. arXiv:2409.08692. https://arxiv.org/abs/2409.08692
- Chen, M., Qu, Wang 2026. The Calibration Floor. arXiv:2608.04355. https://arxiv.org/abs/2608.04355
- Chen, X. et al. 2025. Revisit Self-Debugging with Self-Generated Tests for Code Generation. arXiv:2501.12793. https://arxiv.org/abs/2501.12793
- Chen, X., Lin, Schärli, Zhou 2023. Teaching Large Language Models to Self-Debug. arXiv:2304.05128 (ID from memory, not re-fetched). https://arxiv.org/abs/2304.05128
- Cho, Wang, Sui, Grama 2026. Inference-Time Code Selection via Symbolic Equivalence Partitioning. arXiv:2604.06485. https://arxiv.org/abs/2604.06485
- Dai, Liang, Xu, Xie, Mechtaev 2025. Reducing Hallucinations in LLM-Generated Code via Semantic Triangulation. arXiv:2511.12288. https://arxiv.org/abs/2511.12288
- Galanti, Susskind, Malach 2026. Fewer Bits, More Tries. arXiv:2610.15372. https://arxiv.org/abs/2610.15372
- He, L. et al. 2025. Use Property-Based Testing to Bridge LLM Code Generation and Validation (PGS). arXiv:2506.18315. https://arxiv.org/abs/2506.18315
- Huang, B. et al. 2024. Enhancing LLMs in Coding Through Multi-Perspective Self-Consistency. arXiv:2309.17272. https://arxiv.org/abs/2309.17272
- Huang, J. et al. 2024. Large Language Models Cannot Self-Correct Reasoning Yet. arXiv:2310.01798. https://arxiv.org/abs/2310.01798
- Kadam 2026. Beyond Passing Tests: A Systematic Review and Controlled Re-evaluation... arXiv:2610.38977. https://arxiv.org/abs/2610.38977
- Kamoi et al. 2024. When Can LLMs Actually Correct Their Own Mistakes? arXiv:2406.01297. https://arxiv.org/abs/2406.01297
- Li, D. et al. 2025. S*: Test Time Scaling for Code Generation. arXiv:2502.14382. https://arxiv.org/abs/2502.14382
- Liang, T. et al. 2024. Encouraging Divergent Thinking in LLMs through Multi-Agent Debate. arXiv:2305.19118. https://arxiv.org/abs/2305.19118
- Liang, Y. et al. 2026. Auditing and Decomposing Feedback-Driven Evolution in LLM Test Generation under the Oracle Problem. arXiv:2608.19626. https://arxiv.org/abs/2608.19626
- Luan et al. 2026. Repair or Resample? Rethinking Failure Debugging in LLM Multi-Agent Systems (SymTrace). arXiv:2608.25920. https://arxiv.org/abs/2608.25920. *Note:* this is about multi-agent-system debugging, not code self-repair. Unguided reruns repaired only 6.90% of 536 failures; symptom-anchored intervention repaired 20.15%. Model sizes are not stated. Relevance to you: "where you intervene" matters more than "how often you regenerate".
- Ma, Z. et al. 2025. Dynamic Scaling of Unit Tests for Code Reward Modeling (CodeRM-8B). arXiv:2501.01054. https://arxiv.org/abs/2501.01054
- Olausson et al. 2024. Is Self-Repair a Silver Bullet for Code Generation? arXiv:2306.09896. https://arxiv.org/abs/2306.09896
- Prasad et al. 2025. Learning to Generate Unit Tests for Automated Debugging. arXiv:2502.01619. https://arxiv.org/abs/2502.01619
- Rakasi et al. 2026. When Uncertainty Isn't Enough: An Empirical Study of Self-Correction in Code Generation. arXiv:2608.14659. https://arxiv.org/abs/2608.14659
- Ridnik, Kredo, Friedman 2024. AlphaCodium. arXiv:2401.08500. https://arxiv.org/abs/2401.08500
- Shi, F. et al. 2022. Natural Language to Code Translation with Execution (MBR-exec). arXiv:2204.11454. https://arxiv.org/abs/2204.11454
- Shinn et al. 2023. Reflexion. arXiv:2303.11366 (ID from memory, not re-fetched). https://arxiv.org/abs/2303.11366
- Song, T.-E. 2026. Cross-Context Review. arXiv:2603.12123. https://arxiv.org/abs/2603.12123
- Song, Y. et al. 2025. Mind the Gap: Examining the Self-Improvement Capabilities of LLMs. arXiv:2412.02674. https://arxiv.org/abs/2412.02674
- Taherkhani et al. 2024. VALTEST (Semantic Entropy test validation). arXiv:2411.08254. https://arxiv.org/abs/2411.08254
- Taherkhani et al. 2026. ConVerTest. arXiv:2602.10522. https://arxiv.org/abs/2602.10522
- Tang, H. et al. 2024. Code Repair with LLMs gives an Exploration-Exploitation Tradeoff (REx). arXiv:2405.17503. https://arxiv.org/abs/2405.17503
- Tsui 2025. Self-Correction Bench. arXiv:2507.02778. https://arxiv.org/abs/2507.02778
- Verma 2026. Try Again, Don't Look Back: Blind Resampling Outperforms Self-Repair in Small Code Models. arXiv:2607.26117. https://arxiv.org/abs/2607.26117
- Wang, E. et al. 2025. Planning in Natural Language Improves LLM Search for Code Generation (PlanSearch). arXiv:2409.03733. https://arxiv.org/abs/2409.03733
- Ye, Zhou, Yao, Ge 2026. What Does a Repair Agent Gain from Remembering Its Failure? arXiv:2610.41433. https://arxiv.org/abs/2610.41433
- Zhang, T. 2026. When Should LLMs Trust Their Own Revisions? arXiv:2609.35832. https://arxiv.org/abs/2609.35832
- Zhang, W. et al. 2024. Self-Contrast. arXiv:2401.02009. https://arxiv.org/abs/2401.02009
- Zhang, Y., Khalifa et al. 2024. Small Language Models Need Strong Verifiers to Self-Correct Reasoning. arXiv:2404.17140. https://arxiv.org/abs/2404.17140
- Zhao, Zhou, Cohen 2026. Misguidance Effect of Buggy Code in LLM-Generated Unit Tests. arXiv:2607.22883. https://arxiv.org/abs/2607.22883
- Zhong, Wang, Shang 2024. Debug like a Human (LDB). arXiv:2402.16906. https://arxiv.org/abs/2402.16906
- Zhou, A. et al. 2024. Language Agent Tree Search (LATS). arXiv:2310.04406. https://arxiv.org/abs/2310.04406
- Zhou, Y. et al. 2026. Task Abstention for Large Language Models in Code Generation. arXiv:2605.17029. https://arxiv.org/abs/2605.17029

**UNVERIFIED / not cited as evidence:** per-model numbers for S*, LDB, DDI and AlphaCodium at small sizes; whether Verma 2607.26117 used self-generated or benchmark-visible tests as the retry trigger; details of arXiv:2410.21136, 2404.10304, 2509.16533 and 2607.09803 beyond their titles. The 2026 arXiv IDs (26xx.xxxxx) were confirmed on arxiv.org abstract pages, but these are recent single-version preprints that are mostly not peer-reviewed. Weight them accordingly.
