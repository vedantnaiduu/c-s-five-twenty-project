"""The project as units. An edge exists only where a unit reads another unit's output."""
import sys

from lab import analysis, data, experiments, followup, freeze, paths, scoring, sets

PY = sys.executable
MAX_MODEL_HOURS = 150


def _exists(*rel):
    return all((paths.ROOT / r).exists() for r in rel)


def models_done():
    if not sets.ALARMS.exists():
        return False
    rows = experiments.latest_rows(experiments.ROWS, experiments.alarm_key)
    wanted = {(a["id"], s) for a in sets.load_alarms() for s in experiments.SEEDS}
    if not all(experiments.settled(rows.get(k)) for k in wanted):
        return False
    loop = data.load_jsonl(experiments.LOOP) if experiments.LOOP.exists() else []
    return any(r.get("exhausted") for r in loop) or sum(1 for r in loop if r.get("first_failed")) >= experiments.LOOP_TASKS


def scores_done():
    return models_done() and scoring.pending() == 0


UNITS = [
    {"name": "fetch_data", "job": "download pinned inputs", "needs": [], "cmd": ["./fetch_data.sh"],
     "done": lambda: _exists("data/reflexion/.git", "data/evalplus/MbppPlus-OriginFmt.jsonl"), "failure": "hash mismatch or download error"},
    {"name": "replicate", "job": "rerun saved answers: RP1, RP2, E3", "needs": ["fetch_data"], "cmd": [PY, "-m", "lab.replication"],
     "done": lambda: _exists("results/replication.json"), "failure": "regression values differ"},
    {"name": "build_sets", "job": "generate tests and freeze the alarm list", "needs": ["fetch_data"], "cmd": [PY, "-m", "lab.sets"],
     "done": sets.complete, "failure": "too few alarms or model down", "long": True},
    {"name": "freeze", "job": "hash the design before any run", "needs": ["build_sets"], "cmd": [PY, "-m", "lab.freeze"],
     "done": freeze.is_current, "failure": "design changed without an amendment"},
    {"name": "run_models", "job": "E1 and E2 model runs", "needs": ["freeze"], "cmd": [PY, "-m", "lab.experiments", "--max-minutes", "600"],
     "done": models_done, "failure": "circuit breaker", "long": True},
    {"name": "score", "job": "offline scoring and votes", "needs": ["run_models"], "cmd": [PY, "-m", "lab.scoring"],
     "done": scores_done, "failure": "scoring crash"},
    {"name": "analyze", "job": "all statistics", "needs": ["score", "replicate"], "cmd": [PY, "-m", "lab.analysis"],
     "done": lambda: analysis.is_current() and scores_done(), "failure": "analysis crash"},
    {"name": "run_e4", "job": "E4 follow-up runs on held-out tasks", "needs": ["freeze", "run_models"], "cmd": [PY, "-m", "lab.followup", "--max-minutes", "600"],
     "done": followup.done, "failure": "circuit breaker", "long": True},
    {"name": "analyze_e4", "job": "score and analyze E4", "needs": ["run_e4"], "cmd": [PY, "-m", "lab.followup", "--analyze"],
     "done": lambda: followup.OUT.exists() and followup.done(), "failure": "E4 analysis crash"},
    {"name": "report", "job": "build the report from results", "needs": ["analyze", "analyze_e4"], "cmd": [PY, "-m", "lab.report"],
     "done": lambda: _exists("report/final_report.pdf"), "failure": "number tracing fails"},
]
