# Scrapling sweep of arXiv (Dec 9, 00:45): 14 queries, 208 papers, ~20 read closely
Raw: scratchpad/scrape/papers.json (titles + abstracts). Abstract-level reading only.

## What the literature says about our exact failure (wrong majority / shared misreading)
- Verification Trap (2610.05170): when generator and verifier share a false premise, selection picks a wrong program even when a correct one is in the pool. Same-model verification cannot escape it. = our 3 unsolved cases.
- CoVerRL "consensus trap" (2603.17775) and Coding Triangle (2507.06138): model errors cluster (training bias); majority voting reinforces systematic errors; their fix is a stronger/independent verifier or a model mixture (we can't mix models).
- Semantic Voting (2605.08680): once inputs are diverse, the aggregation rule barely matters (MBR-exec ~ weighted ~ clustering). Matches our finding: soft-MBR is not magic.
- Functional clustering (2506.11021): largest-cluster mass is a calibrated confidence; abstain below a threshold. Supports "switch only when confident" (our veto).

## Ideas worth testing (new to our bench)
1. FLIP backward inference (2602.13551): reward = similarity between the instruction inferred from a response and the real instruction; tested with 13 small LMs, beats LLM-as-judge. For us: per behaviour group, the model writes the task the code solves (1 call), then compare to the real prompt (pairwise, both orders). Text-only version of the Coder-Reviewer signal we measured at AUROC 0.69 via MLX.
2. Interpretation-level choice (BeSpec 2607.02949, AssumptionMiner 2607.22898, ambiguity repair 2505.07270): make the reading explicit. When c0 and a proposal disagree on input x, ask the model to state in one sentence what reading of the spec each output implies, then pick the reading that matches the spec. Choosing between readings is easier than computing outputs.
3. Interpretation-diverse sampling (BeSpec, Orchid 2604.21505): sample solutions conditioned on different stated readings to break correlated errors. Running now (diverse.py).
4. Failure-mode-derived tests (CoSPlay 2605.23491, TCG 2612.05192): ask for likely failure modes of each solution idea, then inputs that would expose them; property-based tests as a second test type.
5. Metacognitive gating (2605.14186): a pre-solve "feeling of knowing" score to decide whether to spend calls at all.
6. Verify-Repair-Reselect (2609.19515): add repaired versions of winner and runner-up into the pool, then reselect under the same rule.
