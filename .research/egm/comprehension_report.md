# EGM Stage 6: Comprehension test (egm-comprehension, plan only, no context)

## What this proposes
Reviewer paraphrase: replicate Reflexion with one 9B model (RP1), decompose its changes (RP2), and test Keep-or-Switch, which on a self-test failure samples 4 fresh solutions plus input-only tests, groups the 5 programs by outputs, and switches only when the first answer is alone and 3 of 4 fresh solutions agree; ~170 held-out alarm tasks; McNemar + Holm; E2 ablations at no extra cost.

## How the existing system works, per this document
Programmer / Test Writer (6 tests) / Reflector, up to 5 tries; EvalPlus primary, hidden tests secondary; earlier 7B result 33% vs 12% broken. The page did not explain the loop's call accounting.

## Findings (all addressed in the plan revision of Dec 8)
1. Major: switch rule not exactly defined (which program wins, "alone", "3 of 4", "most crash"). -> defined.
2. Major: blind resampling undefined. -> defined.
3. Major: "veto" / "blocked fix" undefined. -> defined in Terms line.
4. Major: Reflexion loop / 8-call cost unexplained. -> defined.
5. Major: 7B evidence underspecified. -> model and n added.
6. Major: "hidden tests" unexplained. -> defined.
7. Major: "tie with keep-first" reads as success. -> success criterion rewritten.
8. Major: "alarm" used before defined. -> defined in Terms line.
9-13. Nits: dev size, footprint comparison, terminology drift, MBR expansion, older model name. -> fixed where space allowed.
