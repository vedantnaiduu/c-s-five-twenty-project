# Semantic (interpretation-level) diversity for a single small code LLM (7-9B, no fine-tuning)

Setup assumed throughout: one model (qwen3.5:9b, no thinking), HumanEval+/MBPP+-style tasks. After a failed first answer, 4-8 fresh T=0.8 samples repeat the same misreading on 20/31 tasks. The goal is at least one correct candidate. Tags used below: **[9B-OK]** means usable prompt-only with one 9B model. **[BIG-ONLY]** means evidence comes only from large/API models. **[NEEDS-TRAINING]** means it needs fine-tuning or RL.

## Q1. Which methods change the model's interpretation of the spec, not just the surface code? Procedures, sizes, gains, cost, failure modes

### Takeaway
PlanSearch has the strongest published evidence that diversity at the idea/plan level converts into pass@k gains on HumanEval+/MBPP+. Search over natural-language observations beats both plain repeated sampling and IdeaSearch. But its main results are on large models and it needs hundreds of samples per problem. ClarifyGPT has the most directly "interpretation"-shaped mechanism: sample, cluster by output on generated inputs, then ask about the disagreement. Its key step, however, is answering the clarifying question with ground-truth tests or a human, which we don't have. Prompt-only "enumerate interpretations" works poorly for 4-8B models: full coverage of the gold interpretations is about 2-4% on Ambrosia without training.

### Cited Findings

