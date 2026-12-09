# Selecting the correct program among candidates without ground-truth tests (small local model)

Written Dec 8, 2026. Scope: one `qwen3.5:9b` model on Ollama plays every role, there is no fine-tuning, and a few hundred extra calls are allowed per experiment (about 5 to 10 per task on 40 tasks). The pool is the first answer c0 plus 4 to 8 blind resamples. In the pilot, 7 of 16 wrong-c0 tasks had a correct resample that we could not identify.

Verification tags:
- **[V-abs]**: I opened the arXiv abstract or HTML page this session.
- **[V-search]**: the ID, title and claim were confirmed by search results pointing at arxiv.org, but I did not open the page.
- **[mem]**: from memory and not re-checked; treat details as UNVERIFIED.

## 0. Facts checked on this machine tonight (they change what is feasible)

- Ollama is version 0.40.16, and `qwen3.5:9b` is installed. The machine has 64 GB of RAM.
- **Ollama returns logprobs for generated tokens.** `/api/generate` with `"logprobs": true, "top_logprobs": k` returns a per-token `logprob` and the top-k alternatives (tested).
  - This gives two free signals. One is the confidence of each candidate program, if logprobs are turned on when it is sampled. The other is a graded score for a forced-choice question: set `num_predict` to 1 and read P("A") against P("B"), or P("Yes"). That is much cheaper than a 13 s generation.
- **Ollama does NOT return prompt-token logprobs.** On `/v1/completions`, `echo: true` gave no logprobs. A request with `num_predict: 0` hung and I killed it.
  - So the Reviewer term of Coder-Reviewer, log p(spec | code), cannot be computed in Ollama.
  - It can be computed with the same weights outside Ollama. Options are `mlx-lm` with `mlx-community/Qwen3.5-9B-MLX-4bit` (about 5.6 GB; the card says it was converted with mlx-vlm, so loading it in mlx-lm is UNVERIFIED), or HF `transformers` on MPS in bf16 (about 18 GB). Each is one forward pass per candidate.
  - Neither `mlx_lm` nor `llama_cpp` is installed right now.
- `lab/data.py`: HumanEval prompts include docstring examples. The MBPP prompts come from Reflexion's `mbpp-py` (MultiPL-E style) and contain no test or example. This matches the brief.

## 1. Two papers that set expectations

- **Iscan 2026, "Selection Without Signal, Recovery Through Expression"**, arXiv:2606.16999 [V-abs]. https://arxiv.org/abs/2606.16999
  - On models of 1.5B or less, none of 26 post-hoc select/verify/repair operators beat matched-compute Best-of-N on HumanEval+/MBPP+.
  - It names a "near-empty consensus trap": candidates that pass visible tests but fail hidden ones rarely sit next to a correct alternative.
  - The only gain came from better code extraction (+12 tasks on DeepSeek-Coder-1.3B).
  - It also gives a statistical floor: a do-no-harm bound needs n of at least 45 with zero observed harm.
  - **Implication:** the 7 recoverable tasks are a small target, so audit extraction first.
- **He et al. 2026, "Verification Trap"**, arXiv:2610.05170 [V-abs], EMNLP 2026. https://arxiv.org/abs/2610.05170
  - When the generator and verifier share a false premise (our "shared misreading"), the verifier's tests inherit the blind spot. Selection then picks a wrong candidate even when a correct one is in the pool.
  - Running more of the same coupled system recovers little. Premise-agnostic, **decoupled evidence** recovers much of the headroom.
  - A predictor that uses only verifier-visible features reaches 0.846 AUROC at flagging these failures.
  - **Implication:** prefer signals that do not pass through the model's reading of the spec: verbatim spec examples, the likelihood of the spec text, and text-to-text comparison. Avoid more tests or votes from the same reading.
- Related: Shu 2026, arXiv:2609.26144 [V-abs]. Swapping a same-source verifier verdict into a k=7 self-consistency vote *hurt* on code (an exploratory -24.5 pp on pivotal rows). Verdicts from the same model as the voters are dangerous.

