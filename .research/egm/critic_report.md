# EGM Stage 7: Critic review (egm-design, egm-structural, egm-style)

| # | Sev | Source | Finding | Resolution in plan |
|---|---|---|---|---|
| K1 | Blocker? | structural | Page may overflow one Letter page | Rendered to PDF and trimmed until 1 page |
| K2 | Major | design, structural | No alternatives / non-goals | Added "Rejected alternatives" + "Not claimed" lines |
| K3 | Major | design | Cost used 15 s/call; real is ~25 s with 4 concurrent | Cost restated at 25 s/call (~24 h) with fallback trigger |
| K4 | Major | design | Held-out alarm count unverified; MBPP+ covers 355 of 397, HumanEval repo has 161 | Task count fixed to 516 EvalPlus-scorable tasks; alarm rate from pilot |
| K5 | Major | design, structural | Disjunctive success rule; no margin; Holm family mismatched | One primary test (KoS vs keep-first); secondary family with margin |
| K6 | Major | design | "same-budget" overstated; veto not isolated | KoS vs plurality (same pool) in confirmatory family; Reflexion comparison called whole-policy |
| K7 | Major | design | Blocked fix misdefined | Blocked only if some fresh solution passes EvalPlus |
| K8 | Major | design, structural | Grouping/tie/input rules unspecified; plan vs brief disagree | Rules frozen in plan (full normalised outputs, timeout=crash, fresh process, empty -> keep, ties -> keep, failing self-test inputs only) |
| K9 | Major | design | Format fixes may count as real fixes | Flips tagged format vs content |
| K10 | Major | structural | Method buried in RQ paragraph | Separate "KoS method" block |
| S1-S4 | Major | style | Overclaims (reproducible, "stops", "cannot copy its mistake"), dev size missing | Calibrated wording; dev size stated |
| N | Nit | all | Duplicates, citations (MBR-exec arXiv:2204.11454), audit categories, sandbox detail | Applied where space allowed |
