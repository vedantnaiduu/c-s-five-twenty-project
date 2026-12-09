# Open-source repos for the Reflexion520 method search (surveyed 2026-12-08)

Star counts, last push dates and licenses come from `gh api repos/<owner>/<repo>` on 2026-12-08. "Ollama" means the repo's model layer can be pointed at `http://localhost:11434/v1` (Ollama's OpenAI-compatible endpoint), possibly after a small edit.

Our setup is one local model (moving to qwen3.5:9b on Ollama, M2 Max 64GB) playing every role, scored with EvalPlus, and run from `loop/engine.py` + `loop/check.py`. Our finding so far: self-generated tests are often wrong, reflection breaks correct code, and real bugs are rarely fixed because the model anchors on its first approach.

---

## 0. The most relevant finding: recent work already reports our result

Three 2026 preprints study what we observed, and two of them ship code. Read these before designing the method, because they set the baseline a new method has to beat.

| Paper | Code | What it shows | Why it matters to us |
|---|---|---|---|
| Verma, *Try Again, Don't Look Back: Blind Resampling Outperforms Self-Repair in Small Code Models*, arXiv 2607.26117 (Jul 2026) | [vermayuvraj/self-improving-agent](https://github.com/vermayuvraj/self-improving-agent) (1 star, pushed 2026-11-05, no license file) | Placebo-controlled study on MBPP+ at 1.5B/3B/7B with matched budgets. Four arms: blind resample, content-free failure notice, real execution feedback, and feedback + reflection. Blind resampling wins below 7B and ties at 7B, using 2.5-5.5x fewer tokens. Showing the model its failed code costs 6.1 pts at 1.5B. Real feedback adds nothing over the placebo. **Anchoring:** the model reproduces a near-identical program in 33-68% of shown-code retries, against 2-14% for blind retries. Reflection is the only arm that weakens the anchor. | It is our finding, with a stronger design. Its README runs `sia run --bench mbpp+ --model qwen2.5-coder:7b` through `src/sia/llm/openai_compat.py`, which works with Ollama. **Reuse:** `src/sia/bench/evalplus.py`, `src/sia/bench/extract.py`, `src/sia/bench/passk.py`, `scripts/analyze_anchoring.py` (near-duplicate-retry metric), and `src/sia/analysis/stats.py`. The `EXPERIMENTS.md` + pre-registration layout is also a good template. There is no license file, so cite and reimplement rather than copy. |
| Rykhtik, *Verification-Gated Redraw and Repair for Local Small Language Models*, arXiv 2611.00707 (Oct 2026) | [fedir/arxiv-experiments-slm-recover](https://github.com/fedir/arxiv-experiments-slm-recover) (0 stars, pushed 2026-10-30, license NOASSERTION) | Two local 4-bit MLX models (9B and E4B) on 40 HumanEval+ tasks plus SQL and shell tasks. Redraw and repair both beat single-shot, but no paired contrast survives Holm correction. Public checks wrongly accept 25 and 11 incorrect candidates. | It shows our false-acceptance problem from the other side: the gate lets bad code through. **Reuse:** the frozen-harness layout (`scientific/frozen/public_checks.py`, `final_grader.py`) and `primary_stats.py` (paired tests with Holm correction). It also shows that n=40 is too small to detect these effects, which should inform our dev-set size. |
| Iscan, *Selection Without Signal, Recovery Through Expression*, arXiv 2606.16999 (Jun 2026) | none found | On models of 1.5B or less, with a matched-compute, leakage-free protocol, none of 26 post-hoc select/verify/repair operators beats Best-of-N on HumanEval+/MBPP+. The only gain came from better code extraction from the model output (+12 tasks on HumanEval+). | We should audit `lab/agents.parse_code` first: some "failures" may be extraction failures. Plain Best-of-N / blind resample at matched compute is the baseline to beat. |
| Jha, *Does Fault Localization Beat a Fresh Attempt?*, arXiv 2609.00854 (Sep 2026) | none found | On 26-32B models, localized infilling loses to blind resampling at matched attempts. Infilling reproduces the removed span verbatim 48.9% of the time. | More evidence that a fresh attempt beats an anchored edit. |
| Olausson et al., *Is Self-Repair a Silver Bullet?*, ICLR 2024 | [theoxo/self-repair](https://github.com/theoxo/self-repair) (15 stars, 2024-05, no license) | Self-repair gains are small once cost is counted, and the bottleneck is feedback quality. | Classic reference. `paper/analysis/sample-and-estimate.py` is the pass@k-under-budget estimator for repair trees. |

The implication for a "novel method": a method that only improves repair prompts will probably lose to blind resampling at a 9B scale. The open space is (a) deciding **when to trust a test** before acting on it, and (b) deciding **repair vs. resample** for each failure. In both cases the comparison has to be at matched calls/tokens against a blind-resample arm.

---

## 1. Autonomous research / experiment loops

### karpathy/autoresearch (the real repo, verified)
- URL: https://github.com/karpathy/autoresearch. 101,688 stars, pushed 2026-03-26. The README states "MIT", but the repo has no LICENSE file and the GitHub API reports none.
- **What it does:** an AI coding agent (Claude Code, Codex, etc.) improves a small nanochat GPT training script overnight with no human in the loop.
- **Design, three files:**
  - `prepare.py` is read-only. It holds data prep, constants and the ground-truth metric `evaluate_bpb`.
  - `train.py` is the only file the agent edits.
  - `program.md` holds the agent instructions. The human edits it, and it is the "research org code".
- **The `program.md` loop:**
  1. Create the branch `autoresearch/<tag>`.
  2. Run the baseline first.
  3. Loop: edit `train.py` → `git commit` → `uv run train.py > run.log 2>&1` (never flood context) → `grep "^val_bpb:"` → append to an untracked `results.tsv`.
     - Columns are `commit val_bpb memory_gb status description`, with status keep/discard/crash.
     - If the run improved, keep the commit and advance the branch. If it is equal or worse, `git reset`.
  4. The loop never stops to ask the human whether to continue.
- **Other rules:**
  - **Fixed 5-minute wall-clock budget** per run, which makes runs comparable and gives about 12 runs per hour.
  - Kill any run that takes over 10 minutes.
  - **Simplicity criterion:** a tiny gain that adds hacky code is not worth it, while equal results from deleting code is a win.
  - The agent may not change the eval or add dependencies.
- **Weakness that matters for us:** keep/discard is decided by a single run against a single validation number. The search therefore overfits that validation set and chases noise, and there is no held-out confirmation.

### trevin-creator/autoresearch-mlx
- URL: https://github.com/trevin-creator/autoresearch-mlx. 1,910 stars, pushed 2026-07-02, MIT. Apple Silicon port.
- **Its `rigor.py` is the piece to copy.** The README notes that re-running the same `train.py` moves val_bpb by about 0.03, so single-run keep/discard chases noise and the recorded curve is an "optimistic running-minimum that regresses on honest re-eval." `rigor.py` addresses this:
  - It scores each candidate over several seeds.
  - It keeps a candidate only if a bootstrap shows it beats the best with high confidence (default 3 seeds, `--confidence`).
  - It fails clear losers after one run.
  - It never re-scores an identical file, and it writes `rigor_ledger.jsonl`.
  - It never edits code or touches git. It only decides.

### davebcn87/pi-autoresearch
- URL: https://github.com/davebcn87/pi-autoresearch. 8,535 stars, pushed 2026-12-04, MIT. It is an extension for the pi agent.
- Useful ideas:
  - The `experiment` tool parses `METRIC`/`TIMING` lines and classifies each run as keep / discard / crash / **checks_failed**. A correctness check that is separate from the metric must pass before a run counts.
  - It supports Pareto objectives with `min_delta_percent`, which fits accuracy vs. tokens.
  - It keeps a `.auto/log.jsonl` log and offers pause/resume/finalize.

### uditgoenka/autoresearch
- URL: https://github.com/uditgoenka/autoresearch. 6,917 stars, MIT. It packages autoresearch as a Claude Code skill.
- One useful idea is "fork-and-flush": at 33% and 66% of the budget, or after 5 iterations with no keep, it forks fresh contexts to escape plateaus. This is the agent-level version of our anchoring problem.
- The rest is generic. Low priority.

### Heavier research agents (for reference; not worth adopting)
| Repo | Stars / push / license | Notes |
|---|---|---|
| [SakanaAI/AI-Scientist](https://github.com/SakanaAI/AI-Scientist) | 15,094 / 2025-12 / custom (AI Scientist Source Code License) | Template-based idea → experiment → paper pipeline. Too heavy. Its `templates/<name>/experiment.py` + `plot.py` contract resembles autoresearch's fixed harness. |
| [SakanaAI/AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2) | 7,610 / 2025-12 / custom | Agentic tree search over experiments. Overkill here. |
| [SamuelSchmidgall/AgentLaboratory](https://github.com/SamuelSchmidgall/AgentLaboratory) | 5,962 / 2025-08 / MIT | Multi-phase lab (literature review → experiments → report). Too heavy. |
| [aiming-lab/AutoResearchClaw](https://github.com/aiming-lab/AutoResearchClaw) | 15,056 / 2026-08 / MIT | Idea-to-paper pipeline with human-in-the-loop gates. Too heavy. |
| [algorithmicsuperintelligence/openevolve](https://github.com/algorithmicsuperintelligence/openevolve) | 7,982 / 2026-12 / Apache-2.0 | Open AlphaEvolve. It evolves a program against an evaluator, and `api_base` in `config.yaml` can point at Ollama. It could evolve the method's prompt or policy file automatically, but the overfitting risk is high. Use only with the held-out protocol below. |
| [SakanaAI/ShinkaEvolve](https://github.com/SakanaAI/ShinkaEvolve) | 1,590 / 2026-12 / Apache-2.0 | Sample-efficient program evolution. Same caveat as OpenEvolve. |
| [facebookresearch/MLGym](https://github.com/facebookresearch/MLGym) | 625 / 2025-08 | Benchmark for research agents, not a loop to reuse. |

### What to copy into `loop/` (concrete)
Our `loop/engine.py` is a unit-DAG runner with 3 attempts per unit and a model-hours budget, which is good for the replication. The method search needs a different, autoresearch-style inner loop. Proposal, written only as a design (nothing outside `.research/` was modified):

1. **One mutable file.** Put the candidate method in a single file, e.g. `lab/method.py`, exposing `solve(model, task, budget) -> code`.
   - Everything else stays frozen and is hash-checked by `lab/freeze.py`: scoring, data, sandbox, model client, task splits and the budget accountant.
   - `check.py` already enforces the freeze. Add `method.py` as the only exempt file.
2. **Fixed compute budget, not wall-clock.** Use N model calls (or N generated tokens) per task, enforced by a wrapper around `Ollama.chat` that raises once the budget is spent.
   - Wall-clock depends on how long qwen3.5 outputs are. Token or call budgets make "repair vs. resample" a fair comparison, which is the comparison the 2026 papers show matters.
   - Also keep a hard wall-clock kill, as autoresearch does: 2x the expected time.
3. **One metric, paired against fixed control arms.** The metric is EvalPlus pass@1 (hidden+ tests) on the dev split at the fixed budget. Report it as a **paired per-task difference against blind resampling** (Best-of-N with a public-test gate) at the same budget, not as an absolute number.
   - Always run two frozen control arms, cached once: blind resample, and Reflexion as replicated.
   - Optionally add Verma's placebo arm (a content-free "your code failed, try again" message).
4. **Noise-aware keep/discard (`rigor.py` pattern).**
   - Run each candidate on 3 seeds.
   - Keep it only if the paired bootstrap 90% lower bound of (candidate − current best) is above 0. Discard it after seed 1 if it is clearly below.
   - Hash `method.py` and never re-score an identical hash.
   - Measure the noise floor once by running the baseline twice.
5. **Three-way split with a sealed held-out set (the anti-overfitting core).**
   - `dev`: about 150 tasks, a mix of HumanEval+ and MBPP+, oversampled for tasks where the first attempt fails or a false alarm occurs. The loop sees only this split.
   - `select`: about 100 tasks, used only when a candidate is promoted to "best". This catches dev overfitting.
   - `final`: the remaining tasks, sealed. `check.py` stores the task-ID hash and a counter in a ledger and refuses to score `final` more than once per pre-registered method. The pre-registration is a dated entry in `design/amendments.md` written before the run, matching existing practice.
   - Also cap the loop at a fixed number of kept changes, e.g. 20. Each keep spends some of the dev set's "statistical budget".
6. **Logging.** Write `results.tsv` (`hash  dev_delta  lo90  tokens  status  description`) alongside `attempts.jsonl`, with status keep/discard/crash/checks_failed. Log rejected ideas too.
7. **Simplicity criterion** (copied verbatim from autoresearch's `program.md`): break ties in favour of fewer lines and fewer model calls.
8. **Speed on the M2 Max.**
   - Cache every model response keyed by `(model digest, messages, seed, temperature)`. Arms then share first attempts, and a re-run of an unchanged prefix is free. The 2611.00707 paper also shares initial responses across policies.
   - Set `OLLAMA_NUM_PARALLEL` to 4-8 and use a thread pool (`lab/experiments.WORKERS` already exists).
   - Disable qwen3.5 "thinking" or cap it with `num_predict`, because it multiplies tokens.
   - The existing content-hash cache in `lab/scoring.py` already makes scoring cheap.
9. **Never stop, but within budget.** Autoresearch's "NEVER STOP" plus our `MAX_MODEL_HOURS`. Copy uditgoenka's plateau rule: after 5 discards in a row, the agent must try a structurally different idea family rather than another tweak.
10. **Audit extraction first.** Per Iscan 2606.16999, check `parse_code` failures on a sample before any method work, because extraction fixes are free accuracy.

---

## 2. Code self-repair / test-time method repos

Ollama compatibility notes:
- Repos built on the legacy `openai<1.0` API (`openai.ChatCompletion.create`) need `openai.api_base = "http://localhost:11434/v1"`, which is a one-line change.
- Repos using `openai>=1.0` need `OpenAI(base_url=...)`.
- vLLM-only and HF-only repos need their model class rewritten.
- In every case it is simpler to lift the algorithm into `lab/agents.py` than to run their harness.

| Repo | Stars / last push / license | Method | What to reuse (specific) | Ollama | Effort |
|---|---|---|---|---|---|
| [noahshinn/reflexion](https://github.com/noahshinn/reflexion) | 3,466 / 2025-01 / MIT | Reflexion: internal tests → reflection → retry | Already pinned in `data/reflexion` (commit 218cf0e). Reference files: `programming_runs/reflexion.py` (loop), `generators/py_generate.py` (test-gen and reflection prompts), `executors/py_executor.py`. | Legacy `openai` in `generators/model.py` (`GPTChat`). Add base_url, or keep our own `lab/model.py`. | Done already |
| [FloridSleeves/LLMDebugger](https://github.com/FloridSleeves/LLMDebugger) (LDB) | 586 / 2024-09 / Apache-2.0 | Splits the program into basic blocks (CFG), traces intermediate variable values on a failing test, and has the LLM judge each block correct/incorrect. | `programming/tracing/tracer.py` (`get_trace`, `collect_runtime_value_simple`, `parse_runtime_value_simple_block`), `tracing/staticfg/` (CFG builder), and the block-verification prompt in `generators/prompt.py`. The tracer itself needs no model, so it is directly reusable. | `generators/model.py` uses `OpenAI(base_url=localhost:{port}/v1)` for vLLM, so pointing it at Ollama is trivial. It imports `vllm` at the top, so delete that import. | Low-medium |
| [microsoft/CodeT](https://github.com/microsoft/CodeT) | 679 / 2024-11 / MIT | **Dual execution agreement:** sample N solutions and M tests, then score each solution cluster by (number of solutions in the cluster) × (number of tests they pass). This directly handles **wrong self-generated tests**: a test that no solution consensus supports gets little weight. | `CodeT/src/agreement.py` (`DataManager`, `DualAgreement.get_sorted_solutions_without_iter`), `CodeT/src/execution.py`. Pure Python with no model calls, so it can be dropped in. | Not applicable (offline over samples) | Low |
| [Codium-ai/AlphaCodium](https://github.com/Codium-ai/AlphaCodium) | 3,968 / 2024-11 / **AGPL-3.0** | Flow: self-reflect → public tests → AI tests, with **test anchors**. A fix is accepted only if it passes the new test *and* all previously passed tests; otherwise it is reverted. AI-test failures are capped at `max_allowed_calls`. | The idea in `alpha_codium/gen/stages/run_evaluate_all_ai_tests.py`: revert if a fix breaks a previously passed test. Also `indirect/run_validate_ai_test.py` (ask the model to validate its own test). AGPL means we should reimplement the idea (about 20 lines), not copy the code. | Uses `litellm` (`llm/ai_handler.py`), so `ollama/<model>` works through config. | Idea only: low |
| [NovaSky-AI/SkyThought](https://github.com/NovaSky-AI/SkyThought) → `skythought/test-time-scaling/` (**S\***, EMNLP Findings 2025) | 3,402 / 2025-07 / Apache-2.0 | Parallel samples + iterative debug on public tests, then **adaptive input synthesis**: the LLM writes inputs that *distinguish* two candidates, both run, and the LLM picks the output that matches the spec. It does not trust LLM-predicted expected outputs. | `live_code_bench_program.py` (generation/debug/selection), `evaluate_multiprocess.py` (`--selection` modes), and `scripts/baselines_selfdebug/qwen7b_*` (small-model configs). | OpenAI client; README says "`vllm serve` the model first". Set the base URL to Ollama. Built on dspy 2.6. | Medium (LiveCodeBench-specific harness, but the selection logic is portable) |
| [Md-Ashraful-Pramanik/MapCoder](https://github.com/Md-Ashraful-Pramanik/MapCoder) | 195 / 2025-02 / MIT | 4 agents: retrieval of analogous problems → plan → code → debug, with plan-switching on failure. | `src/promptings/MapCoder.py` (the plan-switch is an anti-anchoring mechanism: on failure it moves to the *next plan*, not a patch of the same code), `src/datasets/HumanEvalDataset.py`, `MBPPDataset.py`, `src/gen-eval-plus-sample.py` (EvalPlus export). | `src/models/OpenAI.py` uses `openai>=1` with `api_base`; set it to Ollama. | Low-medium |
| [andyz245/LanguageAgentTreeSearch](https://github.com/andyz245/LanguageAgentTreeSearch) (LATS; redirected from lapisrocks) | 871 / 2024-07 / MIT | MCTS over code attempts with self-reflection and internal-test reward. | `programming/mcts.py`. Same generator/executor codebase as Reflexion, so it diffs cleanly against our replication. | Legacy `openai`, same as Reflexion | Medium; expensive at 9B |
| [huangd1999/AgentCoder](https://github.com/huangd1999/AgentCoder) | 390 / 2025-11 / no license | Programmer, an **independent** test designer that never sees the code, and an executor. | Prompts in `src/test_designer_humaneval.py` and `test_designer_mbpp.py` (basic/edge/large-scale test categories). Separating the test writer from the code is the relevant idea. | Legacy `openai` with a hardcoded `openai.api_base` third-party URL on line 16 (replace it). | Low (prompt reuse only; no license, so reimplement) |
| [YerbaPage/MGDebugger](https://github.com/YerbaPage/MGDebugger) | 102 / 2026-11 / MIT | Hierarchical debugging (ICSE 2026): decompose into a subfunction tree, generate tests per subfunction, debug bottom-up. | Decomposition and bottom-up debug prompts. Its model layer and small-model results were not verified for this survey. | Not verified | Medium |
| [HeLeHanPrivate/PBTwithCodeGen](https://github.com/HeLeHanPrivate/PBTwithCodeGen) (Property-Generated Solver, arXiv 2506.18315) | 10 / 2026-06 / no license | Property-based testing: the Tester agent writes **properties/invariants** instead of I/O pairs, which avoids wrong expected outputs, the main failure mode of our tests. Reports 23-37% relative pass@1 gains over TDD baselines on HumanEval/MBPP/LCB. | `lcb_runner/prompts/property_generation.py`, `checker_generate.py`, `checker_extend.py`, `test_inputer_generation.py`, `self_repair.py`. Built on the LiveCodeBench runner. | Has `lm_styles.py` / runner classes in the LCB style, so an OpenAI-compatible runner is needed. | Medium (prompts are the value) |
| [archiki/UTGenDebug](https://github.com/archiki/UTGenDebug) (COLM 2025) | 18 / 2025-03 / MIT | Trains a unit-test generator, but also gives an inference-time recipe: **validate and backtrack** edits across multiple generated tests, so one wrong test cannot drive the repair. | The debug loop in `he_utdebug.py` / `mbpp_utdebug.py`, and the test-quality metrics in `he_intrinsic_eval.py` (attack rate / output accuracy of generated tests). Those metrics are a ready-made way to measure our Test Writer. | HF/vLLM-oriented; swap the model call | Low-medium |
| [Gen-Verse/CURE](https://github.com/Gen-Verse/CURE) (NeurIPS 2025) | 168 / 2025-09 / no license | RL co-evolution of coder and tester. Training, so out of scope, but its **inference-time "reward-guided test filtering"** formulas are useful. | The test-reward and code-reward definitions (equivalent to CodeT-style agreement). | N/A (training) | Ideas only |
| [ScalingIntelligence/codemonkeys](https://github.com/ScalingIntelligence/codemonkeys) | 59 / 2025-01 / MIT | SWE-bench. Many samples plus model-written tests, then selection by test voting and a model selector. | The selection-state-machine idea only. | — | Ideas only |
| [theoxo/self-repair](https://github.com/theoxo/self-repair) | 15 / 2024-05 / no license | Repair vs. resample under budget (see section 0). | `paper/analysis/sample-and-estimate.py` (pass@t under a token budget). | Has a vLLM CodeLlama client | Low (analysis only) |

### Evaluation harnesses
| Repo | Stars / push / license | Use |
|---|---|---|
| [evalplus/evalplus](https://github.com/evalplus/evalplus) | 1,850 / 2025-10 / Apache-2.0. Latest release v0.3.1 (2024-10). | Already our scorer. Its `openai` backend takes `--base-url http://localhost:11434/v1` for generation baselines. Use **HumanEval+ mini** (fewer tests per task; check whether an MBPP+ mini exists) as a faster inner-loop scorer, then score the full + set at confirmation. |
| [bigcode-project/bigcode-evaluation-harness](https://github.com/bigcode-project/bigcode-evaluation-harness) | 1,063 / 2025-07 / Apache-2.0 | HF-transformers based, with no API backend, so it is a poor fit for Ollama. Skip it. |
| [openai/human-eval](https://github.com/openai/human-eval) | 3,439 / 2026-10 / MIT | The original `execution.py` sandbox. We already have `lab/sandbox.py`. |

### Directions for the method that these repos support (all compatible with one 9B model)
1. **Trust-gated tests (CodeT agreement + AlphaCodium anchors):** sample k fresh solutions plus the test set, compute dual agreement, and act on a failing test only if the solution consensus agrees with that test's expected output. Otherwise drop the test. This targets "self-generated tests are wrong" directly. Reuse `CodeT/src/agreement.py`.
2. **Repair-or-resample gate (Verma 2607.26117, Rykhtik 2611.00707):** if the failure is a crash or exception, repair. If it is an assertion mismatch, resample blind, or regenerate from the reflection text alone without showing the old code, which is the "anchor-free reflection" arm. Measure the near-duplicate-retry rate with Verma's `scripts/analyze_anchoring.py` logic as a mechanism metric.
3. **Distinguishing-input selection (S\*):** when candidates disagree, have the model write inputs that separate them and judge the outputs against the spec. This avoids trusting a single predicted expected output.
4. **Properties instead of I/O pairs (PGS):** have the Test Writer emit invariants such as "output is sorted" or "len preserved", which a 9B model gets right more often than exact expected values.
5. **Regression guard (AlphaCodium):** never accept a revision that fails a test the previous version passed, unless agreement says that test is wrong. This targets "reflection breaks correct code".

All five need to be compared against blind resample at matched calls, using the sealed held-out protocol in section 1.

---

## Sources
- karpathy/autoresearch README and `program.md` (read via `gh api`)
- https://github.com/trevin-creator/autoresearch-mlx (README: rigor.py)
- https://github.com/davebcn87/pi-autoresearch, https://github.com/uditgoenka/autoresearch
- https://arxiv.org/abs/2607.26117, https://arxiv.org/abs/2611.00707, https://arxiv.org/abs/2606.16999, https://arxiv.org/abs/2609.00854
- https://arxiv.org/abs/2502.14382 (S\*), https://arxiv.org/abs/2506.18315 (PGS), https://arxiv.org/abs/2306.09896 (self-repair), https://arxiv.org/abs/2502.01619 (UTGenDebug)
- File trees and code inspected via `gh api repos/<repo>/git/trees/HEAD?recursive=1` and `contents/` on 2026-12-08.
