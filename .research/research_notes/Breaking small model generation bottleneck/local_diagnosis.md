# Local diagnosis (our own data, Dec 9 2026)

All numbers are from the dev pilot (qwen3.5:9b, 82 EvalPlus-covered alarm tasks from the first 173 dev tasks). Hidden EvalPlus tests were used here ONLY for diagnosis, never for selection.

## 1. Why the check wrongly blocked correct switches (3 cases inspected)

Reconstructed each vote from the cached model replies.

| Task | Input asked | Reply problem | Effect |
|---|---|---|---|
| get_closest_vowel (KoS proposal correct) | `get_closest_vowel('yogur')` (fuzzed) | 3/3 replies hit the 700-token cap mid-reasoning, no ANSWER line | vote = None, switch blocked |
| same | `get_closest_vowel('Yogur')` (fuzzed) | 2/3 answered 'u' (correct), 1/3 cut off | vote = prop |
| remove_length (KoS proposal correct) | `remove_length('sin;gle', 3)` (fuzzed, outside the spec: ';' inside a word) | 3/3 cut off; model debated what a "word" is | vote = None, blocked |
| same | `remove_length('hello world?', 5)` | 3/3 correct | vote = prop |
| triangle_area (Reflexion proposal correct) | `triangle_area(0)` | 2/3 answered 0 (correct), 1/3 cut off | prop |
| same | `triangle_area(0.0)` | 3/3 answered `0`; program returned `0.0`; we compared repr strings, so '0' != '0.0' | vote = None, blocked |

Three mechanical causes, all fixable without new ideas:
1. Output cap (700 tokens) cut the reasoning before the ANSWER line; a cut-off reply counted as a vote against.
2. The inputs asked about were odd fuzzed inputs the spec does not define; the model reasons at length (and correctly finds them ambiguous).
3. Exact string comparison of values (int 0 vs float 0.0).

The one harmful switch the check approved (text_lowercase_underscore, Reflexion proposal) was different: 3/3 confident, wrong answers that matched the wrong program (shared misreading).

Raising the cap is expensive: with cap 4000, prediction replies run 2-4 minutes each (often 2,000-4,000 tokens), and some still hit 4,000 (the model loops). A blunt cap raise multiplies the plan's compute by roughly 3-5x.

## 2. What the "no correct candidate" tasks really are

33 alarm tasks had a wrong first answer; 11 had at least one correct fresh sample among 4 ("COVER"), 22 had none ("NONE"). For each, we ran c0 and the 4 samples on every literal EvalPlus test and looked at what fails.

| Category | Tasks | Count | Share of c0's hidden tests failed |
|---|---|---|---|
| A. Core misreading, refuted by the task's own docstring examples | intersection, generate_integers, is_simple_power | 3 | 38-100% |
| B. Core misreading, no example in the prompt refutes it | next_smallest (duplicates), list_split (every nth vs chunks), find_kth (index convention) | 3 | 19-100% |
| C. Missing domain knowledge (named sequence / formula) | is_woodall, cal_sum (Perrin), is_polite, find_Volume (prism), find_Index | 5 | 68-100% |
| D. Type / I-O convention (tuple vs list in or out, string format) | maximize_elements, find_min_diff, tuple_str_int, tuple_to_int | 4 | 97-100% |
| E. Spec-silent corner case or reference-implementation quirk (empty, zero, negative k, XOR quirk) | check_integer(''), search([]), find_length(''), triangle_area(0), min_k(k=-1), is_decimal('1'), max_run_uppercase | 7 | 2-57% |

Readings:
- Only 6 of 22 (A+B) are "misreadings" in the usual sense. Half (D+E, 11 of 22) are decisions the task text does not make; the hidden test encodes the reference solution's choice. All samples agree because the model has one default convention, not because it misunderstood.
- Several are near-misses: triangle_area fails 2 of 106 tests, check_integer 4 of 124, is_decimal 10 of 114; best samples for is_woodall and find_length fail 1 test.
- 3 of the 4 HumanEval NONE tasks fail the docstring's own examples, which are free ground truth. MBPP prompts here carry no examples.
- In the 11 COVER tasks, c0 often fails a small share (closest_integer 7.5%, remove_length 7.1%, is_Sum_Of_Powers_Of_Two 19%).

## 3. Probe: does the model understand more than it writes? (stopped at 11 of 33 tasks; preliminary)

For each wrong first answer, we took a hidden test it fails (median length), gave the model only the task text and the input, and asked for the output 3 times (cap 4000). The probe was stopped at 11 of 33 tasks to free the GPU for the Dec 10 experiments, which measure the same effect at full scale.

| Task | Any correct fresh sample? | Right answers (of 3) | Same as wrong code | Cut off |
|---|---|---|---|---|
| get_closest_vowel | yes | 2 | 0 | 1 |
| intersection | no | 2 | 1 | 0 |
| generate_integers | no | 0 | n/a (c0 timed out) | 3 |
| next_smallest | no | 3 | 0 | 0 |
| closest_integer | yes | 3 | 0 | 0 |
| check_integer | no | 0 | 3 | 0 |
| tuple_to_int | no | 3 | 0 | 0 |
| search | no | 0 | 0 | 0 |
| find_length | no | 1 | 0 | 1 |
| sum | yes | 3 | 0 | 0 |
| is_Sum_Of_Powers_Of_Two | yes | 3 | 0 | 0 |

The majority answer was right on 7 of 11. This includes next_smallest and tuple_to_int, where all 5 programs the model wrote were wrong. The misses are check_integer and search (rules the task never states; category E), generate_integers (every reply looped to the cap) and find_length (an empty-input corner). That fits the category split: understanding helps with misreadings, not with unstated rules.

## 4. Earlier pilot facts (for context)
- Ceiling: 11 of 31-33 wrong first answers have any correct sample at k=4; 12 at k=8.
- Restate-first prompt: coverage 4/14 vs plain 6/14 (union 8/14).
- KoS v2 (agreement proposes, prediction check disposes): 82 tasks 49 -> 53, 0 broken.
- Hybrid (KoS, else Reflexion output through the same check): next-42 27 = KoS 27 (one fix tuple_to_int, one break text_lowercase_underscore).
- Reflexion's 4 fixes and KoS's 2 fixes on the first 40 do not overlap.
