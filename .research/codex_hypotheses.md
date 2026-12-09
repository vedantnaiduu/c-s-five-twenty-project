# Five hypotheses for small-model correction under unreliable self-tests

Read-only research, 2026-12-08. Repository branch: `final-project`. No experiments were run for this memo. All proposed effects are hypotheses, not measured results. All generation, checking, and repair roles use one frozen Ollama model; no fine-tuning, stronger teacher, reference implementation, or hidden test is available at inference time.

## Recommendation and scope of novelty

Build **dual bounded-oracle repair** first. Spend inference on an intentionally simpler executable specification for small inputs, and replace the original only after a conservative, independently validated differential witness. This changes the source of evidence and the algorithmic representation, rather than asking the same model to sound more certain about its own test.

The five methods below are new experimental combinations proposed for this project. I cannot establish worldwide novelty from a literature search. Differential execution, metamorphic testing, mutation testing, constrained patching, and diverse sampling are established. Each proposal names its narrower contribution and a direct ablation that could show it adds nothing.

Ranking for a one-week student project:

| Rank | Method | Reason for ranking | Hypothesized gain over keep-first, full unselected task set |
|---|---|---|---|
| 1 | Dual bounded-oracle repair | Simple alternative computation; interpretable failures; useful diagnostic even if null | +1 to +4 percentage points; central guess +2 |
| 2 | Metamorphic witness escrow | Avoids numerical expected-output invention; moderate implementation effort | +0.5 to +3 points; central +1.5 |
| 3 | Public-example trace repair with deterministic patch search | Strongest available oracle, smallest semantic jump; narrow coverage | +0.5 to +2 points; central +1 |
| 4 | Mutation-calibrated, code-blind test admission | Directly tests whether test-author reliability is locally measurable | 0 to +2 points; central +0.5 |
| 5 | Representation-transport consensus with incumbent veto | Cheap to prototype; weakest reason to expect independent errors | −2 to +2 points; central +0.25 |

These are subjective plausible gain ranges, not confidence intervals; negative outcomes are plausible for every method. For #5 in particular, the central prediction is weakly positive but I would not bet on beating keep-first. No credible proposal can promise that outcome before measuring selection errors.

## What the repository actually establishes

I read `CLAUDE.md`, `design/protocol.md`, `design/amendments.md`, `lab/agents.py`, `lab/prompts.py`, `lab/experiments.py`, `lab/followup.py`, `results/analysis.json`, `results/e4.json`, and `report/template.html`. I also checked `lab/model.py` to understand the model-switch implications.

* E1 broad false alarms: raw feedback retains correct code **88.5%** of the time, reflection plus output **66.7%**, and reflection alone **68.1%**; n=180 alarms, with three seeds averaged within each alarm. Thus the observed break rates are 11.5% versus 33.3%, and the reflection-plus difference is −21.9 points, CI [−28.0, −15.9].
* E1 broad real alarms: raw feedback fixes **13.5%**, reflection plus output **19.2%**, and reflection alone **18.6%**; n=111 on EvalPlus. The +5.7-point reflection-plus advantage is not supported after Holm correction (p=0.3516). Primary real alarms give 14.0% versus 20.9%, also unsupported. These are one-retry results on constructed alarms, not independent per-round probabilities for a natural loop.
* E2a primary: opinion flags 76.8% of false alarms and 82.2% of real alarms; execution voting flags 56.5% and 36.4%. Neither meets the preset 50%/25% bars. Opinion is biased toward calling tests wrong; “near chance” should not obscure that asymmetry.
* E2b primary: with at least two hidden-test-solving voters, 60/64 false-alarm runs are correctly flagged and 0/50 real-alarm runs are falsely flagged. With no solving voter, those counts become 18/91 and 42/60. Hidden solvability is unavailable at runtime. Unanimity is only 64.4% accurate versus 53.0% for split cases; the seed-one association is unsupported (p=0.3106). Agreement is not a certificate.
* E2c's exploratory fresh route fixes 39.5% of primary real alarms versus 20.9% for reflection, but also retains only 71.2% of correct answers versus keep-first's 100%. Built-case mixtures use m_hat=0.676 from GPT-4 MBPP logs, not this model's natural-loop correctness rate.
* The earlier natural-loop check has n=30: first 63.3%, plain 43.3%, checked 63.3% on EvalPlus. E4 has n=60: **53/60 first answers pass (88.3%), 43/60 plain pass (71.7%), and 53/60 checked and fresh pass (88.3%)**. Checked versus plain is +16.7 points, CI [3.3, 30.0], Holm p=0.09, so none of E4's registered comparisons is supported. Fresh versus first is zero, CI [−5.0, 5.0].
* E4 finds 60 alarms among 194 tried tasks from a pool of 204; 35 tried tasks have no parsed assert-style tests and one has repeated model errors. The checker clears alarms on 57/60, retains exactly the first code on 57/60, and fresh selection happens on only two. These percentages describe a selected self-test-failing subset, not all HumanEval/MBPP.

