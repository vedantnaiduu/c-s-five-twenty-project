# Test-time interventions that move a small model off its default reading of a task

Setup these notes assume: qwen3.5:9b (hybrid Gated DeltaNet plus gated-attention layers), run through Ollama (no logprobs) and through MLX (mlx-lm 0.32, 4-bit; logits available, small gradient steps or LoRA possible). Tasks are HumanEval+ and MBPP+. The failure mode is that on 20 of 31 failed tasks, all 4-8 fresh samples repeat the same misreading. There are no hidden tests and only one model.

The core diagnosis these notes work from: the failure is a coverage (mode-collapse) problem, not a sampling-noise problem. A method helps only if it injects a *different interpretation* of the task, or changes the weights or logits enough that the misreading stops being the mode. Methods that reinforce the model's own consensus (majority-vote rewards, self-consistency) should hurt here, because the consensus is the misreading.

## Q1. Test-time training (TTT) on the task itself: ARC TTT, TTT for code, TTRL, FTTT

### Takeaway
TTT gives the largest gains reported for 7-8B models (ARC 18.3%→47.1% for 8B; BBH 50.5%→57.8%; TTRL with Qwen2.5-7B on MATH-500 60.5→80.5). But two of the three variants are a poor fit for our failure mode. TTRL rewards the majority answer, so it would reinforce a consistent misreading. ARC-style TTT needs several input/output examples per task. The closest fit is FTTT ("Learning to Reason from Feedback at Test-Time"): per-problem LoRA updates driven by failed attempts, tested on MBPP and HumanEval with 7-8B models. Its gain over plain best-of-N is small (about +1.5 points at budget 32).

