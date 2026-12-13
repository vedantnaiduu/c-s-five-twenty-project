# CS 520 Final Project

This repository contains the project-plan materials for our replication and
extension of **Reflexion: Language Agents with Verbal Reinforcement Learning**
(Shinn et al., NeurIPS 2023).

## Team

- Vedant
- Adit
- Amal
- Reeshab

## Project plan

- [`project-plan/reflexion_final_project_plan.pdf`](project-plan/reflexion_final_project_plan.pdf) - submission-ready, one-page PDF
- [`project-plan/reflexion_final_project_plan.html`](project-plan/reflexion_final_project_plan.html) - editable source

The plan replicates the paper's Python results from its saved GPT-4 answers and
extends them by studying what agents pass to each other after a test fails,
including a new Test Checker agent.

## Main results: Keep-or-Switch and the Qwen replication

**Start here:** [`keep-or-switch/README.md`](keep-or-switch/README.md) explains the replication, the method, the results, their limits and where the code is.

The final report below was written before Keep-or-Switch and does not include it yet.

## Final report and results

- [`report/final_report.pdf`](report/final_report.pdf) - the final report (draft until each member fills in the contributions section in `report/template.html`)
- `results/` - every result file the report reads: `replication.json`, `analysis.json`, `e4.json`, and raw model rows in `results/raw/`
- `design/protocol.md` and `design/amendments.md` - the design, frozen before any run, and every dated change

Reproduce: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && ./fetch_data.sh`, then `.venv/bin/python -m loop.check`. To rebuild the report after editing the template: `.venv/bin/python -m lab.report`.