The harness explains part of the mechanism: test generation takes at most six parseable assert lines; reflection sees the implementation and test results; retry sees the old code and reflection. Fresh candidates see neither. The loop reuses tests, and checked loops remove tests after votes. A timeout/crash can count as agreement in built cases. The proposed methods never count crashes as semantic agreement and do not use absence of remaining tests as positive correctness evidence.

**Anchoring is a plausible explanation, not a separately identified causal finding.** Correlated model misconceptions, ambiguous specs, weak repair competence, and output truncation can also explain low repair rates. Proposed fresh-context and trace ablations must test the anchoring interpretation.

### The numerical hurdle

Let p be first-answer correctness; r the probability of correcting an initially wrong answer; d the probability of breaking an initially correct answer. Against keep-first:

`gain = (1 − p) r − p d`.

At E4's p=53/60, a 20% repair rate permits d below **2.64%**, merely to break even. For example, repairing 3 of E4's 7 wrong answers while breaking 1 of its 53 correct answers gives +2/60 = +3.33 points. This is an illustrative target, not a forecast count. A method that simply stops more often can beat plain Reflexion while failing the user's harder requirement.

## Shared evaluation and budget contract

**Primary population:** preselect unconditioned tasks from HumanEval+ and MBPP+ before generating any answers. Use official prompt-visible examples only; do not quietly give MBPP hidden evaluation tests to any arm. Record which examples are in each actual model prompt. Report each benchmark separately and a preregistered macro-average. Also report the self-test-failing subgroup, but do not screen until a desired number of alarms is found within a one-hour pilot.

**One final answer:** all internal searches return exactly one program, scored by full EvalPlus. This is final-policy pass@1, not oracle pass@k. Public examples and self-tests can influence selection; EvalPlus, hidden answers, and benchmark reference programs cannot. Offline oracle-union correctness is diagnostic only, never a selector.

**Same model:** pin the installed `qwen3.5:9b` digest, quantization, context, decoding/thinking setting, and Ollama version. Regenerate all arms on it. The saved 7B results are motivation, not a 9B control. `lab/model.py` currently verifies the old 7B digest and reads `message.content`; changing a model name alone would not be a valid migration. Validate parsing and measure the actual 9B latency before conducting a later implementation. This memo does not change that client.

**Budget B=10 calls per task per policy**, including initial generation and test writing. Shared prefix: initial code c0 (one call, temperature 0.2) and the existing self-test generation T (one call); the proposed selectors may ignore T's expected values. Plain Reflexion gets the existing maximum four reflection/retry pairs (eight more calls); keep-first returns c0 and uses one call, or two including the shared diagnostic test-writing cost. Keep-first is a deliberately cheaper policy under the same upper bound: do not claim equal actual spend with it. Every proposed method gets at most eight additional calls. Calls to repair malformed output and server retries consume the cap; exhausted budget means return c0. No invisible verifier calls.

