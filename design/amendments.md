# Amendments to the protocol

Dated entries, written before a design change and re-freeze.

## 2026-11-05: run alarm rows four at a time

**Change.** `lab/experiments.py` `run_alarms` now runs up to 4 (alarm, seed) rows at once (`WORKERS = 4`), with Ollama restarted with `OLLAMA_NUM_PARALLEL=4`. One thread still writes every file and updates the circuit breaker. Fresh solutions are made once per (task, seed) under a lock. The real-failure loop (E2c) stays sequential, so its first-30-failures selection order is unchanged.

**Why.** The run was on pace for about 2 days of model time. A timing check on 12 saved fresh-solution calls took 67 s one at a time and 27 s four at a time (2.4x faster).

**What changes in the data, and what does not.**
- Nothing that already ran is rerun. The 165 rows and 114 fresh-solution rows written before the change are kept as they are; the resumed run skips them.
- Prompts, seeds, temperatures, the model digest, task sets, arms, scoring, and analysis are unchanged.
- Batched decoding is not bit-identical to one-at-a-time decoding. In the timing check, all 12 one-at-a-time calls matched the saved outputs exactly, and 11 of 12 four-at-a-time calls matched. So a rerun of a row may differ slightly from the saved row. Every arm of a row is made in the same conditions, the comparisons are paired within rows, and the analysis reads only the saved rows, so the reported numbers stay reproducible from `results/raw`.
- The report will note which rows ran before and after this change (row order in `alarm_rows.jsonl`: the first 165 rows ran one at a time).
