# Pilot experiment code (Dec 8-13, 2026)

This is the code behind every result in `../exploration_log.md`. It is a snapshot of the scratchpad where the pilots ran, and it is not part of `lab/`. Raw model outputs, caches and logs are not committed.

## Running it

- It needs Ollama with `qwen3.5:9b`, this repo's `lab/` package, and macOS (for the sandbox).
- Set the `PILOT` environment variable to a local folder for inputs and outputs.
- Inputs it expects in that folder:
  - `pool.jsonl` (first answers and self-tests)
  - `ksw_rows.jsonl` / `rows3k.jsonl` (fresh samples, test inputs, Reflexion output)
  - `selbench_offline.json` (the names of the original 40 tasks)
- The `common.py` here is the Dec 10 version. Every reply gets up to 4000 tokens, a cut-off reply is re-asked with a new seed up to 2 times, and `num_ctx` is 16384. Dec 8-9 results used 900 tokens (code) and 700 tokens (questions), with no re-ask.

## Files, by stage

| Stage | Files | What they do |
|---|---|---|
| Data | `run_pilot.py`, `pool.py`, `ksw.py` | Stream dev tasks in the fixed hashed order. Write the first answer and self-tests. On an alarm, draw 4-8 fresh samples, model-written inputs and Reflexion's output |
| Shared helpers | `common.py`, `selbench.py`, `analyze2.py`, `fuzz.py`, `fuzzeval.py` | Model wrapper, cached chat, running programs on inputs, EvalPlus scoring (scoring only), type-aware input fuzzing |
| Dec 9 designs | `bench.py`, `disc.py`, `combo.py`, `mlx_score.py`, `softmbr.py`, `validate.py`, `diverse.py`, `diverse3k.py`, `mixeval.py`, `analyze.py` | The selection ideas tried overnight. See the exploration log for which failed and why |
| KoS v2 | `propose_verify.py` | Agreement proposes, a prediction / multiple-choice / reading check decides |
| Hybrid | `hybrid.py` | KoS v2, else Reflexion's code through the same check |
| Dec 10 | `rerun3k.py`, `exp3.py`, `probe.py` | Cut-off-free rerun, the three pre-registered experiments, the "understands more than it writes" probe |
| Dec 11-13, **final** | `gen4.py`, `exp4.py`, `score_heldout.py` | Generate, run every Keep-or-Switch version, score. These produced the held-out results in `keep-or-switch/` |
| Dec 12 | `budget_check.py` | Reply-length limit check (failed, not used) |
| Dec 13 | `replicate_qwen.py`, `score_replication.py` | First answer vs Reflexion with Qwen on all 558 tasks |
| Diagnosis | `analysis/cmp_refl.py`, `analysis/diag_block.py`, `analysis/taxonomy.py`, `analysis/failfrac.py` | Which method fixed or broke which task, why votes failed, and how wrong answers fail the hidden tests |

Hidden EvalPlus tests are used only for scoring and for the after-the-fact diagnosis scripts. No selection rule reads them.

What the experiments got wrong, and what was fixed, is in `KNOWN_ISSUES.md`.
