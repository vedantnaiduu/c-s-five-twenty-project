# Limits and repair of same-model verification for code (qwen3.5:9b, one model, all roles)

Setup being analysed: a switch check that replaces c0 with a proposal only if, on the 2 shortest disagreement inputs, the model (seeing only the task text) predicts the return value with a strict majority of 3 samples (T=0.7), and both accepted values match the proposal. Observed: (a) correct switches blocked, mostly because predictions hit the 700-token cap and because inputs were odd fuzzed ones outside the spec (e.g. `remove_length('sin;gle', 3)`); (b) one wrong switch approved because the model misread the spec the same way 3/3 times (a shared misreading).

## Q1. Self-verification of small models: majority-vote thresholds, calibration, abstention, adaptive or sequential sampling

### Takeaway
The literature agrees that self-verification gives the smallest gain of any verifier pairing, and that it fails toward over-acceptance of the model's own kind of answer. Majority agreement measures how stable an answer is, not whether it is correct. Adaptive sampling with a Beta stopping rule cuts samples but cannot fix errors the model makes consistently. In our check, a vote of n=3 with "≥2 of 3 on each of 2 inputs" is both too strict when answers are lost to truncation and too lenient when the model errs consistently.

### Cited Findings
- **Self-verification is the weakest pairing.** Across 37 models from 7 families, "self-verification yields little verifier gain across all tasks", and cross-family verification is often the most beneficial. Verifier gain is defined as precision − solver accuracy, and it "strongly predicts actual rejection sampling gains". — [When Does Verification Pay Off?, arXiv:2512.02304](https://arxiv.org/html/2512.02304)
- **Same-model verifiers over-accept.** Verifiers are biased toward accepting incorrect solutions in self-verification and intra-family verification. The more similar the solver and verifier solution distributions (by embedding cosine similarity), the more false accepts occur. Reasoning post-training raised the false positive rate and lowered self-verification gain for both Qwen families (Qwen2.5 and Qwen3). The authors recommend avoiding strong reasoning models as their own verifiers and preferring a verifier that "thinks differently". — [arXiv:2512.02304](https://arxiv.org/html/2512.02304)
- **Which tasks are easier to verify.** Logic and math tasks (AIME, GSM8K, 3SAT, Sudoku) showed higher verifier gains than knowledge-recall tasks. The paper has no code benchmarks. Models ranged from 0.5B to 72B, with no separate small-model analysis. — [arXiv:2512.02304](https://arxiv.org/html/2512.02304)
- **Self-consistent errors.** These are errors where the model "repeatedly generate[s] the same incorrect response across multiple stochastic samples". As models grow, inconsistent errors decline while self-consistent errors "stay stable or even increase". All four families of detection methods tested struggle with them. The authors' fix is a cross-model probe that fuses hidden states from an external verifier LLM. — [Too Consistent to Detect, arXiv:2505.17656 (EMNLP 2025)](https://arxiv.org/abs/2505.17656)
- **The consensus trap.** Majority-vote pseudo-labels lead to collapsed output diversity, "causing the model to confidently reinforce systematic errors". CoVerRL trains one model to alternate between generator and verifier roles and raises self-verification accuracy "from around 55% to over 85%". It outperforms label-free baselines by 4.7 to 5.9% on math. This requires RL training, so it is not a prompt-level fix. — [CoVerRL, arXiv:2603.17775](https://arxiv.org/abs/2603.17775)
- **Correlated errors across models.** Model errors are highly correlated both within and across families, which violates the independence that majority voting assumes (unreviewed preprint). — [Consensus is Not Verification, arXiv:2603.06612](https://arxiv.org/pdf/2603.06612) (seen in search results only, not read in full)
- **Calibration from sample consistency.** Confidence can be computed from samples by agreement, entropy, or first-minus-second distance (FSD). Agreement alone "only relies on the most popular answer" and cannot tell some distributions apart. Larger sample sizes, explanations, and scale improve calibration, while instruction-tuning makes it harder. — [Calibrating LLMs with Sample Consistency, arXiv:2402.13904 (AAAI 2025)](https://arxiv.org/abs/2402.13904v1)
- **Adaptive-Consistency mechanics.**
  - It stops sampling once a Beta-posterior criterion says the current majority is ≥0.95 likely to remain the majority.
  - It warns that plain majority "could halt instantly if the first two answers match", while Beta keeps sampling.
  - Max samples were 40 for reasoning tasks and 100 for HumanEval and MBPP.
  - On code it used 2.4× fewer samples with +0.4 accuracy.
  - Its confidence measures stability of the majority, not correctness. It "is anticipated to fail where Self-Consistency fails".
  - [Adaptive-Consistency, arXiv:2305.11860](https://ar5iv.labs.arxiv.org/html/2305.11860)
- **Stopping rules and confidence filtering.** Later work argues that stopping rules alone save tokens without changing the voted answer (CASE, Findings of EMNLP 2026), or replaces count-based stopping with a reliability-aware rule (ReASC, up to 70% lower cost on GSM8K with Gemma-3-4B-it). — [ReASC, arXiv:2601.02970](https://arxiv.org/html/2601.02970v1); [CASE, ACL Anthology 2026.findings-emnlp.1983](https://aclanthology.org/2026.findings-emnlp.1983/) (both from search results only)
- **Shorter chains are more accurate.** Within a question, shorter sampled reasoning chains are up to 34.5% more accurate than the longest one. short-m@k, which takes the first m chains to finish, beats majority voting at all compute budgets. Longer chains involve more backtracking. — [Don't Overthink it, arXiv:2505.17813](https://arxiv.org/abs/2505.17813v2). LLMs also overthink simple problems. — [arXiv:2505.00127](https://arxiv.org/html/2505.00127v1)
- **Self-correction needs external signal.** "No prior work shows reliable evidence of successful self-correction with in-context learning" on general tasks. Self-correction works when "reliable external feedback is available", and the bottleneck is feedback generation. The survey also cites negative results that LLMs cannot self-correct (Huang et al. 2024, arXiv:2310.01798) or even self-detect mistakes. — [Kamoi et al., TACL 2024, arXiv:2406.01297](https://arxiv.org/html/2406.01297v1)
- **Output prediction is hard for 7B models.**
  - On CRUXEval output prediction with CoT, Qwen2.5-Coder-7B scores 56.0 and DeepSeek-Coder-6.7B 41.0. — [Seed-Coder, arXiv:2506.03524](https://arxiv.org/pdf/2506.03524)
  - GPT-4 with CoT reaches 81.9. CoT hurts many individual samples, and Code Llama 13B gains nothing from it. — [CRUXEval, arXiv:2401.03065](https://arxiv.org/abs/2401.03065)
  - Caveat: CRUXEval predicts outputs from code, whereas our oracle predicts from the spec. These numbers are a proxy for how often a ~7-9B model mis-simulates.

### Inferences
- **The arithmetic of our rule.** Let p be the chance that one sample yields the right value and a parseable ANSWER line.
  - A strict majority of 3 accepts with probability 3p² − 2p³.
  - Requiring 2 inputs squares that: (3p² − 2p³)².
  - At p=0.8 that is 0.896² ≈ 0.80. At p=0.7 it is 0.784² ≈ 0.61. At p=0.5 it is 0.25.
  - Truncation at the token cap counts as a wrong vote, so it directly lowers p. That explains (a).
- **What the rule cannot do.** When the model's error is shared (it outputs the same wrong value w with probability r ≥ 0.8), accept probability is ≈ (3r² − 2r³)², which is high. A proposal produced by the same misreading outputs exactly w, so the check approves it. That explains (b). More samples, or a stricter threshold on the same prompt, cannot fix (b), because the error is self-consistent (arXiv:2505.17656, 2512.02304, 2610.05170 "coupled scaling provides limited recovery").
- **(a) and (b) are separate problems.** (a) is a variance and parsing problem: fix it with adaptive sampling, a larger cap, in-spec inputs, and treating a non-answer as abstention rather than a vote against. (b) is a bias problem: fix it by changing the evidence channel (Q3). Tightening n or the threshold trades (a) against nothing useful for (b).
- **Suggested vote design (our inference, not from a paper).**
  - Count truncated or unparseable samples as abstentions and draw a replacement sample.
  - Sample sequentially, up to 5 to 7 samples per input, and stop early on 3/3 agreement (the Adaptive-Consistency/Beta style).
  - Accept a value when it leads the runner-up by ≥2 valid votes, or when FSD (top-1 share minus top-2 share) passes a threshold. This is an SPRT-like rule: easy inputs cost 3 samples and contested ones get more.
  - Choose the threshold on the logged dev cases by plotting false accepts against false rejects. Because harmful switches cost more than missed fixes, weight false accepts higher (for example 3:1).
- **Prefer short answers.** Given short-m@k, a cheap improvement is a direct-answer prompt ("predict the return value; give a brief justification, then ANSWER:"). It is better than long CoT, because long chains on small models correlate with errors and with truncation.

### Gaps
- I did not fetch the Early-Stopping Self-Consistency (ESC) paper (Li et al. 2024, believed to be arXiv:2401.10480). It uses a window-based stopping rule, so its details are unverified here.
- I found no paper that calibrates majority vote specifically for LLM output prediction (CRUXEval-style) at n=3, or that applies a formal SPRT to LLM votes. The SPRT suggestion above is my inference.
- 2512.02304 includes no code tasks. Its findings transfer to code by analogy only.

## Q2. How to choose disagreement inputs

### Takeaway
Inputs should satisfy the spec's preconditions and look like the docstring's examples. Among those, pick the ones that best split the candidates, then the shortest. Fuzzed inputs that violate implicit preconditions ask the oracle a question the spec does not answer. They produce long, unstable reasoning, and they can block correct switches whose only difference from c0 is undefined behaviour.

### Cited Findings
- **EvalPlus filters invalid inputs.** EvalPlus (whose type-aware mutation our fuzzer resembles) annotates each task with program contracts, i.e. "preconditions over the function arguments", to "filter out invalid inputs". Mutants that violate them "could lead to undefined behavior during testing". The basic mutations include x±1 for numbers. — [EvalPlus, arXiv:2305.01210](https://arxiv.org/pdf/2305.01210)
- **TiCoder ranks tests by how they split candidates.**
  - The score is min(|G⁺|, |G⁻|) / max(|G⁺|, |G⁻|), preferring tests whose split ratio is "closest to 1".
  - Crashes are treated as precondition violations and ignored.
  - Its own example shows the failure mode: the top test for `zero_count` had 8 pass / 11 fail / 61 crash. The user answered UNDEFINED, so nothing was pruned.
  - With 1 query, the TiCoder-Output variant (the user supplies the expected value, as our oracle does) raises MBPP pass@1 from 49.16 to 77.00 (text-davinci-003), and to 83.75 within 5 queries. PassFail stays within 9% of Output.
  - [TiCoder TSE version, arXiv:2404.10100](https://arxiv.org/html/2404.10100v2); original [arXiv:2208.05950](https://arxiv.org/abs/2208.05950v2)
- **ClarifyGPT treats disagreement as ambiguity.** It samples n solutions and runs them on generated inputs. If outputs differ, the requirement is flagged as ambiguous and a clarifying question is generated, rather than a winner being picked. GPT-4 MBPP-sanitized pass@1 rises from 70.96% to 80.80%. — [ClarifyGPT, arXiv:2310.10996](https://arxiv.org/abs/2310.10996v1)
- **Shared premises skew verifier tests.** A false premise in the task (e.g. "input is sorted") lowers the share of verifier-written tests that use premise-violating inputs, by 9.6 to 18.9 pp across Qwen2.5-Coder 7B/14B/32B. — [Verification Trap, arXiv:2610.05170](https://arxiv.org/html/2610.05170)

### Inferences
- **Out-of-spec inputs.** `remove_length('sin;gle', 3)` is an input where the spec is silent (a "crash/UNDEFINED" case in TiCoder terms). Disagreement there is often not evidence about correctness at all. Out-of-spec inputs should be (i) excluded from oracle queries, or (ii) allowed to give a third verdict, "spec does not say", which counts as neither for nor against. Our current rule turns spec silence into a block.
- **Pipeline (our proposal).**
  1. Have the model write an `is_valid_input(args)` precondition from the spec once per task, the nl2postcond-style precondition counterpart of EvalPlus contracts, and keep only inputs it accepts. Also check that all docstring example inputs pass it, a cheap sanity check on the precondition.
  2. Rank the remaining disagreement inputs by similarity to the docstring examples (same types, similar lengths, same character classes).
  3. Prefer inputs from model-written calls or failing self-tests over mutants.
  4. Only then take the shortest.
  5. Optionally prefer inputs where c0 and the proposal differ in a way that is easy to simulate.
- **Many candidates.** If there are more than 2 candidates, TiCoder's balanced-split score chooses the most informative query. With exactly two programs, every disagreement input splits them, so typicality and brevity should break ties.
- **Fewer queries.** Because Output-style feedback is strong even at 1 query (TiCoder), one well-chosen in-spec input may beat 2 odd ones. That would cut the squaring penalty from Q1.

### Gaps
- I found no study comparing spec-conformant and fuzzed inputs as LLM oracle queries for accuracy or reasoning length. The claim that fuzzed inputs lengthen reasoning comes from our own observation and the overthinking literature, not from a direct study.
- TiCoder's text reports gains (45.73% vs 45.97%; 38.55 vs Table IV's 83.75) that do not match each other. Check the published TSE version before quoting.

## Q3. Catching a shared misreading with the same model

### Takeaway
Every 2024-2026 source we found says the escape is to decouple the evidence: use a signal that does not pass through the same reading of the spec. With one model, the only fully decoupled signal is the docstring's own example outputs, which are ground truth executable by both programs at zero LLM cost. Partly decoupled signals come from changing the question asked: preconditions and postconditions or properties, a premise-agnostic robustness audit, and "which spec clause justifies this output". More votes on the same question do not help.

### Cited Findings
- **Coupled scaling fails.** In the Verification Trap paper, scaling verifier tests from T=5 to T=30 changes Trap@64 by only −0.40 to 0.00 under a false premise. Extra tests (+0.97), width (−0.36) and regeneration (+0.67) give "limited recovery". — [arXiv:2610.05170](https://arxiv.org/html/2610.05170)
- **Decoupled channels work.** In the same paper (Qwen2.5-Coder-7B, HumanEval+, selected 77.03, oracle 89.86), the robustness auditor gets 81.76 and auditor scaling 82.43. Even an auditor that sees the false premise gets 80.41, so the gain comes mainly from asking a different question, not from removing the premise. Decoupled methods add +2.08 to +5.40 on HumanEval+ and +2.66 to +3.33 on MBPP. — [arXiv:2610.05170](https://arxiv.org/html/2610.05170)
- **Better self-verification needs training.** CoVerRL shows that a single model can be trained into a much better verifier of itself (55 to 85% verification accuracy) by alternating roles. This needs RL, not prompting. — [arXiv:2603.17775](https://arxiv.org/abs/2603.17775)
- **Cross-model evidence fixes self-consistent errors.** Both papers fix self-consistent errors with evidence from a different model, because those errors "differ from one LLM to another". — [arXiv:2505.17656](https://arxiv.org/abs/2505.17656); [arXiv:2512.02304](https://arxiv.org/html/2512.02304). This is not available under our one-model constraint, so we need decoupling by task framing rather than by model.
- **Postconditions from natural language (nl2postcond).** LLM-generated postconditions are "generally correct". They discriminated real Defects4J bugs in 70 buggy methods (64 bugs, 12.2%), with GPT-4 discriminating up to 47/525 (9%). Its motivating example generates two postconditions for the two readings of an ambiguous docstring. — [nl2postcond, arXiv:2310.01831 (FSE 2024)](https://arxiv.org/abs/2310.01831v2). A follow-up notes that single-shot generation is a limitation, and reports +26.1% correctness over nl2postcond with iterative refinement. — [SpecMind, arXiv:2602.20610](https://www.arxiv.org/pdf/2602.20610)
- **Round-trip correctness (RTC).** Code is described in natural language, regenerated, and compared, which gives an unsupervised signal that correlates with HumanEval metrics. — [RTC, arXiv:2402.08699 (ICML 2024)](https://arxiv.org/html/2402.08699v2)
- **Disagreement as ambiguity.** ClarifyGPT treats disagreement as ambiguity to resolve, not a vote to win. — [arXiv:2310.10996](https://arxiv.org/abs/2310.10996v1)

### Inferences (concrete mechanisms, ranked by how decoupled they are)
1. **Docstring-example gate (ground truth, no LLM).**
   - Parse `>>>` and "Example:" pairs from the task text and execute both c0 and the proposal on them.
   - Veto any switch to a proposal that fails an example c0 passes.
   - This is the only same-model-free evidence and should be checked first. A shared misreading that contradicts an example is caught for free.
   - Limitation: many HumanEval/MBPP misreadings are consistent with the examples, which is exactly why they happen.
2. **Example-anchored oracle (does the model's reading agree with the spec's examples?).**
   - Before trusting the model's predictions, ask it to predict outputs for the docstring examples with the answers hidden, using the same prompt and sampling.
   - If it mispredicts a known example, its reading of this task is unreliable. Abstain: keep c0, or mark the case unverifiable.
   - This calibrates the oracle per task against ground truth, a mini TiCoder-Output with the spec as the "user".
   - A variant asks it to predict a metamorphic neighbour of an example (e.g. the example with one element added), where the change in output is reasoned locally from a known anchor.
3. **Change the question, not the sample count (the decoupling principle from 2610.05170).**
   - (a) **Property check.** Ask the model for 2-3 postconditions or properties from the spec, nl2postcond-style (e.g. "output length ≤ input length", "every kept word has length ≠ k", "result is a subsequence of the input"). Execute them on both programs' outputs over the in-spec inputs. Switch only if the proposal satisfies all properties that c0 violates, and violates none that c0 satisfies. Properties are written without seeing either program, so they partly avoid "the proposal looks plausible" anchoring. They are also cheaper to get right than full output prediction.
   - (b) **Robustness audit.** Ask a premise-agnostic auditor prompt (2610.05170 §S4.5 style) whether the proposal relies on an assumption the spec does not state.
   - (c) **Clause citation.** Require the predicted value to come with the quoted spec clause that determines it. Reject votes whose clause does not mention the behaviour in dispute. This counters confident readings built on nothing in the text.
4. **Contrastive two-sided prompt (debate-lite).**
   - Show the model the input with both candidate outputs (c0's and the proposal's), randomised as A/B. Ask which one the spec requires, quoting the clause, or "spec does not decide".
   - Run it with both orderings to cancel position bias, and require agreement with the free-prediction vote.
   - Free prediction and forced choice fail differently: forced choice exposes the alternative reading the model did not generate.
   - We found no paper measuring this for code output prediction, so it is an untested hypothesis.
5. **Re-reading under a different representation.**
   - Paraphrase or restate the spec (e.g. have the model rewrite it as a numbered list of rules, or translate it into a reference implementation in a different style), then predict from the restatement.
   - This is RTC-like. It only decouples if the restatement is checked against the examples (mechanism 2). Otherwise the misreading propagates.
6. **Treat disagreement as ambiguity (ClarifyGPT).**
   - When c0 and the proposal disagree and the oracle's answers split, or it says "spec does not decide", conclude ambiguity and keep c0 (the conservative default) rather than voting.
   - This reduces harmful switches without adding false blocks on clear cases.
- **Decision rule to evaluate (our inference).**
  1. Example gate: veto if the proposal breaks an example.
  2. Example-anchored calibration: abstain if the model mispredicts any example.
  3. Property check: veto if the proposal violates a property c0 satisfies.
  4. Adaptive vote on 1-2 in-spec, typical inputs, with truncation counted as abstention.
  - This makes (a) less strict, through fewer, in-spec inputs and abstention instead of block. It adds two decoupled vetoes against (b).
- **Expected ceiling.** The Verification Trap results suggest decoupled channels recover only part of the oracle headroom (about 42% at best there). Expect remaining false accepts whenever the misreading is consistent with every example and every property the model writes.

### Gaps
- I found no paper that evaluates debate or forced-choice A/B prompts for code output prediction with one small model. Mechanisms 4-5 are untested hypotheses.
- The paper's prompts for the 2610.05170 auditor are in appendix §S4.5/§S5.3. I have a summary of their content, not the verbatim text.
- No source quantifies how often HumanEval/MBPP misreadings are consistent with all the docstring examples. That number sets the ceiling of mechanism 1 and should be measured on our logs.

## Q4. What 'The Verification Trap' (2610.05170) and related 2025-2026 work conclude, and the proposed escape routes

### Takeaway
When the generator and verifier share a premise (a false belief about the task), the verifier's evidence is blind exactly where the generator cuts corners. The selector then picks wrong candidates even when a correct one is in the pool. Scaling the same coupled verifier does not help. Decoupled evidence, through premise-agnostic auditors, clean verifier prompts, and provenance priors, recovers part of the loss, and the risk is predictable without gold labels.

### Cited Findings
- **Paper and setup.** "Verification Trap: Understanding Test-Time Selection Failures under False Premises in Code Generation", He, Wang, Meng, Gao, Li, arXiv:2610.05170 (Oct 2026, EMNLP 2026).
  - Benchmarks: HumanEval+, MBPP, LiveCodeBench.
  - Models: DeepSeek-Coder-6.7B, Qwen2.5-Coder-7B/14B/32B, GPT-4o-mini.
  - N=64 candidates per task, with a localized false premise inserted in the task text.
  - The definition: "the generator produces premise-consistent shortcuts, while the verifier supplies evidence that fails to expose them."
  - [arXiv:2610.05170](https://arxiv.org/abs/2610.05170)
- **Effect sizes.**
  - Pass@1 falls by 12.8 to 16.3 pp (e.g. Qwen-14B HumanEval+ 84.78→68.81).
  - Selected@64 falls by 8.43 pp pooled (p<0.0001, 11/11 cells).
  - Trap@64, where a correct candidate is in the pool but the selector picks a wrong one, rises by 4.31 pp pooled. Example: Qwen-32B HumanEval+ 4.73→12.00. Only 4/11 cells are individually significant.
  - [arXiv:2610.05170 HTML](https://arxiv.org/html/2610.05170)
- **Escape routes.**
  - (1) A clean verifier prompt, with the premise removed from the verifier input only, lowers Trap@64 by 2.86 to 7.86 pp.
  - (2) A premise-agnostic robustness auditor: JSON scores for unjustified assumptions such as ordering, uniqueness, non-emptiness and positivity, premature commitment, and local shortcuts, combined with the verifier score. It scores +4.73, and auditor scaling across several perspectives +5.40.
  - (3) A source-aware prior: a no-LLM rule that prefers regenerated candidates within a 0.2 near-tie band, scoring +4.05.
  - (4) A gold-free trap-risk predictor on verifier-visible features, with AUROC 0.846, used to apply the fixes only on high-risk tasks.
  - The paper's conclusion: recovery depends on "changing the final evidence channel, not on adding more computation within the original loop". The auditor is called a "proof-of-principle". It uses GPT-4o-mini, a different model, and recovery stays well below Oracle@64.
  - [arXiv:2610.05170 HTML](https://arxiv.org/html/2610.05170)
- **The consensus trap (2603.17775).** Majority-vote self-labels collapse diversity and entrench systematic errors. The escape is a co-trained generator-verifier within one model. — [arXiv:2603.17775](https://arxiv.org/abs/2603.17775)
- **Related 2025-2026 work.**
  - Self-verification gives the least gain, and similar solution distributions mean more false accepts. — [arXiv:2512.02304](https://arxiv.org/html/2512.02304)
  - Self-consistent errors do not shrink with scale and evade consistency-based detectors. — [arXiv:2505.17656](https://arxiv.org/abs/2505.17656)
  - The "verification mirage" (medical VQA) and "Consensus is Not Verification" make the same structural argument. Both are unreviewed preprints seen only in search results. — [arXiv:2605.10850](https://arxiv.org/pdf/2605.10850); [arXiv:2603.06612](https://arxiv.org/pdf/2603.06612)

### Inferences
- **Our case (b) is a verification trap.** Our oracle (the verifier) and the proposal's author (the generator) are the same model reading the same text, so a misreading acts exactly like an injected false premise. The paper's finding that coupled scaling does not help predicts that raising n from 3 to 7 will not fix (b).
- **Escapes that fit our one-model constraint.**
  - (i) Ground-truth docstring examples, the cleanest decoupled channel.
  - (ii) A premise-agnostic auditor or property prompt. The paper's "dirty auditor" result, 80.41 vs 81.08, suggests most of the gain comes from the question framing rather than from model difference, which is encouraging for a same-model version. This is unproven for a 9B model.
  - (iii) A trap-risk predictor built from our own logged features (vote margin, truncation rate, input out-of-spec flag, whether the input resembles an example, reasoning length), to decide when to abstain.
- **Provenance prior.** A source-aware prior, such as preferring c0 unless the evidence is strong, already matches our conservative default. The paper's near-tie band idea maps to "switch only if the vote margin clears a threshold".

### Gaps
- The paper reports recovery only for a few cells (mainly Qwen-7B on HumanEval+), with the auditor run on GPT-4o-mini. There is no result for an auditor of the same small model.
- The trap-risk predictor's feature list beyond "verifier-visible features" was not extracted in detail. Contamination features alone reach 0.539 AUROC.