Use the existing 300-token reflection / 900-token code limits as starting caps, at most 900 generated tokens per new call and 8,192 context tokens, counting any reasoning tokens against the actual resource accounting. Report total tokens and wall time as well as calls. Long helper outputs can break the user's 5–10 s/call assumption. Cap model-free execution at 15 seconds per task per experimental arm, with a bounded number of small tests and timeouts. Sandboxed batch execution should avoid thousands of process launches. Exceeding the execution cap means abstain, not a covert compute increase.

### A realistic one-hour pilot, repeated separately for each proposal

Each pilot uses **20 fixed tasks, 10 per benchmark**, chosen without correctness labels and reused across paired arms. Arms: keep-first, plain Reflexion, the proposal, and its one named ablation. Worst-case bill is **20 × (2 shared + 8 plain + 8 proposal + 8 ablation) = 520 model calls**. No screening calls are omitted. The four policies each individually satisfy B=10. Fresh proposals use temperature 0.6; other generations use 0.2, with fixed distinct seeds and fresh chats unless explicitly given context.

Four concurrent requests give 10.8–21.7 minutes at ideal 5–10 s latency. The repo measured only 2.4× throughput improvement rather than 4×: conservatively budget **18–36 minutes** of generation, 10 minutes of bounded local execution, 5 minutes of warmup/parsing checks, and the remainder for scoring. Run a request queue across tasks, respecting dependencies, rather than four entire sequential policy runs. If 9B latency exceeds the assumption, finish a preregistered prefix of tasks and report the shortfall; do not swap to easier tasks. This is a one-hour *run* after the small harness exists, not a promise to implement each method from scratch in that hour. Five such pilots are five separate one-hour runs.

For each method log eligibility, gate openings, candidate union correctness offline, wrong→right fixes F, right→wrong breaks D, and `(F−D)/20`. On 20 tasks each net success is five points; these pilots cannot establish the small expected effects. A zero-gate result diagnoses coverage, not proof of safety. Continue a method only if witnesses actually reach wrong answers and accepted replacements show promising precision. Negative net gain is a practical stop signal, not a powered statistical refutation.

For the week: choose one method after the pilot, freeze prompts and gates, and run an untouched task partition with repeated seeds. Treat task as the resampling unit, clustering seeds; test the winner against both keep-first and plain with paired tests and Holm across the two comparisons. If all five methods are promoted, correct across all ten comparisons instead. Report CIs and actual spend. If the benchmark was already inspected throughout this project, describe the new partition as held out from method tuning, not globally unseen or free from model pretraining contamination. A few-point gain may remain inconclusive at this scale.

## 1. Dual bounded-oracle repair

**Mechanism / hypothesis.** A model unable to write a reliable optimized algorithm may still write a direct enumerator on small inputs. Require two independently prompted exhaustive formulations to agree, then use their computed outputs to identify a concrete bug. The production replacement is synthesized from the spec and minimal witness without seeing c0, so it need not preserve c0's approach. The incumbent is changed only under asymmetric evidence, addressing both failure modes.

**Narrow novelty:** two deliberately different bounded specification computations, coupled to a conservative replacement rule and withheld input region. This is not a claim to invent differential testing. Unlike three production-solution votes, the helpers trade efficiency for simpler specification execution and have a declared limited domain.

```text
c0, T = shared_prefix(spec)                         # 2 calls
D = deterministic_small_domain_from_signature_and_public_examples()
# If no safe domain can be formed, return c0.
o1 = M(spec, D, "enumerate all legal candidates; direct predicate") # +1
o2 = M(spec, D, "independent exhaustive construction; no o1/code") # +1
if either helper fails public examples within D: return c0
Xdev, Xhold = seeded_disjoint_valid_inputs(D, max_total=128)
if any exception, timeout, or disagreement(o1, o2, Xdev+Xhold): return c0
w = first_input_where(c0 != o1, Xdev)     # deterministic size/lexicographic order
if no w: return c0
w = shrink_preserving_domain_and_two_oracle_disagreement_with_c0(w)
c1 = M(spec, w, o1(w), "fresh production implementation")        # +1
c2 = M(spec, w, o1(w), "different algorithmic family")           # +1
return first_by_fixed_order([c1,c2]) satisfying:
    all public examples AND all dual-oracle labels on Xdev+Xhold
otherwise return c0
```