**PlanSearch (Wang et al., arXiv 2409.03733)** [mechanism 9B-OK; numbers BIG-ONLY]
- Procedure:
  1. Prompt for first-order "observations" (hints) about the problem. There are n1 ≈ 3-6 of them.
  2. Form all subsets of size ≤ 2, which gives 1 + n1 + C(n1,2) combinations.
  3. For each subset, prompt for second-order observations. Depth is L = 2.
  4. For each leaf, write a natural-language solution.
  5. Then "assume the idea is wrong" and ask the model to critique it and produce a revised idea. This doubles the number of ideas.
  6. Translate each idea to pseudocode, then to Python. This yields about 300-400 programs per problem. — [PlanSearch](https://arxiv.org/html/2409.03733)
- Pass@200 for repeated sampling (RS) vs IdeaSearch (IS) vs PlanSearch (PS):
  - HumanEval+, DeepSeek-Coder-V2: 91.4 / 97.2 / 99.3 (pass@1 82.8).
  - MBPP+, DeepSeek-Coder-V2: 81.9 / 89.1 / 92.6.
  - MBPP+, GPT-4o-mini: 83.8 / 87.3 / 91.0.
  - HumanEval+, Claude-3.5-Sonnet: 88.9 / 95.6 / 98.5.
  - LiveCodeBench, Claude-3.5-Sonnet: 55.6 / 70.2 / 77.0.
  - Source: [PlanSearch Table 1](https://arxiv.org/html/2409.03733)
- IdeaSearch is the cheap variant: generate one NL idea, then code from it. It already captures most of the gain over RS on HumanEval+/MBPP+. For example, DeepSeek-Coder-V2 on HumanEval+ goes from 91.4 (RS) to 97.2 (IS) to 99.3 (PS). — [PlanSearch](https://arxiv.org/html/2409.03733)
- Costs and failure modes:
  - It "often hurts pass@1".
  - It does not beat RS significantly until k ≥ 4.
  - Tokens per completion average about 1,428 vs about 244 for RS. The authors recommend it when willing to spend ≥10,000 tokens/problem.
  - Samples are not independent, so the pass@k estimator may be biased.
  - Source: [PlanSearch](https://arxiv.org/html/2409.03733)
- Diversity metric: codes are back-translated to NL, and an LLM judge rates pairs as same/different idea. Diversity "is highly predictive" of the pass@1→pass@200 gain. Token entropy alone was insufficient. — [PlanSearch](https://arxiv.org/html/2409.03733)
- Small models: Llama-3.1-8B (base and instruct) and DeepSeek-Coder-V2-Lite appear only in appendix figures (Figs 31-36). No numeric values are in the text, and the text makes no claim that PlanSearch helps 8B models. — [PlanSearch appendix](https://arxiv.org/html/2409.03733)

**ClarifyGPT (Mu et al., arXiv 2310.10996)** [detection 9B-OK; resolution needs an oracle]
- Procedure:
  1. The LLM generates seed test inputs, which are expanded by type-aware mutation.
  2. Sample n solutions at T=0.8 and run them all on the inputs.
  3. If outputs are identical, the requirement is labeled "unambiguous". Otherwise, cluster by output and pick one representative per cluster.
  4. CoT prompt: compare the inconsistent solutions, explain why the spec is ambiguous, and generate clarifying questions.
  5. Answers come from a human or from a simulator *given the ground-truth tests*.
  6. Append the Q/A pairs to the docstring and regenerate at T=0.
  - Source: [ClarifyGPT](https://arxiv.org/html/2310.10996v1)
- Pass@1 for GPT-4, Default → ClarifyGPT (simulated):
  - HumanEval: 78.86 → 87.80
  - MBPP-sanitized: 70.96 → 78.69
  - Average over 4 benchmarks: 68.02 → 75.75
- Pass@1 for ChatGPT: average 58.55 → 67.22. CoT alone gives only 61.21 (ChatGPT) and 69.78 (GPT-4). — [ClarifyGPT Table 3](https://arxiv.org/html/2310.10996v1)
- With human answers, GPT-4 MBPP-sanitized goes 70.96 → 80.80. 140/427 (32.8%) of MBPP-sanitized problems were flagged ambiguous, with 2.85 questions each. — [ClarifyGPT Table 2](https://arxiv.org/html/2310.10996v1)
- Limitations:
  - Requires an instruction-following model.
  - The output-consistency check needs testable outputs.
  - Simulated answers do worse than human ones.
  - Only GPT-3.5/4 were tested.
  - Source: [ClarifyGPT](https://arxiv.org/html/2310.10996v1)

**Enumerate interpretations in one response (IntentRL, arXiv 2511.10453)** [prompt-only on small models: weak; trained: NEEDS-TRAINING]
- The model outputs multiple interpretation→answer pairs sequentially in a single response, each conditioned on the earlier ones. — [Reasoning about Intent](https://arxiv.org/html/2511.10453v2)
- Prompt-only baselines on Ambrosia (ambiguous subset):

  | Model | Recall | Precision | Full coverage |
  |---|---|---|---|
  | Qwen3-4B-Instruct | 22.5 | 30.8 | 3.8 |
  | Llama3.1-8B | 17.4 | 16.4 | 2.3 |
  | Gemma3-4B | 21.8 | 26.0 | 2.3 |

  — [same](https://arxiv.org/html/2511.10453v2)
- After RL training, full coverage on Ambrosia rises to 74.1 (Qwen3-4B) and 71.8 (Llama3.1-8B). The paper reports that independently sampling up to 10 answers gave no advantage over sequential enumeration. It has no code-generation experiments (text-to-SQL only). — [same](https://arxiv.org/html/2511.10453v2)

**Ambiguity in code specs (Orchid, arXiv 2604.21505)** [BIG-ONLY, diagnostic]
- Ambiguous variants of HumanEval+/BigCodeBench lower Pass@1 by 7.22 points on average, with a maximum of 32.35.
- The rate of disagreement between samples of the same model rises, e.g. GPT-4 on HumanEval goes from 14.09% to 28.29%.
- Models detect ambiguity with high recall but about 50% precision, and localize it in ≤23% of cases.
- No mitigation was tested. Models were ≥32B.
- Source: [Clarity Is Not Assumed](https://arxiv.org/html/2604.21505v3)
- Related: code LLMs including Qwen-2.5 generally fail to flag ambiguous, contradictory or incomplete HumanEval/MBPP descriptions and just write code. — [When Prompts Go Wrong, 2507.20439](https://arxiv.org/pdf/2507.20439)
- Related: a code-LLM candidate plus test inputs that separate interpretations is used to ask a human to pick the intended reading. — [Ambiguity Resolution with Human Feedback, 2508.14114](https://arxiv.org/pdf/2508.14114)

**Back-translation, code → spec (CodeRSA, arXiv 2502.15835; Coder-Reviewer)** [9B-OK as a selector only]
- Procedure:
  1. Sample 10 programs at T=1.2.
  2. The same model writes an "induced instruction" for each program.
  3. Score candidates by how distinctively the original instruction supports them compared with the rivals' induced instructions, plus the average likelihood under all induced instructions.
  - Source: [CodeRSA](https://arxiv.org/html/2502.15835)
- Results, Coder-Reviewer → CodeRSA:
  - HumanEval+, Qwen2.5-7B: 52.0 → 59.9
  - MBPP+, Qwen2.5-7B: 73.8 → 76.5
  - HumanEval+, Llama-3-8B: 44.5 → 47.8
  - CodeRSA beats Coder-Reviewer in 12/12 settings.
  - Source: [CodeRSA Table 1](https://arxiv.org/html/2502.15835)
- It is a reranker, so it cannot help when no correct candidate is in the pool (the paper does not test that case). — [CodeRSA](https://arxiv.org/html/2502.15835)

**Brainstorm (arXiv 2305.10679)** [BIG-ONLY]
- The model generates and selects diverse "thoughts" (algorithm blueprints) before coding. The abstract reports a ">50% increase in pass@k" for ChatGPT on CodeContests. Only the abstract was read. — [Brainstorm](https://arxiv.org/abs/2305.10679)

**Paraphrase / persona / system-prompt diversity (NoveltyBench, arXiv 2504.05228)** [9B-tested, open-ended tasks, not code]
- Of four strategies (resampling at T=1, prompt paraphrasing, a "unique answers" system prompt, in-context regeneration), "Paraphrasing and system prompting are only marginally effective". "In-context regeneration is the most successful approach." — [NoveltyBench](https://arxiv.org/html/2504.05228)

### Inferences
- For our failure mode (a consistent misreading), PlanSearch's useful ingredient is the *observation/idea layer plus the "assume the idea is wrong" critique*, not the full 300-program tree. IdeaSearch-style "NL plan first, then code" alone gave most of the HumanEval+/MBPP+ gain on large models. A cheap adaptation is: n1 = 3-5 observations, then about 6-10 plans, then code. That is within reach for 9B, but no paper shows it working at 9B.
- ClarifyGPT's detection step maps onto our situation, but in reverse. Once some samples disagree in output on generated inputs, the disagreement *is* the interpretation diversity we want. When all 8 samples agree (our 20/31 tasks), ClarifyGPT would label the task "unambiguous" and do nothing. So detection by output clustering cannot create the missing mode.
- Prompt-only "list 3 readings" for small models is likely to produce readings that mostly restate the dominant one. The 2-4% full-coverage figures at 4-8B support this, as does our own restate-prompt result (4/14 vs 6/14).
- Back-translation helps *select*, not *generate*. However, a back-translated description compared with the original spec can serve as a signal that the code's reading differs from the docstring. That signal could trigger an interpretation-diverse regeneration.

### Gaps
- I could not find numeric PlanSearch/IdeaSearch results for ≤9B models. The Llama-3.1-8B appendix figures exist, but their values are not in the text.
- I found no paper evaluating "list N possible readings, then implement each" on HumanEval+/MBPP+ with 7-9B models.
- I found no study of "solve from the docstring examples first" as a diversity method. Only the Brainstorm full text and the AlphaCodium-style public-test reflection might cover it, and neither was read in full.
- ClarifyGPT's n (number of samples) and number of generated inputs are not stated in the paper.

## Q2. Does conditioning on a known-wrong answer (as a negative) push the model away from the wrong mode, or anchor it further?

### Takeaway
The evidence is split by what is shown and how. For small code models, showing the previous failed program anchors heavily. The model reproduces near-identical programs in 33-68% of retries vs 2-14% for blind resampling. Below 7B, this makes repair worse than fresh sampling; at 7B they tie. Self-reflection is the only feedback form that measurably weakened anchoring. In open-ended (non-code) tasks, an explicit "give an answer different from these previous ones" (in-context regeneration) is the most effective diversity strategy. No code study tested an explicit "do NOT interpret it as X" instruction.

### Cited Findings
- **"Try Again, Don't Look Back" (arXiv 2607.26117)**, MBPP+, models at 1.5B, 3B and 7B, two families, plus a replication:
  - Near-identical reproductions: 33-68% of retries when the previous attempt is shown, vs 2-14% with blind resampling.
  - At 1.5B, conditioning on the model's own failed attempt cost 6.1 points (p=0.006).
  - At 7B, blind resampling statistically tied the best condition while using 2.5-5.5x fewer tokens.
  - Execution feedback added nothing over a content-free placebo failure notice.
  - Reflection "was the only condition that measurably weakened the anchoring effect".
  - Only the abstract was read. This is a recent preprint, not yet peer-reviewed.
  - Source: [Try Again, Don't Look Back](https://arxiv.org/abs/2607.26117)
- **Is Self-Repair a Silver Bullet? (arXiv 2306.09896)**, CodeLlama-13B-instruct, GPT-3.5, GPT-4 at T=0.8:
  - At equal budget, self-repair gains are "often modest… sometimes not present at all".
  - The key factor is "the diversity of the base samples that are generated up-front".
  - GPT-4 APPS: 10 initial samples × 1 repair reached about 1.05× pass@20, while 2 initial × 10 repairs reached about 0.97× pass@22.
  - Feedback quality is the bottleneck. Human feedback raised GPT-4 repair success from 33.3% to 52.6%. GPT-4's self-feedback was inaccurate in 32/80 cases vs 7/80 for humans.
  - Source: [Olausson et al.](https://arxiv.org/html/2306.09896)
- **Degeneration-of-Thought (arXiv 2305.19118):** once an LLM is confident, it "is unable to generate novel thoughts later through reflection" even when its initial stance is wrong. The proposed remedy is multi-agent "tit-for-tat" debate. Only the abstract was read, and it gives no numbers. — [Liang et al.](https://arxiv.org/abs/2305.19118)
- **NoveltyBench (arXiv 2504.05228):** "in-context regeneration" keeps previous answers in context and asks for a different one. It is the most effective of the four strategies at raising distinctness, with no utility loss reported. This was for open-ended generation, not correctness-gated code. — [NoveltyBench](https://arxiv.org/html/2504.05228)
- **G2 (arXiv 2511.00432)** uses a guide prompt that shows previous outputs and asks for "different methods or concepts" from all of them. Seen only via search snippet. — [G2](https://arxiv.org/pdf/2511.00432)
- **PlanSearch** explicitly uses "suppose the idea is wrong, give criticisms" to create a new idea branch, and counts it as a diversity source. — [PlanSearch](https://arxiv.org/html/2409.03733)

### Inferences
- Showing the wrong *code* is the worst option for a 9B model, because it anchors. Showing a *natural-language description of the wrong reading*, plus an instruction to propose a different reading, is closer to the forms that work: in-context regeneration, reflection, and PlanSearch's "assume wrong" step.
- Recommended form: (a) back-translate the failed code into a one-line "this code interprets the task as X"; (b) prompt for "a different reading of the spec that is consistent with the docstring examples"; (c) generate code from that reading in a fresh context that does not contain the failed code. This is an inference, not a tested recipe.
- Our "restate the task" prompt is essentially a self-reflection without a contrast target. Degeneration-of-Thought suggests it will re-derive the same confident reading, which matches our observation of 4/14 vs 6/14.

### Gaps
- I found no code-generation study testing an explicit negative instruction ("do NOT interpret it as X") on 7-9B models. Whether it causes the "pink elephant" priming effect or pushes away is untested for code.
- The full text of 2607.26117 was not read; per-condition accuracies at 7B and the exact reflection effect size are unknown.

## Q3. Mode collapse and correlated errors in instruction-tuned models, and how to undo them at inference time

### Takeaway
Several converging findings show that instruct/RL tuning narrows the output distribution:
- Base models match or exceed instruct models at high k on HumanEval+/MBPP+ (PlanSearch appendix).
- RLVR raises pass@1 but lowers pass@k at large k, and RL outputs lie inside the base model's high-likelihood region.
- Chat templates themselves cause "diversity collapse" in 7-8B instruct models that higher temperature does not fix.

The cheapest inference-time levers that a single 9B instruct model supports are: (1) drop the chat template / structured format ("simple steer"); (2) verbalized sampling ("give N different answers"), though its gains shrink for smaller models; (3) sequential in-context generation conditioned on earlier distinct answers. Base-model sampling is the strongest lever, but it violates the "one model" constraint unless the base checkpoint counts as the same model.

### Cited Findings
- **Base vs instruct (PlanSearch Appendix I/J):**
  - Base models "frequently match or even exceed" instruct models at high k. This holds "across all models for HumanEval+ and MBPP+".
  - With public-test filtering, base models "almost always exceed the pass@1 of their instruct" variants.
  - The authors attribute this to greater diversity and call for post-training changes.
  - Source: [PlanSearch](https://arxiv.org/html/2409.03733)
- **RLVR narrows coverage (Yue et al., arXiv 2504.13837):**
  - RL models win at small k, but base models "consistently catch up to and eventually surpass" them as k grows.
  - Omni-MATH-Train: pass@1 9.9 → 42.5 while pass@256 falls 67.2 → 64.3.
  - AIME24 at k=1024: 13.3% of problems are solved only by the base model vs 0.0% only by the RL model.
  - RL outputs have low perplexity under the base model ("sharpening, not expanding").
  - Code: CodeR1-Zero-Qwen2.5-7B on LiveCodeBench/HumanEval+/MBPP+ shows "highly consistent" trends.
  - Lower entropy "alone does not fully account" for the narrowing.
  - Source: [Yue et al.](https://arxiv.org/html/2504.13837)
- **Format-induced diversity collapse (arXiv 2505.18949)**, tested on Llama-3-8B-Instruct, Qwen2.5-7B-Instruct, Mistral-7B-Instruct, Tulu-3-8B and Phi-3.5:
  - Semantic diversity, full chat template vs "simple steer" (no template): Llama-3-8B-Instruct ROCStory 0.1922 vs 0.3845; Qwen2.5-7B-Instruct ELI5 0.1178 vs 0.2357.
  - Higher temperature raises diversity, but gains under templates are "muted", and collapse persists at high T.
  - "Be creative" instructions inside the template fall short of removing the template. The paper concludes that "fully removing template structure is the most effective strategy."
  - Table 4 reports HumanEval 0.1646 (template) vs 0.3048 (simple steer). It was unclear from the fetch whether this row is accuracy or diversity, so verify before citing.
  - Source: [The Price of Format](https://arxiv.org/html/2505.18949)
- **Typicality bias and Verbalized Sampling (arXiv 2510.01171):**
  - Mode collapse is traced to annotators preferring typical text. The Bradley-Terry typicality weight is α̂ = 0.57-0.65, p < 1e-14.
  - VS prompt: "Generate N responses with their corresponding probabilities", optionally "with probabilities below {threshold}" to reach tails.
  - Creative-writing diversity rises 1.6-2.1×, and VS recovers 66.8% of base-model diversity.
  - VS "is orthogonal to" temperature, top-p and min-p, and can be combined with them.
  - **Larger models benefit more.** Gains for GPT-4.1 and Gemini-2.5-Pro are "1.5 to 2 times greater" than for the mini/flash models, and quality drops less for large models.
  - No 7-8B VS prompting results and no code results.
  - Source: [Verbalized Sampling](https://arxiv.org/html/2510.01171)
- **Smaller models are *more* diverse at baseline on open-ended prompts (NoveltyBench, distinct generations out of 10 at T=1):**
  - Gemma-2-2b 5.66 vs Gemma-2-27b 3.03.
  - Llama-3.1-8B 5.24 vs Llama-3.3-70B 2.49.
  - Source: [NoveltyBench Table 1](https://arxiv.org/html/2504.05228)
- **Instruction-level diversity matters more than repair at a fixed budget** (initial-sample diversity is the key factor). — [Olausson et al.](https://arxiv.org/html/2306.09896)

### Inferences
- Our 20/31 "all samples share one misreading" result is consistent with collapse driven by template, tuning and typicality. Raising T from 0.8 is unlikely to fix it: Price of Format found collapse persists at high T, and Yue et al. found entropy alone does not explain the narrowing.
- Concrete 9B-OK levers, in order of evidence strength for our case:
  1. Generate a set of different NL readings/plans *sequentially in one context* ("give 4 different readings, each must differ from the previous"), then code each in a fresh context. This combines NoveltyBench in-context regeneration, VS and IdeaSearch.
  2. Query without the chat template, as raw completion of a "def f(...): docstring" prefix through Ollama's raw mode. This is the closest inference-time proxy to base-model sampling.
  3. Use the PlanSearch "assume this idea is wrong → critique → new idea" step on the NL reading, not on the code.
- Verbalized sampling should be used cautiously at 9B. The paper reports smaller gains for smaller models and gives no evidence below about 70B for its prompting results.

### Gaps
- No primary min-p paper (arXiv 2407.01082) was read here. Its effect on *semantic* code diversity at 7-9B is unverified in these notes.
- I found no study measuring "raw/no-template completion" pass@k on HumanEval+/MBPP+ for Qwen 7-9B instruct models specifically.
- Whether Qwen3.5-9B's base checkpoint could count as "the same model" is a project-policy question, not a literature one.

## Q4. Bottom line for a single 9B model, no fine-tuning, no hidden tests

### Takeaway
No published method was shown at 7-9B to reliably create a correct interpretation that the model never samples. The best-supported prompt-only recipe pieces are: plan/observation-level search (PlanSearch/IdeaSearch), sequential "different from previous" generation of readings, fresh contexts that do not contain the failed code (to avoid anchoring), and removing the chat template. Expect pass@1 to drop and cost to rise by about 5-6× tokens per candidate (PlanSearch: ~1,428 vs ~244 tokens per completion).

### Cited Findings
- PlanSearch does not beat repeated sampling until k ≥ 4, hurts pass@1, and uses about 5.9× the tokens per completion. — [PlanSearch](https://arxiv.org/html/2409.03733)
- Self-repair conditioned on failed code anchors in small models. At 7B it ties blind resampling at 2.5-5.5× the token cost. — [2607.26117](https://arxiv.org/abs/2607.26117)
- Prompt-only interpretation enumeration at 4-8B reaches only 2.3-3.8% full coverage on Ambrosia. Training lifts it to about 72-74%. — [2511.10453](https://arxiv.org/html/2511.10453v2)
- Removing the chat template roughly doubles semantic diversity for Qwen2.5-7B-Instruct and Llama-3-8B-Instruct on open-ended tasks. — [2505.18949](https://arxiv.org/html/2505.18949)
- ClarifyGPT-style output clustering only finds ambiguity that already shows up as disagreement between samples. It needs an oracle to resolve it. — [ClarifyGPT](https://arxiv.org/html/2310.10996v1)

### Inferences
- Suggested experiment, cheap and testable on our 31 tasks:
  1. Back-translate the failed code into "Reading A: …".
  2. In a fresh, template-free context, ask for 3 alternative readings that are each consistent with the docstring examples and each differ from A and from each other, generated sequentially.
  3. Write a short plan per reading.
  4. Implement each plan in a separate fresh context.
  - Measure correct-candidate coverage against the plain (6/14) and restate (4/14) arms. The union result (8/14) suggests that different prompts reach different modes, which supports prompt-format diversity as a lever.
- If coverage stays flat, the likely conclusion is that the misreading reflects a knowledge/prior limit of the 9B model, not a sampling problem. The literature (Yue et al.; VS gains shrinking with size) suggests that inference-time tricks recover only modes the model already gives non-trivial probability to.

### Gaps
- None of the read papers reports coverage of "wrong-first-answer" subsets specifically. All gains are reported as aggregate pass@k, so effect sizes on our hard 20/31 subset cannot be predicted from the literature.
