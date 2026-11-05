"""The project as units. An edge exists only where a unit reads another unit's output."""
import json
import subprocess
import sys

from lab import experiments, freeze, paths, scoring, sets

PY = sys.executable
MAX_MODEL_HOURS = 150


def _exists(*rel):
    return all((paths.ROOT / r).exists() for r in rel)


def models_done():
    if not sets.ALARMS.exists() or not experiments.ROWS.exists():
        return False
    from lab import data
    alarms = sets.load_alarms()
    rows = {(r["alarm"], r["seed"]) for r in data.load_jsonl(experiments.ROWS)}
    wanted = {(a["id"], s) for a in alarms for s in experiments.SEEDS}
    if wanted - rows:
        return False
    loop = data.load_jsonl(experiments.LOOP) if experiments.LOOP.exists() else []
    return sum(1 for r in loop if r.get("first_failed")) >= experiments.LOOP_TASKS


def scores_done():
    """Scoring is complete when a dry pass finds nothing new."""
    if not scoring.SCORES.exists() or not models_done():
        return False
    from lab import data
    rows = data.load_jsonl(experiments.ROWS)
    return scoring.VOTES.exists() and len({(v["alarm"], v["seed"]) for v in data.load_jsonl(scoring.VOTES)}) >= sum(1 for r in {(x["alarm"], x["seed"]) for x in rows})


UNITS = [
    {"name": "fetch_data", "job": "download pinned inputs", "needs": [], "cmd": ["./fetch_data.sh"],
     "done": lambda: _exists("data/reflexion/.git", "data/evalplus/MbppPlus-OriginFmt.jsonl"), "failure": "hash mismatch or download error"},
    {"name": "replicate", "job": "rerun saved answers: RP1, RP2, E3", "needs": ["fetch_data"], "cmd": [PY, "-m", "lab.replication"],
     "done": lambda: _exists("results/replication.json"), "failure": "regression values differ"},
    {"name": "build_sets", "job": "generate tests and freeze the alarm list", "needs": ["fetch_data"], "cmd": [PY, "-m", "lab.sets"],
     "done": lambda: sets.ALARMS.exists(), "failure": "too few alarms or model down", "long": True},
    {"name": "freeze", "job": "hash the design before any run", "needs": ["build_sets"], "cmd": [PY, "-m", "lab.freeze"],
     "done": freeze.is_current, "failure": "design changed without an amendment"},
    {"name": "run_models", "job": "E1 and E2 model runs", "needs": ["freeze"], "cmd": [PY, "-m", "lab.experiments", "--max-minutes", "600"],
     "done": models_done, "failure": "circuit breaker", "long": True},
    {"name": "score", "job": "offline scoring and votes", "needs": ["run_models"], "cmd": [PY, "-m", "lab.scoring"],
     "done": scores_done, "failure": "scoring crash"},
    {"name": "analyze", "job": "all statistics", "needs": ["score", "replicate"], "cmd": [PY, "-m", "lab.analysis"],
     "done": lambda: _exists("results/analysis.json") and scores_done(), "failure": "analysis crash"},
    {"name": "report", "job": "build the report from results", "needs": ["analyze"], "cmd": [PY, "-m", "lab.report"],
     "done": lambda: _exists("report/final_report.pdf"), "failure": "number tracing fails"},
]
