# CS 520 final project: Reflexion replication and Test Checker

## Start here
- Scope: `VISION.md`. Loop instructions: `loop/PROMPT.md`. Learned rules: `RULES.md`.
- Pass condition: `.venv/bin/python -m loop.check` exits 0.
- Run the graph: `loop/run.sh` (or `.venv/bin/python -m loop.engine status` to see state).

## Setup
`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && ./fetch_data.sh`, plus Ollama with `qwen2.5-coder:7b`. macOS is required for `sandbox-exec`.

## Glossary
- **You:** the coding agent. **The team:** Vedant, Adit, Amal, Reeshab. **The professor:** reviews the plan and report.
- **False alarm:** correct code, wrong test. **Real alarm:** broken code, right test.
- **Kept / fixed:** the final code passes after a false / real alarm.
- **Programmer, Reflector, Test Writer, Test Checker:** the agents in `lab/agents.py`.

## Rules
- Work on branch `final-project`. Merging to main and submitting need the team's approval.
- Never commit pilot results or anything from a scratchpad.
- Frozen design files are listed in `lab/freeze.py`; change them only through `design/amendments.md`.
- Report numbers come from `results/*.json` through `lab/report.py`; never type them by hand.