## 2. Catalogue of methods

Columns: what it is; the model sizes tested; the reported gain; the cost; whether it runs locally with one 9B model on Ollama (L = yes, L* = yes with the same weights outside Ollama, X = needs training or a second model).

### A. Execution reasoning / output prediction as the oracle

| Method | Mechanism | Sizes | Reported gain | Cost | Local? | ID |
|---|---|---|---|---|---|---|
| **CRUXEval** (Gu et al. 2024) | Benchmark for output prediction (given code and input, predict the output) and for input prediction | 20 models; CodeLlama-34B gets 46% on output prediction, GPT-4+CoT 81% | Benchmark, not a selector. Even strong models mis-simulate often | n/a | n/a | 2401.03065 [V-abs] https://arxiv.org/abs/2401.03065 |
| **Self-Execution Simulation** (Maimon et al. 2026) | Train the model (SFT + RL) to predict outputs step by step. At inference, predict each of 20 candidates' outputs on the 1-4 *public* examples and submit the one predicted to pass the most | Qwen2.5 3B/7B, CWM; Qwen3-4B/32B as generators | about +2 to 8 points best@k over standard solving; a "relatively small" gap to real execution | 20 candidates × #examples predictions | **X** for the trained version. For *untrained* Qwen3-32B/CWM the scaffold gave no gain or a loss (DMC pass@1 -10.6): the model "struggles to correctly predict the output, and ignores the feedback" | 2604.03253 [V-abs/html] https://arxiv.org/abs/2604.03253 |
| **Coherency of execution reasoning** (CES) | Measures whether simulated traces are coherent | various | HumanEval: 81% of simulations coherent, only 47% of those give the right output | n/a | n/a | 2510.15079 [V-search] https://arxiv.org/abs/2510.15079 |
| **DuET** | Real execution plus LLM-simulated pseudocode execution, used to predict test outputs | n/a | Real execution beats LLM execution 75.5 vs 72.2 | n/a | partial | 2604.11514 [V-search] https://arxiv.org/abs/2604.11514 |

**Takeaway:** letting an untrained 9B model predict outputs *from code* is weak, and it inherits the code's reading. The useful variant here is the reverse question, shown *no code*: "Given the spec and this input, which of these observed outputs is required?" That is a forced choice among real execution results, scored by logprob (top-6 method #3).

### B. Adaptive input synthesis plus pairwise adjudication

| Method | Mechanism | Sizes | Gain | Cost | Local? | ID |
|---|---|---|---|---|---|---|
| **S\*** (Li et al. 2025, Findings EMNLP) | Parallel samples plus iterative debugging on public tests. Selection: for a pair of candidates the LLM writes inputs that separate them, both run, and the LLM sees the real outputs and picks the winner | 12 models incl. Qwen2.5 0.5B to 32B; "a 3B model beats GPT-4o-mini" | Large gains on LiveCodeBench; per-size numbers not re-read | about 1 to 2 calls per pair; a tournament over N candidates is O(N) | **L** | 2502.14382 [V-search] https://arxiv.org/abs/2502.14382 |
| **Knockout tournament** (Chen et al. 2024, "Provable Scaling Laws for the Test-Time Compute") | Pairwise LLM comparisons, K repeats each, single elimination. Failure probability falls exponentially if the judge beats chance on correct-vs-wrong pairs | Llama3.1, Qwen2.5, GPT-4o, QwQ-32B; math and QA, not code | Provable decay; empirical gains | N·K calls | **L** | 2411.19477 [V-search] https://arxiv.org/abs/2411.19477 |
| **PairJudge RM** | A trained pairwise judge plus a knockout tournament | n/a (math) | 40 to 60% relative on the hardest 50% | trained | X (training) | 2501.13007 [V-abs] https://arxiv.org/abs/2501.13007 |
| **CodeJudgeBench** (ACL 2026) | 26 LLM judges on code pairs | incl. Qwen3-8B (thinking) beating trained 70B judges | Pairwise beats pointwise; keeping the reasoning helps; **order bias is large** | n/a | evidence | 2507.10535 [V-search] https://arxiv.org/abs/2507.10535 |