### Cited Findings
**Akyürek et al., "The Surprising Effectiveness of Test-Time Training for Few-Shot Learning" (arXiv 2411.07279)**
- Definition: "temporarily updating model parameters during inference using a loss derived from input data." [arXiv 2411.07279](https://arxiv.org/abs/2411.07279)
- Data: leave-one-out in-context tasks built from the task's own demonstrations, with demonstration order permuted. ARC adds geometric and color augmentations, capped at 250 examples per task. [HTML](https://arxiv.org/html/2411.07279)
- LoRA for ARC: rank 128, alpha 16, lr 5e-5 (1B/3B) or 1e-4 (8B), 2 epochs, batch 1-2, one adapter per task. For BBH with Llama-3.1-8B: rank 64, 1 epoch, batch 5, 20-60 steps, 40 shuffles of the demonstrations. [HTML](https://arxiv.org/html/2411.07279)
- Results:
  - ARC, 8B model: 18.3% (fine-tuned baseline) → 47.1% with TTT; 53.0% with a BARC-based model; 61.9% when ensembled with program synthesis.
  - ARC, 1B model on an 80-task ablation subset: 5% → 29%.
  - BBH 10-shot, Llama-3.1-8B: zero-shot 40.9%, in-context learning 50.5%, direct input/output TTT 51.5%, full TTT 57.8%.
  - [HTML](https://arxiv.org/html/2411.07279)
- What matters, from the ablations:
  - Leave-one-out in-context formatting beats training on each input/output pair alone (BBH 57.8 vs 51.5).
  - Permuting the demonstrations matters (55.7 without permutation).
  - Per-task adapters beat a shared adapter on ARC, but a shared adapter helped on BBH.
  - Augmented inference with voting matters a lot on ARC.
  - Quantized LoRA cost the 1B model 29 → 26 tasks solved.
  - [HTML](https://arxiv.org/html/2411.07279)
- BBH per-task breakdown: 12 tasks improved by 2 or more points and 2 got worse. Boolean Expressions fell from 85.7 to 80.4. [HTML](https://arxiv.org/html/2411.07279)
- Compute: about 12 hours for 100 ARC tasks on one A100; about 15 minutes for all of BBH (TTT plus inference) on one A100. [HTML](https://arxiv.org/html/2411.07279)

**TTRL, "Test-Time Reinforcement Learning" (arXiv 2504.16084)**
- Reward: sample N=64 outputs and take the majority-vote answer as a pseudo-label. Each rollout gets reward 1 if its answer matches the pseudo-label, else 0. Training uses 32 of the 64 rollouts with GRPO, peak lr 5e-7, temperature 0.6-1.0, 10 episodes (MATH-500) to 80 episodes (AIME), on 8×A100 80GB. Wall-clock time is not reported. [HTML](https://arxiv.org/html/2504.16084v3)
- Results (pass@1, baseline → TTRL):

  | Model | AIME 2024 | MATH-500 | AMC | GPQA |
  |---|---|---|---|---|
  | Qwen2.5-Math-1.5B | 7.7 → 15.8 | 32.7 → 73.0 | | |
  | Qwen2.5-Math-7B | 12.9 → 40.2 | 46.7 → 83.4 | 35.6 → 68.1 | 29.1 → 27.7 (fell) |
  | Qwen2.5-7B | 7.9 → 23.3 | 60.5 → 80.5 | | |
  | LLaMA-3.1-8B-Instruct | 4.6 → 10.0 | 48.6 → 63.7 | | |
  | Qwen3-8B, non-thinking | 26.9 → 46.7 | 82.3 → 89.3 | | |

  Mistral-Nemo-Instruct's AIME score fell from 0.8 to 0. [HTML](https://arxiv.org/html/2504.16084v3)
- Limitations the authors report:
  - Gains shrink with difficulty. MATH-500 Level 1 improves by +45.4, Level 5 by only +16.8. The authors attribute this to "insufficient prior knowledge."
  - Some runs failed with persistently high entropy.
  - [HTML](https://arxiv.org/html/2504.16084v3)
- Setting: TTRL is run over a whole benchmark (transductive), not one problem at a time, and it was evaluated only on math with extractable answers. [HTML](https://arxiv.org/html/2504.16084v3)

**FTTT, "Learning to Reason from Feedback at Test-Time" (arXiv 2502.15771)**
- Method: after each failed attempt, run one LoRA update (rank 4, lr 1e-5 to 2e-5). The model learns to predict the feedback "Your answer is incorrect." given the attempt. An optional auxiliary loss distills a self-reflection written by the frozen original model. A successful attempt stops the loop. [HTML](https://arxiv.org/html/2502.15771)
- OpTune variant: a small learned optimizer (about 439K parameters) predicts weight updates from gradients for the q/v projections in the last two layers. Training it needs a training split, so it does not apply to HumanEval. [HTML](https://arxiv.org/html/2502.15771)
- Models: Llama-3.1-8B-Instruct and Mistral-7B-Instruct-v0.3. Datasets: MATH, GSM8K, MBPP, HumanEval, evaluated only on the subset of problems where greedy decoding fails. This is exactly our "first answer wrong" population. [HTML](https://arxiv.org/html/2502.15771)
- Results at budget 32, averaged over the four datasets:

  | Method | Llama-3.1-8B | Mistral-7B |
  |---|---|---|
  | Best-of-N | 0.6669 | 0.5989 |
  | FTTT | 0.6817 | 0.6037 |
  | Self-Refine | 0.4447 | 0.2620 |
  | Revision | 0.3603 | 0.1134 |
  | Self-Consistency | 0.2533 | 0.1861 |

  [HTML](https://arxiv.org/html/2502.15771)
- Llama FTTT on code: MBPP 0.5607, HumanEval 0.6852 (on greedy-failure subsets). Self-reflection did not always help: for Mistral, FTTT without self-reflection scored higher (0.6127). [HTML](https://arxiv.org/html/2502.15771)
- Cost on GSM8K with Llama at budget 32: about 3 GPU-hours for Best-of-N, about 3-4 for FTTT, and about 20 for Self-Refine. [HTML](https://arxiv.org/html/2502.15771)
- Searches did not find a paper doing Akyürek-style per-problem LoRA TTT on HumanEval docstring examples. [search](https://arxiv.org/pdf/2502.15771v1)

**MLX feasibility for qwen3.5:9b**
- Community LoRA adapters for Qwen3.5-9B have been trained with mlx-lm. One adapter card says gradient checkpointing is "required for Qwen3.5 hybrid attention on Apple Silicon at this size" and reports a divide-by-zero bug in mlx-lm 0.31.3. [HF adapter](https://huggingface.co/TylerMayfield/qwen3.5-9b-cascade-tooluse-adapter); [HF UnityEngine 9B adapter](https://huggingface.co/jokernifty/Qwen3.5-9b-UnityEngine)
- A third-party trainer notes that the Metal scan kernels for the linear-attention (Gated DeltaNet) layers do not support backpropagation, so training falls back to pure-MLX operations. [jit-lora trainer](https://huggingface.co/Ex0bit/jit-lora/blob/main/src/mlx_lora_trainer.py)
- I found no official mlx-lm documentation confirming first-class Gated DeltaNet LoRA support.

### Inferences
- **TTRL is contraindicated for our failure mode.** Its reward is agreement with the majority. When all 4-8 samples share a misreading, the pseudo-label is the misreading, and TTRL would sharpen it. TTRL's own difficulty analysis says gains collapse when prior knowledge is missing. Relative to the base model's consistent mode, TTRL is a sharpening method, not an exploration method.
- **ARC-style TTT maps onto code only where a task carries several examples.** HumanEval docstrings usually contain 1-3 `>>>` examples; MBPP+ prompts usually show 1 assert. With k examples, leave-one-out gives at most k tasks per problem, far below the 250 augmented examples Akyürek used, and code has no analogue of ARC's geometric augmentations. Expect a weak signal and overfitting risk. Training on the examples could, however, change the "reading" when the misreading contradicts a docstring example. That is exactly where it would act, and a simple check (run the docstring examples) already catches that case without any training.
- **FTTT is the closest published analogue to our loop.** Its result is sobering: about +1.5 points over best-of-N at 32 attempts on 8B models. The "this is wrong" signal mostly pushes the model away from the failed attempt without saying where to go.
- **Rough MLX cost (my estimate, unverified).** A rank-4 to rank-16 LoRA on a 4-bit 9B model, with gradient checkpointing, over a few hundred tokens of prompt plus code, likely takes seconds to tens of seconds per step on an M-series Mac. Scale: 200 tasks × a few failed attempts × 1-5 steps ≈ 1,000 steps, plus regeneration. That is plausibly a few hours, but it is the riskiest option because of the hybrid-layer backprop issues above.
- **Feasibility ratings:**
  - FTTT-style per-failure LoRA: medium (doable, small expected gain).
  - Docstring-example leave-one-out TTT: medium-low (thin data).
  - TTRL: low and contraindicated.

### Gaps
- No paper found doing per-problem TTT on HumanEval/MBPP docstring examples. Its gain is unknown.
- TTRL wall-clock time is not reported, and there are no TTRL results on code.
- FTTT's numbers are averages over greedy-failure subsets of different sizes; I did not extract per-dataset Best-of-N numbers for MBPP or HumanEval.
- No measured MLX step time for Qwen3.5-9B LoRA.

## Q2. Contrastive and anti-anchoring decoding: CFG with negative prompts, contrastive decoding, DoLa, steering away from a known-wrong output

### Takeaway
The math for "steer away from a known-wrong conditioning" exists and is cheap: negative-prompt CFG. On code, though, the evidence is weak. CFG on HumanEval gives about +1 point pass@1 at small γ, hurts at γ≥2, and lowers pass@k at high k because it reduces entropy. Contrastive decoding helps GSM8K for LLaMA (+3.6 to +8.1 points) but hurts arithmetic and factual recall, and needs a separate small "amateur" model, which our one-model constraint rules out. I found no paper that uses a previous wrong program as the negative condition for code. It is a plausible, untested experiment that is feasible in MLX.

### Cited Findings
**Sanchez et al., "Stay on topic with Classifier-Free Guidance" (arXiv 2306.17806)**
- Formulas:
  - CFG: log P̂(w|c) = log P(w) + γ·(log P(w|c) − log P(w)).
  - Negative prompt: log P̂ = log P(w|c̄) + γ·(log P(w|c) − log P(w|c̄)).
  - Each needs two forward passes per token.
  - [HTML](https://arxiv.org/html/2306.17806)
- HumanEval at temperature 0.2 (pass@1 / pass@10 / pass@100):

  | Model | γ | pass@1 | pass@10 | pass@100 |
  |---|---|---|---|---|
  | CodeGen-350M | 1.0 (baseline) | 11.0 | 17.0 | 22.0 |
  | CodeGen-350M | 1.1 | 11.8 | 18.1 | 20.1 |
  | CodeGen-350M | 2.0 | 8.6 | 14.6 | 17.6 |
  | CodeGen-2B | 1.0 (baseline) | 19.5 | 25.5 | 29.8 |
  | CodeGen-2B | 1.5 | 20.9 | 26.7 | 29.2 |
  | CodeGen-2B | 2.0 | 16.5 | 22.4 | 24.4 |

  Pass@k gains shrink, and turn negative, at high k. [HTML](https://arxiv.org/html/2306.17806)
- CFG lowers sampling entropy (about 4.7 vs 5.4), and the authors acknowledge "reduced variability." Large γ hurts both chain-of-thought (GSM8K/AQuA) and HumanEval. [HTML](https://arxiv.org/html/2306.17806)

**Contrastive decoding for reasoning, O'Brien & Lewis (arXiv 2309.09117)**
- Settings: α=0.1, β=0.5. The amateur is a 1.5B LLaMA-architecture model trained on the same data. [HTML](https://arxiv.org/html/2309.09117v2)
- GSM8K results (8-shot):

  | Expert | Without CD | With CD |
  |---|---|---|
  | LLaMA-7B | 10.7 | 14.3 |
  | LLaMA-13B | 17.4 | 22.7 |
  | LLaMA-30B | 35.3 | 43.1 |
  | LLaMA-65B | 51.0 | 56.8 |
  | LLaMA-65B, maj@20 | 68.0 | 74.0 |

  [HTML](https://arxiv.org/html/2309.09117v2)
- Where it hurts:
  - Arithmetic errors rose from 4% to 8% in the error analysis.
  - MATH: 10.6 → 10.3. The authors say CD "cannot help on tasks far beyond the expert's ability."
  - OpenBookQA: 60.0 → 57.8. TriviaQA: 72.2 → 69.9.
  - CommonsenseQA fell for the 7B model (40.0 → 37.3).
  - A 7B amateur hurts.
  - No code results are reported.
  - [HTML](https://arxiv.org/html/2309.09117v2)
- Proposed mechanism: CD reduces copying of prompt tokens during chain-of-thought and steers away from "generic/repetitive modes." [HTML](https://arxiv.org/html/2309.09117v2)

**Anti-repeat decoding, closest found**
- "Accept or Repair" (arXiv 2610.29727) uses a "memory veto" that rejects replacement answers repeating a previously drawn answer. It is a QA setting, not code. [search](https://arxiv.org/pdf/2610.29727)
- Confidence-driven contrastive decoding applies CD only at low-confidence reasoning steps. [arXiv 2602.18232](https://arxiv.org/pdf/2602.18232)
- "Contrastive Reflection Memory" retrieves reflections on past wrong answers to guide regeneration (prompt-level, not logit-level). [arXiv 2603.20441](https://arxiv.org/html/2603.20441v1)

### Inferences
- **Concrete experiment: "anti-CFG".** In MLX, run two passes per token:
  - positive context: task prompt;
  - negative context: task prompt plus "Here is an incorrect solution: <failed code>", or the failed solution's own restatement of the task.
  
  Then sample from log P(w|c) − λ·(log P(w|c̄) − log P(w|c)), with small λ (0.25-1.0), plus min-p truncation so the subtraction cannot promote garbage tokens. It needs no second model, which fits the one-model constraint.
- **Cost.** Two KV caches (or recurrent states, for the DeltaNet layers) and 2× decode time. For about 200 tasks × a few attempts × about 300 tokens, that is likely well under an hour on a Mac. mlx-lm generation accepts custom logits processors and samplers, but two parallel caches require a custom generation loop. I have not verified this against mlx-lm 0.32's API.
- **Main risk.** Code tokens are shared between right and wrong programs (`def`, `return`, names from the signature). Subtracting the wrong program's likelihood penalizes boilerplate too, which is why plain CFG at γ≥2 hurt HumanEval. Apply the penalty only at high-entropy, decision-point tokens, or only to the first lines (the approach choice), in the spirit of confidence-gated CD.
- **Expected effect.** It pushes away from the surface form of the failed code, not necessarily from the misreading. If the misreading is in the plan, a different-looking program can still encode the same wrong interpretation. Prompt-level interpretation forcing (Q4) targets the cause more directly.
- **DoLa.** Contrasting final-layer logits with early-layer logits within one model targets factuality. I did not fetch new evidence for code; based on the original paper's focus (TruthfulQA and factual QA), treat it as low relevance. Unverified in this session.
- **Feasibility ratings:**
  - Negative-prompt CFG in MLX: high (cheap), but unproven for code, so expected gain is uncertain.
  - Classic contrastive decoding: not applicable (needs an amateur model).
  - DoLa: low relevance.

### Gaps
- No published result on CFG or contrastive decoding with a failed program as the negative condition.
- I did not fetch the DoLa (arXiv 2309.03883) results.
- CodeGen-6B CFG numbers in the source table look duplicated from the 2B row, so the 6B result is unverifiable.

## Q3. Activation steering and representation engineering for alternative interpretations or correctness

### Takeaway
There is real evidence that a "code correctness" direction exists in 1.5-7B code models, and that adding it raises MBPP+ pass@1. But the gains are modest and unconditional steering also breaks correct code. A Gemma-2-2B SAE study fixed 4.04% of wrong MBPP programs while corrupting 14.66% of correct ones. Nothing I found steers toward a different *interpretation* of a task. Steering changes style, language or library, and confidence more reliably than meaning.

### Cited Findings
- **"Interpreting Code Correctness in Language Models through Activation Steering" (ICML 2026).**
  - Finds correctness mediated by a one-dimensional residual-stream subspace in Qwen2.5-Coder-1.5B and 7B-Instruct, using contrastive probing plus activation addition.
  - Forward intervention: MBPP+ pass@1 gains "up to 15.6%" (1.5B) and "11.0%" (7B). The page does not say whether these are relative or absolute.
  - Subtracting the direction degrades performance by up to 12.9% (1.5B) and 11.7% (7B).
  - Whether an intervention works depends on the direction's "geometric coherence," not just linear separability.
  - Code: github.com/MechCode1/Correct_Codegen.
  - [ICML page](https://icml.cc/virtual/2026/82743)
- **"Mechanistic Interpretability of Code Correctness in LLMs via Sparse Autoencoders" (arXiv 2510.02917).**
  - Setup: Gemma-2-2B with GemmaScope SAEs, MBPP at temperature 0.
  - Steering effect: correct-steering at α=29 fixed 4.04% of initially incorrect code but corrupted 14.66% of initially correct code. The instruction-tuned model's fix rate was 2.93%.
  - Detector: the incorrect-predicting feature reaches F1 0.821 (recall 0.985, precision 0.703).
  - The authors recommend using these features as "error alarms" and steering selectively, only when errors are predicted.
  - [HTML](https://arxiv.org/html/2510.02917)
- **Other steering work:**
  - RASTEER (arXiv 2507.00322) reports steering a narrow task (balanced parentheses) from 0% to 100% for some models, without hurting HumanEval. [search result](https://www.arxiv.org/pdf/2507.00322)
  - PaLRS (arXiv 2509.23982) extracts residual steering vectors from about 100 preference pairs and reports "consistent gains" on math and code benchmarks for small-to-medium open LLMs. The abstract gives no numbers. [arXiv 2509.23982](https://arxiv.org/abs/2509.23982)
  - Steering papers on language or library choice target style-like attributes, and warn that stronger steering degrades quality. [arXiv 2603.23629](https://arxiv.org/abs/2603.23629); [arXiv 2506.18887](https://arxiv.org/abs/2506.18887)

### Inferences
- **For our 20 "consistent misreading" tasks, a correctness direction is unlikely to change the interpretation.** It moves the model toward its own notion of correct code, and the model already believes its misreading is correct.
- **A correctness or error direction is more promising as a detector.** It could flag likely misreadings without hidden tests (recall 0.985 in the SAE study). That is closer to the Test Checker role than to generation.
- **Feasibility in MLX.**
  - Extracting a direction: run the model over a few hundred passing and failing MBPP programs, take mean-difference vectors at a mid-depth layer, and add them through a wrapped layer during generation.
  - Hybrid-architecture caveat: Qwen3.5's residual stream exists in both layer types, but nobody I found has validated steering on Gated DeltaNet models.
  - Contamination caveat: building the direction needs labeled pass/fail examples. Using HumanEval+/MBPP+ results themselves would contaminate the evaluation, so use a held-out split (e.g. MBPP train).
  - Effort: about a day of engineering; compute is small (forward passes only).
- **Feasibility rating:** medium to build, low expected gain on our failure mode, real risk of breaking correct code.

### Gaps
- The ICML 2026 paper's arXiv ID, and whether its 11.0% is absolute or relative, are unverified.
- No evidence that steering induces alternative task interpretations, as opposed to correctness or style.
- No steering results on Qwen3.5 or hybrid-attention models.

## Q4. Forced diversity: PlanSearch, intent or prefix forcing, min-p or high temperature, base-model sampling, verbalized sampling

### Takeaway
This is the best-supported family for our exact symptom. PlanSearch shows that diversity over *ideas*, not tokens, predicts search gains: MBPP+ pass@200 rises from 83.8 to 91.0 for GPT-4o-mini, and LiveCodeBench pass@200 from 60.6 to 73.0 for GPT-4o. Intent-first sampling (IFG) raises pass@5 and pass@10 at a small pass@1 cost. Base models beat instruct or RL-tuned models at large k because post-training collapses diversity. Token-level tricks (min-p, temperature) help less, because they do not change the plan.

### Cited Findings
**PlanSearch, "Planning in Natural Language Improves LLM Search for Code Generation" (arXiv 2409.03733)**
- Pipeline:
  1. Prompt for 3-6 first-order observations about the problem.
  2. Form all subsets of up to 2 observations.
  3. Derive second-order observations for each subset.
  4. Write a natural-language solution from each leaf, plus a critique "assuming the idea is wrong", which doubles the ideas.
  5. Translate each idea into pseudocode, then into Python.
  
  This yields about 300-400 programs per problem, with about 1,428 tokens per completion versus 244 for repeated sampling. [HTML](https://arxiv.org/html/2409.03733)
- Results at pass@200 (repeated sampling → IdeaSearch → PlanSearch):

  | Model | Benchmark | Repeated sampling | IdeaSearch | PlanSearch |
  |---|---|---|---|---|
  | GPT-4o-mini | MBPP+ | 83.8 | 87.3 | 91.0 |
  | GPT-4o-mini | HumanEval+ | 95.0 | 97.5 | 98.2 |
  | DeepSeek-Coder-V2 | HumanEval+ | 91.4 | 97.2 | 99.3 |
  | GPT-4o | LiveCodeBench | 60.6 | 70.4 | 73.0 |

  PlanSearch often *lowers* pass@1. Llama-3.1-8B results appear only in figures. [HTML](https://arxiv.org/html/2409.03733)
- Diversity metric: an LLM judges whether pairs of back-translated ideas are "similar," and D = 1 − similar pairs / C(n,2). D correlates strongly with relative search gain (pass@200 over pass@1) across models and methods. [HTML](https://arxiv.org/html/2409.03733)
- Base vs instruct: base models score lower at pass@1 but often match or beat instruct models at high k on HumanEval+ and MBPP+. The authors attribute this to post-training reducing diversity. [HTML](https://arxiv.org/html/2409.03733)

**Intent Factored Generation (IFG, arXiv 2506.09659)**
- Method: sample a short "intent" (a dense summary or keywords) at high temperature, then the response at low temperature, conditioned on the intent. For code, intents are written as comments before each 1-3 related lines. [HTML](https://arxiv.org/html/2506.09659)
- LiveCodeBench with Qwen2.5-Coder-32B, n=182 problems:

  | Method | pass@1 | pass@5 | pass@10 |
  |---|---|---|---|
  | IFG | 16.5% | 27.6% | 30.2% |
  | Direct | 18.7% | 25.0% | 26.4% |
  | min-p | 18.7% | 25.8% | 28.0% |

  [HTML](https://arxiv.org/html/2506.09659)
- MATH intent-style ablation (Qwen2.5, 3-14B tested; model size not stated for this table): dense-summary intents reach pass@1 70.5 and pass@4 73.5, versus a direct baseline of 60.0 and 71.3. One-word and verbose intents hurt. [HTML](https://arxiv.org/html/2506.09659)
- The authors caution that prompted IFG may be hard for very small LLMs to follow. [HTML](https://arxiv.org/html/2506.09659)

**Other sources**
- **Yue et al., "Does RL really incentivize reasoning..." (arXiv 2504.13837).** RL-tuned models beat their base models at small k, but base models win at large k across math, code and vision. RL narrows the set of solvable problems, and reasoning ability stays "bounded by the base model." [arXiv 2504.13837](https://arxiv.org/abs/2504.13837)
- **Min-p (arXiv 2407.01082, ICLR 2025 oral).** The paper claims better quality and diversity on GPQA, GSM8K and AlpacaEval creative writing for Mistral and Llama 3 models from 1B to 123B, most visibly at high temperature. In the appendix, Mistral-7B GSM8K at temperature 3.0 scores 0.4041 at min_p 0.7 and 0.3237 at min_p 0.5. [arXiv 2407.01082](https://arxiv.org/abs/2407.01082); [search snippet](https://arxiv.org/pdf/2407.01082v8)
- **Verbalized Sampling (arXiv 2510.01171).** Ask the model to list several candidate responses with probabilities. The authors attribute mode collapse to "typicality bias" in preference data. Diversity rises 1.6-2.1× in creative writing. No code or reasoning accuracy results. [arXiv 2510.01171](https://arxiv.org/abs/2510.01171)

### Inferences
- **Direct prescription for the 20 consistent-misreading tasks: force the interpretation, not the tokens.**
  1. Ask the model (one call) to list 3-5 *distinct possible readings* of the spec. Verbalized-sampling style works here: "list interpretations and how likely each is."
  2. Or ask it to list PlanSearch-style observations or edge cases.
  3. Generate one solution per reading at low temperature, IFG style.
  4. Use the docstring examples and the Test Checker to pick among them.
  
  This needs no logits and runs on Ollama. The cost is about (1 + k) calls per task. For 200 tasks with k=5, that is about 1,200 calls, which fits within hours.
- **Prefix forcing.** Seed each solution with a different restatement of the task (e.g. `# Interpretation: ...` as the first line, or a different first line of code). This is IFG with the intent chosen by us or by the model, and it is the cheapest lever on Ollama (the prompt or prefill carries it).
- **Base-model sampling.** It fits the evidence, but it needs a Qwen3.5-9B base checkpoint, which may not count under "one model only." Check with the team.
- **Temperature or min-p alone.** Likely insufficient. If 4-8 samples agree on the misreading, the misreading carries most of the probability mass at the plan level. Temperature mostly perturbs surface tokens, and IFG found min-p below intent-first sampling at pass@5 and pass@10.
- **Caveat: interpretation forcing lowers pass@1 (PlanSearch and IFG both report this).** It should be applied only after a detected failure, which matches our setup, with selection done by visible examples or the Test Checker.
- **Feasibility ratings:**
  - Interpretation or plan forcing (Ollama): high, strongest evidence.
  - Prefix forcing: high.
  - Min-p or high temperature: high but low expected gain.
  - Base-model sampling: depends on the team's rules.

### Gaps
- No PlanSearch or IFG numbers for 7-9B instruct models on HumanEval+ or MBPP+ (the Llama-3.1-8B results are figure-only).
- I did not extract the exact IFG temperatures.
- The min-p main-text GSM8K temperature sweep was not obtained.

## Q5. Self-play or self-generated curricula at test time

### Takeaway
The test-time self-training evidence I found (TTRL, FTTT) amounts to self-generated curricula built from the model's own outputs. In TTRL, gains shrink as problems get harder and depend on the majority already being right often enough. In FTTT, the gain over best-of-N is only marginal. I found no strong 2024-2026 evidence that test-time self-play lets a 7-9B model escape a *consistent* misreading of one specific task.

### Cited Findings
- TTRL's level-wise analysis: +45.4 points on MATH-500 Level 1 versus +16.8 on Level 5 for Qwen2.5-Math-1.5B. The authors blame "insufficient prior knowledge" and the lack of curriculum or data filtering. [HTML](https://arxiv.org/html/2504.16084v3)
- TTRL "consistently surpasses the initial model's maj@n upper limit" over a benchmark: it learns across problems, not by fixing one consistently wrong problem. [arXiv 2504.16084](https://arxiv.org/abs/2504.16084)
- FTTT adds about +1.5 points (Llama-3.1-8B) or about +0.5 (Mistral-7B) over Best-of-N at budget 32 on greedy-failure subsets. [HTML](https://arxiv.org/html/2502.15771)
- The RL-boundary result (Yue et al.) implies that self-reinforcement narrows coverage rather than widening it. [arXiv 2504.13837](https://arxiv.org/abs/2504.13837)

### Inferences
- **Self-generated test curricula.** The model writes extra input/output examples from its reading of the docstring and trains or filters on them. These inherit the misreading. Without an independent signal (docstring examples, or a Test Checker that reads the spec separately), self-play cannot detect a consistent misreading.
- **The one independent signal we have is the docstring or visible examples.** Methods that make the model *check its reading against those examples* (interpretation enumeration plus example execution) are the realistic way out. Weight updates or self-play are not.
- **Feasibility rating:** low value for our failure mode, medium-to-high compute cost.

### Gaps
- No 2024-2026 paper found on per-task test-time self-play for code with 7-9B models.
- Did not search the AlphaCodium / CodeT-style self-generated tests literature in depth in this session; it was out of scope.

## Summary ranking for our setup

The ranking is my synthesis of the evidence above.

1. **Interpretation or plan forcing (PlanSearch, IFG, verbalized readings, prefix forcing)**
   - Evidence: strongest; idea diversity predicts search gains.
   - Our setup: works on Ollama. Cost about 5-6 calls per failed task, so hours for 200 tasks. Expected gain highest.
2. **Negative-prompt CFG ("anti-CFG") against the failed solution, in MLX**
   - Evidence: none for code with this negative condition. Plain CFG gives about +1 pass@1 on HumanEval at small γ and hurts at γ≥2.
   - Our setup: cheap at 2× decode, but untested. Gate it to the first lines or high-entropy tokens.
3. **FTTT-style per-failure LoRA in MLX**
   - Evidence: published on MBPP and HumanEval with 8B models, but only about +1.5 points over best-of-N.
   - Our setup: hybrid-layer backprop is fiddly in mlx-lm.
4. **Correctness-direction steering**
   - Evidence: real but modest, and it corrupts correct code (4.04% fixed vs 14.66% broken in one study).
   - Our setup: better used as a detector.
5. **TTRL and majority-vote self-training**
   - Evidence: strong on math benchmarks, but the reward is majority agreement.
   - Our setup: would reinforce the consistent misreading. Do not use.
6. **Contrastive decoding (amateur model), DoLa**
   - Contrastive decoding is ruled out by the one-model constraint. DoLa targets factuality and is low relevance.