Total at most **6 calls**. Do not feed withheld inputs to repair prompts or repair again after seeing their outcome. c1/c2 have a fixed priority before holdout scoring. Inputs must obey declared preconditions: no empty list, negative integer, or invalid Unicode assumption unless the prompt permits it. Domain extraction is deterministic and conservative; uncertain types imply abstention. Helpers emit executable bounded Python plus their domain, with exhaustive loops preferred over recurrences/greedy shortcuts. Syntactic diversity checks can reject identical helpers but cannot prove independence. Public examples outside D are not helper failures and do not validate those helpers.

**Example:** for a combinatorial maximum, one helper enumerates subsets then checks validity; the other enumerates valid structures then computes their objective. Neither copies the initial greedy routine. A minimized counterexample provides a computed expected value rather than a model-invented assertion.

**Closest prior work:** [CodeT](https://arxiv.org/abs/2207.10397) jointly uses model-generated programs and tests; [DiffCodeGen](https://arxiv.org/abs/2605.20473) fuzzes candidates, clusters behavior, and selects a largest-cluster medoid. The latter is particularly close. This proposal avoids majority selection and asks whether intentionally exhaustive small-domain helpers provide better evidence than ordinary candidate clusters. That distinction is a hypothesis, not a verified advantage.

**Falsification:** on a sufficiently large frozen evaluation, F≤D falsifies the practical improvement claim; an upper confidence bound ≤0 rules out a positive effect at that resolution. Mechanistically, reject the simpler-oracle premise if admitted dual-oracle outputs are as often wrong as ordinary voter outputs, or if fresh replacement repairs no more genuinely wrong incumbents than the ablation. Diagnose helper correctness offline against the reference only after selection is frozen. High agreement with low oracle correctness is failure, not reassurance.

**One-hour pilot:** the shared 20-task/four-arm design. Ablation: replace both exhaustive-helper prompts with ordinary fresh full-solution prompts, keeping all gates, input budgets, and candidate counts identical. Actual maximum 20×(2+8+4+4)=**360 calls**; the common 520 envelope allows server failures within individual caps. Measure coverage of D and witness precision first. A useful directional observation would be at least two initially wrong tasks receiving valid witnesses and no observed break; it is not sufficient evidence to declare a win.

**Predicted effect:** on unselected 9B tasks, central +2 points over keep-first, plausible +1 to +4 if helper coverage is useful. On an E4-like alarm population, central +3 points over keep-first; if the old plain gap persisted, approximately +20 points over plain. The latter arithmetic is conditional, not a prediction that 9B's baseline gap will be 16.7 points. A −3-point outcome is quite plausible if both helpers share an interpretation error.

## 2. Metamorphic witness escrow

**Mechanism / hypothesis.** Ask for relationships between executions instead of exact expected values: e.g., an explicitly order-insensitive count should remain unchanged under permutation. A relation can reveal a real bug even when the model cannot compute the answer for either input. Keep every relation and its spec justification in an “escrow”; reveal only a development witness to repair, then accept a replacement only on fresh relation instances. Replacement generation is blind to old source code.

**Narrow novelty:** paired independently constructed relations, preconditioned admission, and withheld metamorphic instances as an asymmetric incumbent-replacement test. Merely adding metamorphic tests would not be new.

```text
c0, T = shared_prefix(spec)                                      # 2
R1 = M(spec, "up to 3 relations: guard, transform, output relation, spec clause") # +1
R2 = M(spec, "independently derive relations; no code, T, or R1")  # +1
R = mechanically_match_same_relation_templates(R1,R2)
# Use a small fixed DSL: permutation-invariance, idempotence,
# stated scaling/equivariance, exact range/length constraints.
R = retain_well_typed_guarded_nonvacuous_relations_consistent_with_public_IO(R)
if R empty: return c0
A, H = seeded_disjoint_valid_relation_instances(R, max_total=64)
w = smallest_relation_violation(c0, A)
if no w: return c0
c1 = M(spec, w, "fresh algorithm satisfying stated relation")     # +1
c2 = M(spec, w, "alternative algorithm; do not patch old code")   # +1
return first([c1,c2]) that passes public examples and all R on A+H
otherwise return c0
```

Total **6 calls**. Template matching is syntactic after canonicalizing parameters, not a hidden LLM comparison. For public I/O checks, use only known source/follow-up pairs and single-output properties; lack of a known follow-up label is not counted as validation. Require at least one nontrivial checked public instance per admitted relation, otherwise abstain. Relations specify guards and numeric tolerances; do not apply permutation-invariance to order-sensitive tasks or idempotence to arbitrary transforms. A general-purpose proof of these relations is unavailable.

**Closest prior work:** [DeCon](https://arxiv.org/abs/2501.02901) filters assertions with generated postconditions validated on given examples. This proposal instead uses guarded cross-execution relations to create repair evidence and reserves fresh relation instances for acceptance. [Research on metamorphic testing for code repair](https://repository.tudelft.nl/record/uuid%3A32d0dc6c-bb90-477c-a82d-f356d72e3587) also examines transformations in repair evaluation; metamorphic reasoning itself is established. The claimed contribution is the acceptance policy under noisy self-tests, not the testing paradigm.

**Falsification:** admitted relations frequently reject correct reference behavior offline, or F≤D on the frozen set. The specific generalization hypothesis fails if development relation repairs do not survive new relation instances or EvalPlus better than the no-holdout ablation. Correct programs satisfying all relations do not establish that the relations are complete.

**One-hour pilot:** 20 tasks, four arms, at most **360 calls**. Ablation: same two relation-generation calls and fresh candidates, but accept using development instances alone. Count public-instance admission coverage; if almost no task qualifies, the approach cannot yield a useful full-set gain without weakening its key safeguard.

**Predicted effect:** central +1.5 points over keep-first on unselected tasks; plausible +0.5 to +3. On an E4-like subset, central +2 points over first / about +19 over plain if the original gap repeats. Coverage is likely below #1, especially when public examples are sparse. A shared false property can make the effect negative.

## 3. Public-example trace repair with deterministic patch search

**Mechanism / hypothesis.** When an answer already fails a prompt-visible example, there is strong evidence of a real bug without trusting a self-test. Restrict the search to a small trace-local patch grammar. The model localizes the problem and proposes a bounded edit *family*; a deterministic enumerator tries alternatives. This can escape an off-by-one or branch-direction anchor without demanding that the model rewrite the whole algorithm. It deliberately cannot repair arbitrary algorithmic misconceptions.

**Narrow novelty:** a public-oracle-only trigger, trace-local finite repair grammar, and behavior-preservation constraint, compared directly with unrestricted raw retry under the same budget.

```text
c0, T = shared_prefix(spec)                                      # 2
E = literal_prompt_visible_IO_examples()
w = first_failure(c0,E)
if no w: return c0
trace = bounded_python_line_trace(c0,w.input)
sites = M(spec,w,trace,"rank <=3 executed AST edit sites; no prose reflection") # +1
grammar = M(spec,w,trace,sites,
    "choose <=2 from fixed grammar: comparator flip, +/-1 bound,
     accumulator identity, boolean connective; no arbitrary new expressions") # +1
P = deterministically_enumerate_patches(c0,sites,grammar,max_patches=32)
# Derive no labels from self-tests.
S = deterministic_valid_probes_from_public_types(max_probes=32)
P = patches_passing_all(E) and changing_at_most_2_probe_outputs_from_c0(S)
return minimum_AST_edit_then_fixed_lexical_order(P), or c0
```

Total **4 calls**. The maximum-two-probe-change rule is a deliberately conservative heuristic, fixed before evaluation. It can preserve a bug, so include it in diagnostics rather than calling it a correctness check. Count probes with crashes as differences, not preserved outputs. Require the enumerator to yield one unique *observed behavior class* on E+S; if multiple classes remain, abstain. This uniqueness condition reduces arbitrary patch selection but does not certify generalization. Do not mine hidden tests or invent new expected outputs to resolve ties.

**Closest prior work:** [LDB](https://arxiv.org/abs/2402.16906) uses basic-block runtime state to localize debugging, while [Self-Debugging](https://arxiv.org/abs/2304.05128) uses execution/explanation for repair. This proposal substitutes bounded syntactic enumeration and a trusted trigger for free-form iterative rewriting. Finite mutation/patch search is established program-repair machinery; its combination with this abstention policy is the proposed experiment.

**Falsification:** no increase in public-example-failing tasks repaired on EvalPlus versus unrestricted retry, or accepted local patches break as many correct tasks as they fix. If most initially wrong programs pass every public example, the premise may work on eligible cases yet fail as a full-population strategy. The predicted aggregate gain is falsified by insufficient trigger coverage even if conditional repair precision is high.

**One-hour pilot:** 20 tasks, four arms, maximum **320 calls**: 2 shared +8 plain +2 method +4 ablation per task. Ablation: on the same public-example trigger, two raw retries and two fresh rewrites, no trace or patch grammar; accept the first public-example-passing candidate that meets the same probe-change and uniqueness constraints. Unused budget stays unused. The pilot may have zero eligible tasks; report that rather than selecting known broken examples to rescue the headline.

**Predicted effect:** central +1 point over keep-first, plausible +0.5 to +2 overall; higher conditional gains on eligible simple bugs. On E4-like alarms, central +1 point over first / roughly +18 over old plain. Public-example failures should be uncommon in strong 9B first answers; this limits upside. Rank #3 because its negative result would still cleanly separate poor bug evidence from poor repair search.

## 4. Mutation-calibrated, code-blind test admission

**Mechanism / hypothesis.** Evaluate whether this invocation of the test writer can identify known errors before trusting it to accuse c0. Generate tests without seeing c0, and require independent expected-value agreement plus evidence that the resulting suite detects simple known-fault controls. The controls are mutants of a fresh candidate that passes public examples; only mutations demonstrably failing at least one public example are labeled faulty. This validates fault sensitivity, not overall oracle correctness. The method is intentionally a test of whether that weak calibration helps at all.

**Narrow novelty:** within-task positive-control calibration combined with independently regenerated labels and selective fresh correction. Mutation adequacy alone is not test correctness and would not justify this method.

```text
c0,T = shared_prefix(spec)                                      # 2
b = M(spec,"fresh implementation; no previous code or tests")    # +1
if b fails public examples: return c0
U = deterministic_AST_mutants(b,max_mutants=12)
Ubad = only mutants demonstrably failing public examples
if fewer_than_3_distinct_mutants(Ubad): return c0
I = inputs_from(T) + deterministic_public_type_boundary_inputs(max_total=12)
L1 = M(spec,I,"compute expected outputs; no implementations or T labels") # +1
L2 = M(spec,I,"independent executable calculation for each output")       # +1
Tstar = exact_label_agreements(L1,L2), excluding crashes/invalid inputs
if any Tstar contradicts a public example: return c0
if b fails Tstar: return c0               # conservative calibration anchor
if Tstar kills fewer than 2/3 of Ubad: return c0
if c0 passes Tstar: return c0
c1 = M(spec, failing_IO(Tstar,c0),"fresh alternative implementation")      # +1
c2 = M(spec, failing_IO(Tstar,c0),"different approach")                    # +1
return first([c1,c2]) passing public examples and all Tstar, else c0
```

Total **7 calls**. “Independent executable calculation” returns bounded code whose outputs are evaluated, rather than simply a second prose verdict. Inputs are fixed before either labeling call. Set b and Tstar are mutually filtering, so the gate can favor a shared misconception: that is the principal risk. Three mutants are three distinct edits, not statistically independent fault types. Do not claim 2/3 is a calibrated probability or use offline reference correctness to bless b.

**Closest prior work:** [DeCon](https://arxiv.org/abs/2501.02901) is close on example-based assertion admission; [work measuring incorrect-code influence on test generation](https://arxiv.org/abs/2409.09464) motivates hiding code from the labelers. [Traditional criteria for detecting LLM-code bugs](https://arxiv.org/abs/2609.09315) studies mutation adequacy, which is a related but different question from oracle validity. This proposal tests the extra value of local positive controls, not whether mutation testing is new.

**Falsification:** after matching the accepted-test count, the mutation gate does not improve test correctness or downstream F−D over the ablation; alternatively it admits many tests encoding b's mistake. A low replacement rate with zero breaks is not success unless full-set pass@1 exceeds first. Offline, compare correctness of admitted and rejected tests against references, but never feed those labels back during the pilot.

**One-hour pilot:** 20 tasks, four arms, maximum **400 calls** (2+8+5+5 per task). Ablation: generate the same b, L1, L2 and candidates, require the same public consistency and b-passes checks, but omit the mutant-kill threshold. Calls and candidate opportunities are matched; execution differs only by bounded local controls.

**Predicted effect:** central +0.5 point over keep-first, plausible 0 to +2 overall. E4-like central +1 point over first / about +18 over old plain. I expect high abstention; a −2-point result is plausible if the controls merely reward a coherent wrong interpretation. Rank #4 because the weakest assumption closely resembles the repo's failed “model can validate itself” premise.

## 5. Representation-transport consensus with incumbent veto

**Mechanism / hypothesis.** Re-express the same computational task behind reversible interfaces to disturb memorized surface patterns. Bring solutions back to the original interface and compare their *executed* behavior. Replacement requires agreement across representations and an ordinary fresh solution, plus preservation of already passing public examples. The incumbent has a veto unless all three challengers agree against it on multiple inputs. This targets anchoring without a reflection or generated expected-output oracle, but correlated wrong consensus remains possible.

**Narrow novelty:** transport across mechanically reversible interfaces, followed by an asymmetric consensus rule that favors c0. Diversity of prompts and behavioral voting are established; the additional representation intervention must earn its cost.

```text
c0,T = shared_prefix(spec)                                      # 2
# Fixed invertible wrappers for supported pure functions:
# A: named-argument record input and tagged output record.
# B: reversed argument-order interface and singleton-wrapped output.
# Original full spec remains visible; wrapper contract is mechanically added.
gA = M(wrap_spec_A(spec),"fresh implementation")                 # +1
gB = M(wrap_spec_B(spec),"fresh implementation")                 # +1
c3 = M(spec,"fresh implementation")                            # +1
c1,c2 = mechanically_unwrap(gA,gB)
if any challenger fails public examples: return c0
X = deterministic_valid_inputs_from_public_types(max_inputs=64)
if fewer than 2 valid inputs where c1=c2=c3 != c0: return c0
if any challenger disagreement or crash anywhere on X: return c0
if any challenger violates a public example c0 passed: return c0
return c1  # fixed priority, not an evaluator-oracle choice
```

Total **5 calls**. Only pure functions with supported typed argument/value serialization and no identity-sensitive semantics qualify; otherwise abstain. Do not let the model invent supposedly semantics-preserving transforms. Wrapper equivalence is true by construction; representation diversity is not semantic independence. Generated test inputs may be used after stripping their expected values, but no vote is taken on malformed or out-of-domain inputs. Keep equal input counts and seeds in the ablation.

**Closest prior work:** [DiffCodeGen](https://arxiv.org/abs/2605.20473) already combines sampling/prompt diversity with behavior clustering. [CodeT](https://arxiv.org/abs/2207.10397) also selects by execution consistency. The proposed difference is the reversible-interface intervention and incumbent veto, not consensus. E2b's weak agreement signal is direct evidence against assuming this will work.

**Falsification:** transport does not increase the probability that the candidate union contains a correct answer, or its unanimous replacement cases are no more precise than ordinary fresh sampling. If most errors survive all wrappers, the anchoring intervention is superficial. Full-set F≤D defeats the practical claim even if candidate diversity increases.

**One-hour pilot:** 20 tasks, four arms, maximum **320 calls** (2+8+3+3 per task). Ablation: three ordinary fresh solutions, same seeds, same executable consensus gate and public examples. This is essential: a gain over plain alone could be ordinary resampling plus abstention, precisely the phenomenon already seen in E2/E4.

**Predicted effect:** central +0.25 point over keep-first, plausible −2 to +2 overall. E4-like central zero over first / around +17 over old plain if the veto mostly preserves c0. This is the least convincing path to the required double win; run it only if implementation is nearly free or the main project is about measuring error correlation.

## Weakest assumptions in the top pick

1. **Simpler code may still embody the same wrong spec.** Two enumerators can agree perfectly while both confuse strict versus non-strict inequalities, uniqueness, order, or empty-input semantics. Fresh chats and different enumeration directions do not make their errors independent. The repo's 18/91 versus 42/60 no-solving-voter pattern is a warning against treating agreement as truth. Public-example filtering catches only expressed distinctions.
2. **Small-domain validity may not transfer.** Length≤5 exhaustive checks can miss a large-input failure, overflow convention, or asymptotic timeout. A replacement may improve tiny cases while damaging production behavior. Withheld inputs protect against local witness memorization, not a shared finite-domain blind spot. The budget precludes proving the full specification.
3. **An executable oracle may be no easier than the task.** Some HumanEval/MBPP problems require semantic interpretation rather than search. “Brute force” does not simplify a string-format convention. Many tasks may have no safe deterministic input grammar; abstention protects the incumbent but removes the opportunity to improve it. Report aggregate gain including all these abstentions.
4. **The budget's valuable calls might be ordinary resampling.** Four extra calls could simply buy alternative implementations. If the ordinary-helper ablation performs equally well, the bounded-oracle story has not earned a contribution. Also compare against an eventual equal-budget best-of-N execution selector before claiming a general inference-efficiency advance.
5. **E4 leaves very little headroom and offers weak precision estimates.** Seven wrong answers cannot support a large gain without near-perfect selection. Zero breaks among 20 pilot tasks does not establish the required d<2.64%; even zero breaks among 53 correct answers leaves an approximate rule-of-three upper bound near 5.7%. The honest one-week result may be a useful negative finding or an interval too wide to establish superiority.

My strongest recommendation is therefore conditional: promote #1 only if the pilot shows useful oracle coverage and genuinely correct differential witnesses, then spend the week estimating **replacement precision and net task-level gain**, not adding more verbal reviewers. If it matches keep-first while beating Reflexion, report that as preservation, not successful self-correction.

## Practical one-week sequence

Day 1: implement the bounded-oracle path in a separate authorized experimental harness, verify actual 9B prompts/parsing, and run its one-hour pilot. Days 2–3: inspect only development failures and freeze domain rules, oracle prompts, replacement gate, and caps. Days 4–5: run the selected method, ordinary-helper ablation, plain Reflexion, and keep-first on the evaluation partition; include tasks without self-test alarms. Day 6: calculate paired F/D tables, task-clustered uncertainty, coverage, and tokens/time. Day 7: audit a random sample of admitted and rejected witnesses offline and write the result, including null results. Existing frozen designs would require a new amendment before an actual follow-up run; none is changed or executed here.