**Pilot finding (c):** asking for separating inputs changed no decision. In S\* the input is not the active part; the judgment on *real outputs* is. Our pilot (d), judging whether a test is wrong, is close to that judgment but asks about a model-written expected value, not about two real outputs. CodeJudgeBench suggests thinking mode helps judging, so a thinking-on judge is worth one try.

### C. Likelihood-based reranking (Coder-Reviewer family)

| Method | Mechanism | Sizes | Gain | Cost | Local? | ID |
|---|---|---|---|---|---|---|
| **Coder-Reviewer** (Zhang et al., ICML 2023) | Score = log p(code \| spec) + log p(spec \| code). The Reviewer prompt puts the code first and the docstring after it. Plain Coder likelihood favors degenerate code; the Reviewer term penalizes it | 8 models in 3 families (Codex, InCoder, CodeGen; exact sizes [mem]: InCoder-1.3B/6.7B, CodeGen 2B/6B/16B) | **up to +17 absolute over Coder-only.** With an executability filter it often beats MBR-exec | One forward pass per candidate (no generation) | **L\***: not in Ollama (no prompt logprobs). Use MLX or transformers with the same Qwen3.5-9B weights | 2211.16490 [V-abs] https://arxiv.org/abs/2211.16490; code: github.com/facebookresearch/coder_reviewer_reranking |
| **CodeRSA** (Cao et al. 2025/26) | RSA pragmatic reranking. For each candidate, generate an instruction (m=1). The listener scores p(code \| instruction_j) over the set and compares locally across candidates | Llama-3-8B-Instruct, Qwen2.5-7B-Instruct (plus a 70B sanity check) | Best average accuracy in 10 of 12 settings. Llama-3-8B MBPP 51.3 → 59.5 (n=10) | n generations + n² prompt scorings | **L\*** (needs prompt logprobs) | 2502.15835 [V-abs] https://arxiv.org/abs/2502.15835 |
| **Self-certainty** (Kang, Zhao, Song, NeurIPS 2025) | Score = mean KL(uniform ‖ token distribution) over the response. Also compares mean logprob and perplexity | Llama-3.1-8B, Qwen2.5 family incl. 7B [mem] | Beats self-consistency on reasoning. On code (LiveCodeBench) it beats greedy and USC; gains are modest | **free** if logprobs are recorded while sampling | **L** (Ollama gives only top-k, so the KL is approximate; mean logprob is exact) | 2502.18581 [V-search] https://arxiv.org/abs/2502.18581 |
| **Round-trip correctness** / **IdentityChain** | Code → NL → code (or NL → code → NL) self-consistency. Proposed as *evaluation*, not selection | various | Correlates with pass@1 | 2 generations per candidate | **L** | 2402.08699 [V-search] https://arxiv.org/abs/2402.08699; 2310.14053 [V-search] https://arxiv.org/abs/2310.14053 |

**Can Coder-Reviewer run with Ollama?** Not directly. Ollama 0.40 returns logprobs only for *generated* tokens; there is no `echo` and no prompt logprobs (tested above). A forced-decoding workaround (one `num_predict=1` call per docstring token, reading `top_logprobs`) is possible in principle. It is slow (about 100 calls per candidate) and fails when the target token is not in the top-k. Use MLX or transformers instead. It is the same model, so the one-model rule holds.

### D. Code-to-spec back-translation and spec consistency

