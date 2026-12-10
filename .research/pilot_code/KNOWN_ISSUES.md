# What the pilot experiments were doing wrong

These are problems we found in our own pilot code and design. Each entry says how it was found, what it did to the numbers, and whether it is fixed. Dev split only.

## Problems that changed results

### 1. Replies were cut off by the token limit (fixed Dec 10)
- **Found by:** reading the cached replies behind each vote (`analysis/diag_block.py`).
- **What happened:**
  - Code replies were capped at 900 tokens and question replies at 700. The model sometimes "thinks out loud" in comments or reasoning and hit the cap mid-answer.
  - A cut-off question reply has no `ANSWER:` line, and it was counted as a vote against switching.
- **Effect on the numbers:**
  - KoS v2 wrongly blocked 2 correct switches: get_closest_vowel and remove_length.
  - 2 of KoS v2's 4 "fixes" were only replacing first answers cut off mid-program, which could not run.
  - 6 of Reflexion's final outputs on the first 40 were cut off. 2 of them (remove_lowercase, minSubArraySum) are among Reflexion's 7 broken correct answers there. So the cap also made the Reflexion baseline look worse.
- **Fix:**
  - Every reply now gets up to 4000 tokens.
  - A reply that still hits the limit is re-asked with a new seed, up to 2 times.
  - After that, it counts as "no answer", never as a vote.
  - All arms, including Reflexion, are being rerun under this rule (`rerun3k.py`).
- **Side effect:** with no cap, replies take 2-4 minutes each. Our own question prompts now ask for brief reasoning.

### 2. The check asked about inputs the task does not define (fixed in `exp3.py`, arm e1)
- **What happened:** the questions used the shortest inputs where the two programs differ, and these were often random "fuzzed" variants. Example: `remove_length('sin;gle', 3)`, where the task never says whether `;` splits words. The model reasoned at length, or correctly found it ambiguous.
- **Effect:** wasted questions and cut-off replies, and part of the remove_length block.
- **Fix:** questions now use only in-spec inputs: the model's own test inputs, the inputs of its failing self-tests, and the task's docstring examples. Fuzzed inputs are still used to propose a candidate, never to question the model.

### 3. Values were compared as text (fixed in `exp3.py`, arm e1)
- **What happened:** the model's answer and the program's output were compared as Python repr strings, so `0` did not match `0.0`.
- **Effect:** blocked the correct Reflexion switch on triangle_area in the hybrid test.
- **Fix:** values are parsed and compared with int/float tolerance. Lists and tuples are still treated as different, because Python treats them as different.

### 4. Same-model checks cannot catch a shared misreading (not fixable by plumbing)
- **What happened:** on text_lowercase_underscore, the model predicted the wrong output 3 out of 3 times, matching Reflexion's wrong code, and the check approved the switch.
- **Status:** this is a limit of using one model (see arXiv 2610.05170). The docstring-example gate (arm e2) and the answer key (arm e3) partly address it. Tasks with no examples stay exposed.

### 5. "No correct sample" was read as "the model misunderstood" (corrected Dec 9)
- **What happened:** we said the model "anchors on a wrong reading" whenever all fresh samples were wrong.
- **What was actually true:** of 22 such tasks, only 6 are misreadings. 11 are rules the task never states, where the hidden test expects the reference solution's choice. 5 need knowledge the model lacks (`analysis/taxonomy.py`, `analysis/failfrac.py`).
- **Consequence:** methods that only diversify the reading cannot help the 11 unstated-rule tasks. We decided not to target those with benchmark-specific conventions, because that would be fitting the benchmark.

### 9. The e1 "fixed" check lost switches (found Dec 10)
- **What happened:** e1 used a shorter question prompt and redrew missing answers, requiring 2 matching valid answers out of up to 6 draws. On rounded_avg and replace_list, one question never reached that majority (`votes ['prop', None]`), so e1 refused switches that the Dec 9 rule made.
- **Effect:** e1 scored 2 below kos on the judging split and failed its pre-registered bar. Tolerant number comparison and in-spec inputs gained nothing that the cut-off fix had not already gained.

### 10. Answer-key selection trusts a shared misreading (found Dec 10)
- **What happened:** e3 builds expected outputs from the same model. On text_lowercase_underscore and sort_array the key agreed with a wrong candidate and outvoted a correct first answer.
- **Effect:** 2 broken answers across 84 tasks, 1 on the judging split. This is issue 4 again, in a new form.

## Problems with how we evaluated

### 6. Too many designs tried on the same 40 tasks
- About 10 designs were compared on the same first 40 dev tasks, so the best of them is likely to look better than it is.
- The next 42 tasks were kept for checking, but they have now been used for two checks (KoS v2 and the hybrid).
- The Dec 10 experiments are judged on the "rest" split with criteria written in advance. The final claim must come from the 358 held-out tasks.

### 7. The restate-first run used a different 40 tasks
- `diverse.py` took the first 40 tasks alphabetically, not the original first 40 in hashed order.
- Its coverage numbers (plain 6/14, restate 4/14) are therefore on a different task set. They should not be compared directly with other first-40 numbers.

### 8. Probe counting bug
- `probe.py` counted a missing prediction as "same as the wrong code" when the wrong code also produced no value (generate_integers).
- The summary table in `research_notes/.../local_diagnosis.md` marks that row "n/a".

## Engineering problems that did not change results

- **Exact-output grouping with fuzzed inputs** split correct programs that differ only on out-of-spec inputs. Fixed by soft agreement (`softmbr.py`).
- **Dropping inputs where most programs crash** hid correct groups when most samples did not compile. Fixed by dropping non-compiling programs first.
- **Import side effects:** `softmbr.py` runs a parameter sweep when imported. `diverse.py` did the same until it was wrapped in a main guard. Copy functions rather than importing these.
- **Running several model jobs at once** slowed every call (Ollama is serial). Runs are now chained one after another.
