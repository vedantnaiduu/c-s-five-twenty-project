# ExPairT-LLM (arXiv 2511.10855) versus Keep-or-Switch (KoS)

Sources read in full: arXiv v3 HTML and PDF (12 pages, 20 Feb 2026), v1 (13 Nov 2025, 10 pages) and v2 (2 Dec 2025, 12 pages) checked for number changes, and the official repo (`ExPairT.py`, `prompts.py`, `utils.py`). Headline numbers are identical in v1, v2 and v3; v2 and v3 add the appendix (proofs, prompt figures). Venue: AAAI 2026 (repo README; AAAI OJS page exists).

Abbreviations: PM = pairwise membership query, PE = pairwise equivalence query, pp = percentage points.

## 1. Exact algorithm: clustering, differentiating inputs, queries, winner, robustness

### Takeaway
ExPairT-LLM clusters all candidates by their outputs on a few inputs, runs a round-robin (Copeland) tournament between clusters in which the LLM sees both clusters' real outputs and picks the better one, then asks the LLM (shown two programs' code) for an input that separates programs left in the winning cluster, and repeats. Robustness comes only from tournament aggregation and from running the proposed input; no query is repeated or voted on.

### Cited Findings
- Inputs to the algorithm: task t, input list I ("provided by the user or LLM-generated"), candidate set P, LLM oracle L. Selected cluster C* starts as all of P (Algorithm 1, lines 1-3). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Clustering: programs are grouped by exact equality of their output list on I (function `cluster`, lines 19-31). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Tournament: for every pair of clusters (i, j), one PM query `L.membership(t, I, O[i], O[j])`; the cluster whose outputs are chosen gets 1 point; C* = cluster with the most points (lines 6-12, "Copeland's method"). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- PM query definition: "a task, a list of k inputs, and two lists of k outputs (t, I, O1, O2), asking which outputs are more suitable for t and I: O1 or O2." Example: task "length of string", `(t, ['Banana'], [5], [6])`, answer `[6]`. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- PM prompt text (repo and Figure 7): the LLM gets the "partial docstring" and "multiple input-output examples from two different programs (Program 1 and Program 2)" and must "determine which program's outputs better align with the function's intended behavior"; "Please provide only the classification as a single term: "Program 1" or "Program 2". Do not include any additional text or explanations." No code is shown in this query. — [prompts.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/prompts.py)
- Only inputs on which the two clusters' outputs differ are put into the PM prompt (`format_differing_comparisons`: "including only the cases where the outputs differ"). Figure 7 shows 2 such examples in one query. — [utils.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/utils.py)
- PE query definition: "a task and two programs (t, p1, p2), asking whether the programs are semantically equivalent with respect to t. The oracle replies with yes or no. If it replies no, it provides a differentiating input x". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- PE prompt text (repo and Figure 8): shows the docstring and both programs' source; "Find an input example such that when this input is provided to both programs, they produce different outputs. Important: The input should be valid according to the function's description"; reply is one input or the term "NO_DIFF". — [prompts.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/prompts.py)
- PE loop: first program of C* against every other program of C*; a returned x is accepted only if running both programs gives different outputs (line 16); then I is replaced by [x] and the loop restarts on C* only (line 17). If no validated x is found, the first program in C* is returned (line 18). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- After the first round, the losing clusters are discarded: "one cluster is selected as C*, and all other clusters (including the programs they contain) are discarded" (proof of Theorem 7). — [arXiv v3 PDF](https://arxiv.org/pdf/2511.10855v3)
- Query bounds: terminates within |P| iterations (Lemma 1); at most C(|P|,2) PM and C(|P|,2) PE queries (Theorem 7). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Measured query counts (Table 3, HumanEval, |P| = 25), PM / PE: Codex 12.4 / 9.1; CodeLlama 20.8 / 8.2; StarCoder 16.6 / 8.2; DeepSeek-Coder 5.2 / 14.9; CodeGen 25.4 / 7.6. Average 16.1 PM and 9.6 PE, "25.7 queries on average", "5.3% and 3.2% of the worst-case bounds C(25,2) = 300". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Stated robustness: "(1) it selects a cluster by the aggregated score in Copeland's method, and (2) it validates that differentiating inputs are indeed differentiating by running the programs." — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Error bounds under a noisy oracle: Theorem 5 lower-bounds the probability that the correct cluster has the top score, assuming independent answers, accuracy p > 0.5 when the correct cluster is in the pair and 0.5 otherwise; simulation gives "P(A) >= 0.89 for p >= 0.9 and n >= 25" (n+1 clusters). Theorem 6 gives the probability of finding a differentiating input; "> 0.9" for "p >= 0.5 and d >= 5" incorrect programs in C*. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Guarantee with a perfect oracle: "If L is accurate, ExPairT-LLM returns a correct program" (Theorem 4), under the assumption that P contains a correct program and programs are deterministic and terminating. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Released code differs from Algorithm 1 in details: `select_cluster` is an early-stopping round-robin (it compares the current leader against all others and returns as soon as one cluster has beaten all others or cannot be overtaken); a PM prompt longer than 20000 characters is not sent and counts as "Program 2"; a reply that is neither "Program1" nor "Program2" gives nobody a point; no temperature is set for oracle calls; each pair is judged once (`already_judged_pairs`). — [ExPairT.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/ExPairT.py)
- Candidate generation in the repo uses temperature 0.8; README example uses `--num_candidate 8` with o1-mini for generation, inputs and oracle. — [ExPairT.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/ExPairT.py); [README](https://github.com/TomYuviler/ExPairT-LLM/blob/main/README.md)
- Stated limitation: targets stateless functions; not for programs with no input, no explicit output, nondeterminism or nontermination. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)

### Inferences
- There is no repeat sampling, no majority vote over one question, and no order swap of "Program 1"/"Program 2". With only 2 clusters the "tournament" is one single LLM call, so a 2-cluster case has no error protection at all. KoS's c0-versus-challenger decision is exactly this 2-way case, and KoS guards it with 3 votes x 2 inputs.
- With n clusters, wrong-versus-wrong comparisons are noise by the paper's own assumption (accuracy 0.5), so the tournament's protection grows with the number of clusters; it is designed for 25 candidates, not for 2.
- The first-round inputs are never used again after refinement; later rounds decide on a single LLM-proposed input.

### Gaps
- The paper does not say what reasoning effort or temperature the oracle uses in the experiments (code sets none).
- The paper does not report how often a proposed differentiating input fails validation.

## 2. Models, benchmarks, scoring, reported numbers, baselines

### Takeaway
The oracle is always a strong reasoning model (o1-mini in the main table); generators are older and often small models, so the main result is "strong judge picks among a weak model's 25 samples". Scoring uses the original HumanEval, MBPP-sanitized, APPS and LiveCodeBench tests, not EvalPlus, and tasks where no candidate or every candidate is correct are removed.

### Cited Findings
- Default setup: "|P| = 25 candidate programs, an initial input list I with five inputs generated by GPT-4o, and OpenAI o1-mini as the LLM oracle." — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Generators for Table 1: Codex (code-davinci-002), CodeLlama (7B-Python), StarCoder, DeepSeek-Coder (6.7B Instruct), CodeGen (MONO-16.1B); candidate programs taken from the B4 repository (Chen et al. 2024a). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Datasets: HumanEval (164 tasks), MBPP-sanitized (427), APPS test set (5,000; Codex only), LiveCodeBench (511). For HumanEval "we exclude input-output examples provided within the tasks". Correctness is judged by each dataset's own tests, "hidden during the selection". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Task filter: "we exclude from the pass@1 pairs (t, P) where all programs in P satisfy t, or where no program in P satisfies t." — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Table 1, pass@1 (%), columns ExPairT-LLM / B4 (best of 3 variants) / CodeT / Original:
  - HumanEval: Codex 91.3 / 80.5 / 74.1 / 38.7; CodeLlama 89.1 / 66.6 / 62.5 / 40.3; StarCoder 91.7 / 70.5 / 65.4 / 37.6; DeepSeek-Coder 91.6 / 80.8 / 80.9 / 65.4; CodeGen 94.1 / 64.0 / 55.1 / 42.4.
  - MBPP: Codex 84.4 / 84.4 / 83.4 / 54.6; CodeLlama 81.7 / 76.2 / 76.7 / 50.0; StarCoder 81.4 / 72.7 / 72.4 / 43.6; DeepSeek-Coder 78.9 / 76.8 / 76.8 / 58.3; CodeGen 82.6 / 78.1 / 67.7 / 43.6.
  - APPS: Codex 81.4 / 54.3 / 50.2 / 25.8.
  — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Summary claims: exceeds B4 by +13.0%, CodeT by +16.6%, Original by +40.7% on average; McNemar's test p < 0.001 against each baseline on every dataset. Abstract: "on average by +13.0% and up to +27.1%". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Table 2 (same LLM generates 10 candidates, 5 inputs, and is the oracle; 150 random APPS tasks and LiveCodeBench), ExPairT-LLM / Original: APPS o1-mini 91.2 / 54.7, DeepSeek-R1 64.3 / 56.3, Gemini 2.5 Flash 70.3 / 54.1; LiveCodeBench o1-mini 95.8 / 66.7, DeepSeek-R1 88.4 / 55.7, Gemini 2.5 Flash 92.9 / 71.4. Stated gains: +32.8% (o1-mini), +20.4% (DeepSeek-R1), +18.9% (Gemini 2.5 Flash), average +24.0%. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Ablation (Figure 6, HumanEval): full method beats "no_equ" (membership only, return first program of the chosen cluster) by +7.7% and "no_mem" (pick the largest cluster instead of asking the LLM) by +24.6% on average; McNemar p < 0.001. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Baselines are only B4, CodeT and Original. MBR-exec (Shi et al. 2022) and AlphaCode clustering (Li et al. 2022) are cited as related work but not run; LLMCodeChoice (Fan et al. 2024) is discussed but not run. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)

### Inferences
- The "+%" figures are absolute percentage-point differences of averages: my recomputation from Table 1 gives 86.2 versus 73.2 for B4 (difference 13.0 pp).
- "Up to +27.1%" matches the APPS row (81.4 - 54.3); the single largest row gap in Table 1 is HumanEval CodeGen (94.1 - 64.0 = 30.1 pp), so "up to" appears to be a per-dataset maximum. The MBPP Codex row is a tie (84.4 versus 84.4) although the text says it "outperforms all baselines across all datasets and models".
- Because unsolvable and all-correct tasks are removed, the reported pass@1 is selection accuracy on tasks where selection matters, not benchmark pass@1. These numbers cannot be compared directly with KoS's alarm-task counts or with EvalPlus scores.
- In Table 1 the oracle (o1-mini) is far stronger than every generator, and baselines B4 and CodeT use tests written by weaker models from the B4 repository; part of the gain is therefore oracle strength, which the paper does not separate out.

### Gaps
- Per-model values in Figure 6 are only in the figure image; not extracted.
- Number of tasks remaining after the filter is not stated per dataset.
- No EvalPlus (HumanEval+/MBPP+) results anywhere in the paper.

## 3. Default answer, abstention, "do not switch unless proven", regressions

### Takeaway
None of these exist in ExPairT-LLM. It treats all candidates symmetrically, always returns something, forces the oracle to choose one of two options, and never reports how many originally-correct answers were lost.

### Cited Findings
- All candidates start in one pool, "C* = P"; there is no distinguished first answer in the algorithm. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- "Original" appears only as a baseline: "the LLM which returns a program given a task"; in Table 2 "the first program it returns". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- The oracle cannot abstain on membership: reply must be "Program 1" or "Program 2"; "when two incorrect outputs are compared (e.g., 5 and 4), the oracle selects one of them." — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- The method assumes a correct candidate exists ("We assume that there exists p in P that is correct") and removes tasks where none exists from scoring. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- The only reported paired statistic is McNemar's p-value; no fixed/broken counts are given. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)

### Inferences
- KoS's asymmetric rule (keep c0 unless the challenger is confirmed on both inputs by a strict majority) and its "0 correct answers broken" measurement have no counterpart in ExPairT-LLM. This is a real point of difference, not just a parameter change.
- ExPairT-LLM's forced choice has a 50% chance of switching under a clueless oracle in a 2-way comparison. KoS's blind prediction must reproduce the challenger's exact output to trigger a switch, so a clueless oracle almost never switches. This is the structural reason KoS can be regression-free with a small oracle.

### Gaps
- Whether ExPairT-LLM ever replaces a correct first sample with a wrong one, and how often, cannot be determined from the paper.

## 4. Accuracy of the LLM as output oracle; dependence on model size; small-model results

### Takeaway
Only o1-mini's accuracy is measured: 0.87 to 0.96 on membership queries involving the correct cluster, 0.61 to 0.72 on producing a differentiating input. No oracle under 15B is tested anywhere; small models appear only as generators.

### Cited Findings
- Membership accuracy: "we measure the proportion of correct responses of OpenAI o1-mini in pairwise membership queries over programs generated by CodeLlama and DeepSeek-Coder on the HumanEval dataset. The results estimate p = 0.87 for CodeLlama and p = 0.96 for DeepSeek-Coder." (p is defined for pairs where one side is the correct cluster.) — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Equivalence (differentiating-input) success: "on HumanEval, with OpenAI o1-mini as the oracle, we observe p = 0.72 for CodeLlama and p = 0.61 for DeepSeek-Coder" (correct-versus-incorrect pairs). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Oracles used in experiments: o1-mini (Table 1); o1-mini, DeepSeek-R1, Gemini 2.5 Flash (Table 2). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- The paper states plain membership (free-form output prediction) is avoided because "posing membership queries to the LLM can lead to a very large number of queries only to identify the correct output for a single input", and that asking the LLM to pick the better of two whole programs is "still too challenging for LLMs". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- S* (a separate paper) reports selection results for Qwen2.5-Coder 0.5B to 32B generators, but its selection step uses GPT-4o mini as the judge in the ablation ("applying the selection algorithm described in §3.1 with GPT-4o mini"). — [S* arXiv HTML](https://arxiv.org/html/2502.14382)

### Inferences
- The claim "pairwise queries are simpler for LLMs" is argued and supported by the o1-mini accuracy figures, but the paper has no head-to-head experiment of pairwise choice versus free-form output prediction, and no accuracy-versus-model-size curve.
- A same-model, sub-15B oracle (KoS's setting) is untested in ExPairT-LLM. KoS's result with a 9B model acting as its own oracle is new evidence relative to this paper.

### Gaps
- Membership accuracy when both clusters are wrong, per-input-length accuracy, and accuracy for DeepSeek-R1 or Gemini as oracle are not reported.

## 5. How inputs are chosen and what is said about input choice

### Takeaway
Initial inputs are 5 LLM-written inputs meant to cover the valid input space; later inputs are single LLM-proposed counterexamples for a specific pair of programs, checked by execution. No fuzzing, no "shortest input" rule, and no analysis of how input properties affect oracle accuracy.

### Cited Findings
- Initial inputs: "an initial input list I with five inputs generated by GPT-4o" (Table 1 setup); in Table 2 the same reasoning LLM generates "5 initial input examples". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Input-generation prompt: "Generate 5 input examples for a Python function based on its docstring ... The inputs should be valid according to the function's description, covering the entire valid input space as defined." — [prompts.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/prompts.py)
- Refinement inputs come from the PE query on two programs' source and must be "valid according to the function's description"; accepted only if outputs differ when executed. — [prompts.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/prompts.py); [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Position against fuzzing: LLMCodeChoice "uses fuzzing and symbolic execution to find inputs that differentiate candidate programs; however, it is unsuitable for tasks with complex input constraints and assumes the LLM is always correct." — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- The membership prompt bundles all differing inputs for a cluster pair into one question (up to 5 in round one, then 1). — [utils.py](https://github.com/TomYuviler/ExPairT-LLM/blob/main/utils.py)

### Inferences
- Validity of inputs is delegated to the LLM (the prompt asks for valid inputs); KoS's fuzzed inputs have no such filter, which matters because an oracle asked about an out-of-contract input has no right answer.
- KoS's "2 shortest differing inputs" heuristic has no analogue or test in this paper; whether short inputs raise oracle accuracy remains KoS's own claim to support.

### Gaps
- No statement in the paper about input length, input difficulty, or number of inputs versus oracle accuracy.

## 6. Exact differences from KoS, and ideas to borrow

### Takeaway
ExPairT-LLM and KoS share the core idea (find inputs where candidates disagree, let an LLM say which output is right, never use hidden tests), but differ on the trigger, the oracle question, the oracle's strength, error control, and the default. KoS's distinguishing parts are the alarm trigger, the same small model as blind oracle, repeated voting, and the keep-by-default rule with regressions measured.

### Cited Findings
Side-by-side (ExPairT-LLM facts are from [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3) and [the repo](https://github.com/TomYuviler/ExPairT-LLM); KoS facts are from the task brief):

| Aspect | ExPairT-LLM | KoS |
|---|---|---|
| When it runs | Every task; always selects among 25 (or 10) samples | Only when c0 fails a self-test (alarm) |
| Candidates | 25 from B4 repo, or 10 from the oracle model | c0 plus 4 fresh solutions |
| Default answer | None; symmetric pool | c0 kept unless challenger is confirmed |
| Narrowing step | LLM tournament between all output clusters | Model-free: fresh solution agreeing most with others becomes challenger, must agree more than c0 |
| Inputs | 5 LLM-written inputs, then LLM-proposed counterexamples from code | Model-written inputs plus 150 fuzzed; 2 shortest inputs where c0 and challenger differ |
| Oracle question | Forced choice between two shown output lists ("Program 1"/"Program 2"), answer only | Free-form prediction from task text only, step by step, candidates' outputs not shown |
| Oracle sees code? | Not in membership; yes in equivalence | No |
| Oracle model | o1-mini (or DeepSeek-R1, Gemini 2.5 Flash) | Same 9B model that wrote the code |
| Repeats / voting | One call per pair; aggregation across cluster pairs only | 3 samples per input at T=0.7, strict majority, both inputs must agree |
| Abstain | Impossible | Built in (no majority or mismatch means keep c0) |
| LLM calls for the decision | 25.7 average (Table 3) | 6 |
| Scoring | Base HumanEval, MBPP-sanitized, APPS, LiveCodeBench; solvable-and-not-trivial tasks only | HumanEval+/MBPP+ strict, alarm tasks |
| Regressions | Not reported | Reported (0 broken on 84 alarm tasks) |

- Evidence that plurality agreement alone is weak: replacing the LLM tournament by "the cluster with the most programs" costs 24.6 pp on HumanEval (ablation). — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- Evidence that one round is not enough: skipping equivalence queries costs 7.7 pp. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- S* argues for showing real outputs instead of predicting: its method lets "the LLM ... strategically select an input that best differentiates samples while avoiding the need to predict outputs", and "the Generated Tests approach does not yield improvements over the Public Only baseline ... due to errors in model-generated outputs". — [S* arXiv HTML](https://arxiv.org/html/2502.14382)

### Inferences (ideas to borrow, each untested for a 9B oracle)
1. LLM-proposed differentiating input, validated by execution. Show the model the task plus c0 and the challenger and ask for one valid input where they differ (ExPairT's PE prompt is reusable as-is). Use it when fuzzing finds no differing input or only long, out-of-contract ones. It costs nothing in safety because the input is run, not trusted.
2. Pairwise choice as a second, independent signal. After the blind prediction, ask the forced-choice question (task, input, output A, output B), and run it twice with A/B order swapped. Require agreement with the blind vote before switching, or use it to rescue cases where the blind answer is right in value but fails string matching. Do not replace the blind vote with it: forced choice cannot abstain and would bring back regressions.
3. Bundle the differing inputs. ExPairT shows all differing inputs for the pair in one question; a single "which program's outputs fit the description" over 2 to 5 inputs may be easier than per-input questions. Test against the current 2-separate-inputs rule.
4. Validity instruction. Ask the oracle, or a separate check, whether the chosen input is "valid according to the function's description" and skip inputs that are not; ExPairT builds this into input generation.
5. Second round inside the challenger group. If several fresh solutions agree with the challenger on the differing inputs, ask for a differentiating input among them before committing (ExPairT's refinement loop), since the ablation shows this step is worth 7.7 pp for them.
6. Tournament instead of plurality for the challenger. If more than one non-c0 cluster exists, a small Copeland round with the oracle may pick a better challenger than "agrees most"; the 24.6 pp ablation gap is the argument, but it was measured with o1-mini.
7. Report in their terms too. For comparison in the report: McNemar's test on paired outcomes, and accuracy p of the oracle on correct-versus-wrong pairs (their 0.87 to 0.96 for o1-mini is a reference point for the 9B model's measured accuracy).

### Gaps
- No experiment anywhere in the sources read compares blind prediction against forced choice on the same inputs with the same model; idea 2 has to be tested locally.

## 7. Prior, concurrent and follow-up work on the same idea

### Takeaway
The idea "find inputs where candidates disagree and let an LLM judge the outputs" predates ExPairT-LLM (LLMCodeChoice, ISSTA 2024; S*, Feb 2025), and a user-as-oracle version is older still (TiCoder, 2022). I found no paper combining a same-small-model blind oracle, repeated voting, and a keep-by-default rule with measured regressions. Citation tracking is incomplete (see Gaps).

### Cited Findings
- LLMCodeChoice, "Oracle-Guided Program Selection from Large Language Models" (Fan, Ruan, Mechtaev, Roychoudhury; ISSTA 2024): generates "distinguishing inputs that capture semantic discrepancies of programs sampled from an LLM", records the outputs, and an LLM "selects the most likely to be correct output from these, guided by the natural language problem description"; reports pass@1 improved "by 3.6-7% on HumanEval and MBPP benchmarks compared to the state-of-art CodeT". Abstract-level only; full text not read. — [ISSTA 2024 page](https://2024.issta.org/details/issta-2024-papers/51/Oracle-guided-Program-Selection-from-Large-Language-Models)
- ExPairT-LLM's description of it: it "looks for differentiating inputs through fuzzing and symbolic execution", "is not robust to LLM errors", and "assumes the LLM is always correct". — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)
- S*: Test Time Scaling for Code Generation (Li et al., arXiv 2502.14382, 20 Feb 2025; Findings of EMNLP 2025 per search listing): clusters N samples by outputs on LLM-written inputs, then for each pair of clusters prompts the LLM "to generate distinguishing inputs, execute both samples using these inputs, and select the superior one based on the execution results"; scores are summed over pairs and a random member of the top cluster is returned (Algorithm 1). Evaluated on LiveCodeBench with public-test filtering first. Not cited by ExPairT-LLM. — [S* arXiv HTML](https://arxiv.org/html/2502.14382)
- TiCoder, "Interactive Code Generation via Test-Driven User-Intent Formalization" (Lahiri et al., arXiv 2208.05950): the user, not an LLM, answers whether a generated test matches intent; candidates are pruned and ranked; pass@1 gains of 22.49% to 37.71% (MBPP) and 24.79% to 53.98% (HumanEval) with 1 to 5 simulated user queries, Codex. — [arXiv abstract](https://arxiv.org/abs/2208.05950)
- ClarifyGPT (Mu et al., arXiv 2310.10996): detects ambiguity "by performing a code consistency check" over sampled solutions, then asks clarifying questions (answered by a user or a simulated user) and regenerates; GPT-4 on MBPP-sanitized 70.96% to 80.80%. It asks about requirements, not about outputs on specific inputs. — [arXiv abstract](https://arxiv.org/abs/2310.10996)
- TrickCatcher, "LLM-Powered Test Case Generation for Detecting Bugs in Plausible Programs" (Liu et al., arXiv 2404.10304): LLM writes program variants and an input generator; inputs are run "on both the PUT and its program variants to detect inconsistencies in their outputs"; evaluated on TrickyBugs and EvalPlus. Bug detection, not selection. — [arXiv abstract](https://arxiv.org/abs/2404.10304)
- DiffCodeGen, "Code Generation by Differential Test Time Scaling" (He et al., arXiv 2605.20473, 19 May 2026): coverage-guided fuzzing to make inputs, clusters candidates by behaviour, "selects the medoid of the largest cluster", "without any extra model calls". No LLM oracle. — [arXiv abstract](https://arxiv.org/abs/2605.20473)
- Citing papers found on Semantic Scholar (2 total at query time): "When Exact Inference Changes Code Selection: A Decision-Theoretic Analysis of B4" (arXiv 2611.23306; analysis of B4's posterior, no new selection method) and "Reward-Free Evolving Agents via Pairwise Validator" (arXiv 2607.14408; frozen LLM gives a binary parent-versus-child verdict as the accept/reject gate in self-evolving agents). — [Semantic Scholar API](https://api.semanticscholar.org/graph/v1/paper/arXiv:2511.10855/citations?fields=title,year,externalIds); [arXiv 2611.23306](https://arxiv.org/abs/2611.23306); [arXiv 2607.14408](https://arxiv.org/abs/2607.14408)
- Classical roots named by ExPairT-LLM: exact learning with membership and equivalence queries (Angluin 1987), oracle-guided inductive synthesis (Jha and Seshia 2017) and CEGIS (Solar-Lezama et al. 2006), where the oracle returns a counterexample. — [arXiv v3 HTML](https://arxiv.org/html/2511.10855v3)

### Inferences
- Closest prior art to KoS's quiz step is LLMCodeChoice (fuzzing for distinguishing inputs plus LLM as output chooser) rather than ExPairT-LLM (LLM-proposed inputs). Both let the LLM see the candidate outputs; KoS's blind prediction and keep-by-default rule are the parts neither has, as far as the abstracts and the ExPairT text show.
- "Pairwise Validator" (2607.14408) is the nearest thing to a keep-or-switch gate (parent versus child, accept or reject), but it judges the artifacts directly, in agent evolution, not program outputs on differing inputs.
- DiffCodeGen overlaps with KoS's model-free challenger choice (fuzz, cluster, pick the most central member) and is a useful citation for that step.

### Gaps
- LLMCodeChoice full text was not read: its oracle prompt, whether it repeats queries, its oracle accuracy and its models are unverified.
- S* details beyond Algorithm 1 and the ablation paragraph (exact prompts, whether the judge sees code as well as outputs, Table 3 numbers) were not extracted.
- Google Scholar "cited by" was not checked; Semantic Scholar returned only 2 citing papers and then rate-limited further calls, so the citing list may be incomplete.
- No source found that tests a sub-15B model as its own output oracle with abstention; absence in this search is not proof that none exists.