| Method | Mechanism | Sizes | Gain | Cost | Local? | ID |
|---|---|---|---|---|---|---|
| **MPSC** (Huang et al., ACL 2024) | 3-partite graph of solutions, specifications (pre/post-condition asserts) and tests. Inter- and intra-consistency scores pick the solution | ChatGPT | HumanEval +15.9, MBPP +6.4 | about 3 sample sets | **L** (but specs and tests come from the same reading) | 2309.17272 [V-abs] https://arxiv.org/abs/2309.17272 |
| **Semantic triangulation** (Dai et al.) | Rewrite the task as a *dissociative variant* (inversion, decomposition, enumeration) that needs a different algorithm. Agreement between solutions of the original and the variant certifies correctness | GPT-4o, DeepSeek-V3, Gemini-2.5-Flash | +16% probability of picking a correct program vs test generation, metamorphic testing and autoformalized specs | 1 variant + k solutions | **L** | 2511.12288 [V-abs] https://arxiv.org/abs/2511.12288 |
| **Self-Spec / VeriCodeBench** | The model writes its own formal spec and code | frontier | Self-written specs are the bottleneck | high | n/a | 2609.39568 [V-abs] https://arxiv.org/abs/2609.39568 |
| **TRAILS** | Inputs from the spec, run the candidate, an LLM judges each I/O pair against the spec | n/a | UNVERIFIED | | **L** | 2605.29822 [V-search, details UNVERIFIED] https://arxiv.org/abs/2605.29822 |

