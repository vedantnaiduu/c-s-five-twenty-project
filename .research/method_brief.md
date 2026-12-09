# Method brief: Keep-or-Switch (KoS) for small-model Reflexion

Status: design under review, pilot running (Dec 8, 2026). One model, `qwen3.5:9b` on Ollama (thinking off), plays every role.

## Problem (our own data, 7B, Nov 2026)
- Self-written tests are often wrong. After a wrong test fails correct code, a reflection made the model abandon correct code 33% of the time (12% with raw output only).
- On 60 held-out tasks whose first answer failed its own tests, most first answers were correct; plain 5-try Reflexion dropped EvalPlus 88% -> 72%; nothing beat keeping the first answer.
- Real bugs: one reflection retry fixed 14-20%. Shown its own code, the model rewrites near-identical code (anchoring / degeneration of thought). Verma 2026 (arXiv:2607.26117) reports 33-68% near-duplicate retries when shown the failed code vs 2-14% blind.

## Method (only runs when the first answer c0 fails at least one self-written test)
1. K=4 blind resamples r0..r3 (temperature 0.8). They never see c0, the tests, or any feedback, so they cannot anchor on c0.
2. One call writes ~8 test INPUTS only (no expected values). We add the inputs of the failing self-tests. No model-invented expected value is trusted.
3. Run c0 and r0..r3 on all inputs; group programs by identical output vectors.
4. Incumbent veto: keep c0 unless c0 is alone in its group AND at least 3 of the 4 resamples agree with each other. Then switch to that group's member that passes the most self-tests.
Cost: 5 calls after an alarm (Reflexion uses up to 8).

## Arms compared on the same alarm tasks
- keep-first (0 calls); plain Reflexion (paper prompts, up to 4 retries, <=8 calls); blind resample (first of r0..r3 passing all self-tests, else c0; <=4 calls, Verma-style); plurality (largest behaviour group, ties to c0 = MBR-exec / DiffCodeGen-style ablation, no veto); KoS.
- Diagnostic (H4): footprint = share of inputs where Reflexion's final code behaves differently from c0. Does a large footprint mark correct code being broken (AUROC broke vs fixed)?

## Claimed novelty (to be challenged)
CodeT (2207.10397), MBR-exec, DiffCodeGen (2605.20473) and S* select among samples by execution agreement; Verma (2607.26117) shows blind resampling beats self-repair. None (to our knowledge) (a) triggers selection only on a self-test alarm inside a Reflexion loop, (b) uses an asymmetric incumbent veto designed to bound correct-to-wrong flips caused by wrong self-tests, (c) measures the revision footprint as a run-time signal of a false alarm, all with one small model and budget-matched blind-resample and plurality controls.

## Known weak points
- Resamples can share c0's misreading of the spec (correlated errors), so the veto can block real fixes.
- Headroom is small: if ~85-90% of first answers are correct, KoS can at best fix the ~10% wrong ones.
- HumanEval/MBPP are likely in Qwen3.5's training data.
- Pilot n=40 alarm tasks cannot establish significance; it only checks direction and the broke count.