No paper I found uses "describe this code, then compare the description with the original spec" *as a selector* for HumanEval/MBPP. RTC and IdentityChain use the round trip for evaluation only. It is cheap and attacks shared misreading as a text-to-text comparison, which small models do better than code reasoning (top-6 method #4).

### E. Execution-consensus variants (what (b) already covers)

| Method | Mechanism | Gain | ID |
|---|---|---|---|
| **CodeT** | Dual execution agreement over model tests | code-davinci-002 HumanEval 47 → 65.8 | 2207.10397 [V-search] |
| **MBR-exec** | Output agreement on inputs | modest | 2204.11454 [V-search] |
| **B4** (Chen et al., ASE 2024) | Bayesian scoring of consensus sets from the pass matrix. The priors make tests that wrong programs pass suspect (β₀ ≫ 1) and favor large sets (α ≫ 1). Score = sum of log Beta terms; defaults β₀ = 10^4 to 10^6, α = 10^3 | 6 to 12% relative over CodeT on average; up to 50% on APPS hard; small on MBPP. Models incl. CodeLlama-7B-Python and DeepSeek-Coder-6.7B | 2409.08692 [V-abs/html] https://arxiv.org/abs/2409.08692 |
| **SRank** | Inter-cluster functional overlap | Codex002 HumanEval 69.7 | 2311.03366 [V-search] |
| **FunCoder functional consensus** | Pick the candidate whose behavior is most similar to all others (soft MBR), within a divide-and-conquer generator | StableCode-3B +18.6 over GPT-3.5 on HumanEval (whole system) | 2405.20092 [V-search] https://arxiv.org/abs/2405.20092 |
| **Semantic Voting** (2026) | Execution fingerprint clustering. *Input quality matters more than the aggregation rule*; "sketch-based" input generation beats direct LLM input generation (+0.6 to 2.1 pp) and fuzzing (up to +11.3 pp) | 2605.08680 [V-abs] https://arxiv.org/abs/2605.08680 |
| **ModeX** | Spectral clustering on a similarity graph of the texts; pick the centroid. Evaluator-free | 2601.02535 [V-abs] https://arxiv.org/abs/2601.02535 |
| **SEP** | Symbolic-execution equivalence classes, pick the dominant class | HumanEval+ 0.754 → 0.826 at N=10 | 2604.06485 (from literature.md, [V-abs] there) |
| **DOCE** | Systematic study. **Filtering by trial unit tests (prompt examples) is the simple, strongest step**; execution-based methods beat execution-free ones by a wide margin | 2408.13745 [V-abs] https://arxiv.org/abs/2408.13745 |

All of these fail in the same way under shared misreading, because the majority is wrong. B4 can be computed at zero cost from the pass matrix you already have, but it still trusts the plurality's tests.

### F. Brute-force reference oracles and property/metamorphic checks

| Method | Mechanism | Gain | Local? | ID |
|---|---|---|---|---|
| **ALGO** (Zhang et al., NeurIPS 2023) | The LLM writes a slow, exhaustive-search reference. Candidates are checked against it on generated inputs. The oracles were correct 88% of the time | 8× over Codex and 2.6× over CodeT on CodeContests one-submission | **L** | 2305.14591 [V-search] https://arxiv.org/abs/2305.14591 |
| **PGS / property-based tests** | The tester writes *properties* (invariants), not expected values; feedback is the minimal counterexample | +23 to 37% relative pass@1 vs TDD baselines (as refinement, not selection) | **L** | 2506.18315 [V-search] https://arxiv.org/abs/2506.18315 |
| Metamorphic testing | Relations such as permutation invariance or scaling | baseline in 2511.12288, beaten by triangulation | **L** | see 2511.12288 |

On HumanEval/MBPP-sized tasks a "literal/brute-force" reference is easy to write, and its prompt framing differs from the normal solution prompt ("translate each sentence; no cleverness"). The independence is only partial: it reads the same spec.

### G. Trained verifiers, rankers and reward models (no fine-tuning by us, but a second model)

All of these break the one-model rule. They are listed as an optional ablation. All can run on a 64 GB Mac with `transformers` on MPS (bf16), or as GGUF where a community conversion exists (UNVERIFIED).

| Model / method | What it scores | Size / HF id | Reported | ID |
|---|---|---|---|---|
| **AceCodeRM-7B / -32B** | Outcome RM (Qwen2.5-7B base) trained on test-synthesized pairs | `TIGER-Lab/AceCodeRM-7B` (card metadata says 8B; it is Qwen2.5-7B + head), `TIGER-Lab/AceCodeRM-32B` | Best-of-32: +10 for Llama-3.1-8B, +5 for Qwen2.5-Coder-7B (avg) | 2502.01718 [V-search] https://arxiv.org/abs/2502.01718 |
| **CodeScaler** (NeurIPS 2026) | Execution-free code RM | `LARK-Lab/CodeScaler-1.7B`, `-4B`, `-8B` (8B from Skywork-Reward-V2-Qwen3-8B) | BoN@8 avg: CodeScaler-8B 38.6, 4B 37.2, 1.7B 35.4 vs AceCodeRM-7B 33.2 and Skywork-8B 29.3; 10× faster than unit-test RMs | 2602.17684 [V-abs/html] https://arxiv.org/abs/2602.17684 |
| **Skywork-Reward-V2** | General Bradley-Terry RMs | `Skywork/Skywork-Reward-V2-Qwen3-0.6B/1.7B/4B/8B`, `-Llama-3.1-8B` | RM-Bench 74.4 / 78.7 / 81.6 / 82.6 (Qwen3 sizes) | 2507.01352 [V-search] https://arxiv.org/abs/2507.01352 |
| **CodeRM-8B** | Unit-test *generator* (Llama-3.1-8B SFT) for dynamic test scaling | `KAKA22/CodeRM-8B` (repo name [mem], UNVERIFIED) | HumanEval+ +18.4% for Llama3-8B BoN | 2501.01054 [V-search] https://arxiv.org/abs/2501.01054 |
| **CVeDRL** | RL-trained unit-test generator verifier | 0.6B (weights location UNVERIFIED; code github.com/LIGHTCHASER1/CVeDRL) | +29% pass rate vs GPT-3.5 tests; 20× faster | 2601.22803 [V-abs] https://arxiv.org/abs/2601.22803 |
| **LEVER** (ICML 2023) | Trained verifier on (NL, program, execution result). Final score = P_LM(program) · P_ver(correct), summed over programs with the same execution result | Codex-era; +4.6 to 10.9 | X (training). **A zero-shot LEVER is L**: ask for P("Yes") through Ollama logprobs | 2302.08468 [V-search] https://arxiv.org/abs/2302.08468 |
| **CodeRanker** (NeurIPS 2022) | Fault-aware classifier (predicts the error type) | CodeBERT-scale; APPS/HumanEval/MBPP | X | 2206.03865 [V-search] https://arxiv.org/abs/2206.03865 |
| **RankEF** (ASE 2024) | Ranker trained multi-task to classify and to generate execution feedback; no execution at ranking time | APPS +31% relative pass@1 vs CodeRanker | X | 2408.13976 [V-search] https://arxiv.org/abs/2408.13976 |
| **Top Pass** | Ranker trained on a pass@k loss | CodeContests +32.9% relative pass@1 | X | 2408.05715 [V-search] https://arxiv.org/abs/2408.05715 |
| **Self-Taught Lookahead** (Mendes & Ritter, NeurIPS 2025) | Self-improving *value model* for tree search (WebShop, Game of 24...), trained on its own lookahead rollouts | Llama-3.1-8B value model, +40% WebShop | X (it fine-tunes; agentic, not program selection) | 2503.02878 [V-search] https://arxiv.org/abs/2503.02878 |

### H. Other 2025-2026 items on "the selection bottleneck"

- **Fewer Bits, More Tries** (Galanti et al. 2026), arXiv:2610.15372 (literature.md [V-abs]). Qwen-7B ×8 with test-based selection about equals 32B on MBPP+ on local hardware. The selection used public tests.
- **Best-of-Evidence** (2607.20950) [V-abs]. BoN under partial verification: spend a budget only on checks that could change the decision. The experiments are medical VQA, but the principle (only query evidence on pivotal disagreements) carries over directly.
- **"Nine Judges, Two Effective Votes"** (2605.29800) [V-search]. Correlated errors shrink panels to about 2 effective votes. The same applies to our 4 to 8 resamples.

## 3. Top 6 to try TONIGHT on the 40 dev tasks

Shared setup. Do it once, then every selector runs offline on the same frozen pool.
- For each task, cache c0, the resamples r0..r7, their extracted code, and their outputs on every input already generated, grouped into behavior clusters.
- When resampling tonight, pass `"logprobs": true` so each candidate carries per-token logprobs (free).
- **Per selector, report:** (1) whether a correct candidate was picked on the recoverable tasks (now 7); (2) flips from correct to wrong on tasks where c0 is correct (harm); (3) net change against keep-first.
- With n this small, also report per-signal AUROC for correct vs wrong *candidates* across all 40 tasks (about 200 or more candidate labels from EvalPlus). That has far more power than the count of task flips.
- Keep the incumbent veto. Switch only when the signal margin clears a threshold calibrated on candidate-level AUROC.

### #1. Verbatim spec-example filter (HumanEval only): 0 to 1 calls per task
**Why:** DOCE (2408.13745) finds that filtering by trial tests from the prompt is the strongest simple step. It is the only evidence that is decoupled from the model's reading, because the expected values are *copied* from the prompt, not computed. It never trusts an invented value.

**Algorithm:**
1. Regex-extract examples from the HumanEval docstring:
   - `>>> f(...)` followed by the next line,
   - `f(...) ➞ y`,
   - `f(...) == y`,
   - `f(...) should return y`,
   - "For example ... the output should be y".
2. Fallback, 1 call at temperature 0: "Copy every example call and its stated result from this docstring as `assert f(args) == result`. Do not compute anything; copy only what is written. If none, output NONE."
3. Run every candidate on the examples. Candidates that fail any example are removed, unless all candidates fail, in which case ignore the filter.
4. Selection rule: if c0 fails an example and a resample cluster passes all of them, switch to the largest passing cluster. If c0 passes all examples, examples are no evidence to switch.

**Check first:** how many of the 7 recoverable tasks are HumanEval and fail a docstring example. Also check whether the current self-tests already contain the docstring examples mixed with invented ones. Separating *trusted* (copied) tests from *untrusted* (invented) ones is the fix.

### #2. Coder-Reviewer score with the same Qwen3.5-9B weights outside Ollama: 0 Ollama calls
**Why:** it is the only published, cheap, small-model-validated signal that does not depend on execution or tests (+17 absolute over Coder-only). CodeRSA confirms the family on 7B and 8B models. The Reviewer term asks how well the code *explains the spec's wording*, so a program that misreads "strictly greater" should lower p(spec | code) for the spec's exact words. Our other signals lack this property.

**Setup (about 30 min):** `pip install mlx-lm`, then load `mlx-community/Qwen3.5-9B-MLX-4bit`. If its architecture or vision tower will not load in mlx-lm, use `transformers` with `Qwen/Qwen3.5-9B` (HF id UNVERIFIED) in bf16 on MPS.

**Score per candidate (one forward pass each):**
```
reviewer_prompt = f"{code_without_docstring}\n\n# The function above implements this specification:\n\"\"\"{spec_docstring}\"\"\""
R(c) = mean log p(spec tokens | code prefix)        # score only the spec tokens
C(c) = mean log p(code tokens | original prompt)    # or the Ollama sampling logprobs
score(c) = R(c) + C(c)       # paper: product of probabilities; also try R alone
```
Notes:
- Strip any docstring or comments the model copied into the candidate, or R leaks.
- Length-normalize C only; the spec length is the same for every candidate.
- Aggregate by behavior cluster with LEVER-style summing: cluster score = logsumexp of member scores.
- Pre-register the switch rule: switch if the best non-c0 cluster beats c0 by more than δ, with δ set on candidate-level AUROC.

### #3. Spec-only forced choice on disagreement inputs, scored by logprob: about 2 to 6 short calls per task
**Why:** this is S\*'s adjudication step without showing code. The question is posed CRUXEval-style but inverted ("which of these *real* outputs does the spec require for this input?"). It avoids the failure modes of (a) and (d): the model never invents a value and never sees code to anchor on. The options are real execution results, so a forced choice is easier than free prediction. Logprobs give a graded score from a single-token answer, which costs about 1 to 3 s instead of 13 s.

**Algorithm:**
1. Among the already-executed inputs, keep the "pivotal" ones where c0's cluster and the top challenger cluster give different outputs. Cap at 3, preferring the shortest inputs and outputs.
2. For each pivotal input, ask with thinking off:
   ```
   Specification:\n{prompt}\n\nInput: f({args})\nTwo candidate results:\nA) {out_1!r}\nB) {out_2!r}\n
   Reason only from the specification. Which result does the specification require? Answer with one letter: A or B.
   ```
   Use `num_predict=1, top_logprobs=5`. Read p = softmax(logp_A, logp_B). Ask again with A and B swapped and average, which cancels the large order bias reported in CodeJudgeBench.
3. Cluster score = sum over pivotal inputs of log p(cluster's output). Switch only if the challenger wins on all pivotal inputs with an average p above 0.75.
4. Ablation: allow thinking (2 to 4k tokens) on the hardest third. CodeJudgeBench finds thinking judges much better, but it costs about 13 s per call.
5. Prefer pivotal inputs that are *small* (len ≤ 5, small ints), where hand simulation is feasible. Semantic Voting (2605.08680) shows that input quality dominates.

### #4. Back-translation diff (code → spec → compare): about (#clusters + 1) calls per task
**Why:** a shared misreading is a *textual* error. Asking the model to describe what each cluster's code actually does turns the question into comparing natural-language specs, which small models do far better than simulating code. It is decoupled because the describer never sees the original spec. The closest prior work is RTC and IdentityChain (evaluation only) and MPSC (spec consistency); none was used this way as a selector. This is novel and cheap.

**Algorithm:**
1. For the representative of c0's cluster and each challenger cluster (at most 3), at temperature 0, without the original spec:
   ```
   Here is a Python function. Write its precise docstring: what it returns for every kind of input, including edge cases (empty input, ties, negatives, inclusive/exclusive bounds, ordering, 0- vs 1-indexing). Describe what the code DOES, not what it was probably meant to do.
   ```
2. One comparison call, with thinking optional:
   ```
   Original specification: ...\nDescription X: ...\nDescription Y: ...\n
   Quote the one phrase where X and Y disagree. Which one matches the original specification on that point? Answer X or Y on the last line.
   ```
   Read the final letter's logprob; ask again with X and Y swapped.
3. Switch only if both orders prefer the challenger.

The "quote the phrase where they differ" step forces the model to locate the misreading. It is also a useful diagnostic artifact to log.

### #5. Zero-shot LEVER: P("Yes") verifier with execution evidence, fused with likelihood and cluster size: 1 short call per cluster
**Why:** LEVER's recipe works: combine generator probability, a verifier probability conditioned on (NL, code, *execution results*), and marginalize over execution-equivalent programs. Without training, the verifier is the same model, used through Ollama's P("Yes") instead of its argmax opinion. Pilot (d) used argmax opinions on tests; a calibrated probability on *programs with their real I/O* is a different signal.

**Prompt:**
```
Spec:\n{prompt}\n\nCode:\n{code}\n\nObserved runs:\n{f(x1)} -> {y1}\n... (5 inputs incl. pivotal ones)\n
Is this code correct for the specification on all inputs? Answer Yes or No.
```
Use `num_predict=1, top_logprobs=10`.

Fused score per cluster:
```
log Σ_{c in cluster} exp( λ1·meanlogp_gen(c) + λ2·log P_yes(c) ) + λ3·log|cluster|
```
Fit λ by leave-one-task-out on the 40 tasks with candidate labels, or fix all λ = 1 and pre-register that.

The free self-certainty and mean-logprob signal (2502.18581) enters here as λ1. Report it alone as well, because it costs nothing.

### #6. Literal / brute-force reference voter (ALGO, triangulation-lite): 1 to 2 calls per task
**Why:** ALGO's oracles were 88% correct on *hard* problems. On HumanEval/MBPP-sized tasks a naive implementation is easier still. A different prompt frame partly decorrelates it from the resamples (semantic triangulation, 2511.12288: a different algorithm gives independent evidence).

**Prompt** (no first answer shown, temperature 0.2):
```
Write the most literal, slow, obviously-correct implementation of this specification. Translate each sentence of the spec into code, one by one, and put the sentence as a comment above its code. Use brute force (enumerate all possibilities) wherever possible. Do not optimize. Do not handle cases the spec does not mention.
```
Run the reference on the pivotal inputs from #3. It casts one vote, weighted ×2, for the cluster whose outputs match its own.

Variant (triangulation by inversion), for tasks where it is natural: ask for a *checker* `is_valid(input, output) -> bool`, for example "is the output sorted and a permutation of the input". Score clusters by how many pivotal outputs the checker accepts. This is property-based, so no expected value is needed.

### Suggested order and stopping rule for tonight
1. #1 and the free logprob signals (minutes).
2. #3 (cheap calls).
3. #2 (setup cost, but no Ollama load).
4. #4.
5. #5.
6. #6.

For each method, log every candidate-level score so that combinations can be evaluated offline afterwards. A reasonable final policy keeps c0 unless at least 2 *decoupled* signals (from #1 to #4) agree on the same challenger. The Verification Trap results argue for this.

### Not recommended tonight
- Anything that needs training: LEVER-trained, CodeRanker, RankEF, Top Pass, STL, PairJudge.
- More model-written tests or majority voting, including B4. These are coupled to the shared misreading. B4 is still free to compute on the existing pass matrix as a baseline.
- Code-reading output prediction ("simulate this code on x"): untrained models do not gain from it (2604.03253).
- External reward models (AceCodeRM-7B, CodeScaler-1.7B/4B/8B, Skywork-Reward-V2-Qwen3-4B/8B) are a sensible *second-model* ablation later, but they break the one-model rule.
