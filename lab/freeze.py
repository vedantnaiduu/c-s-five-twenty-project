"""Records a hash of the design before any E1/E2 run, and refuses runs against a changed design."""
import hashlib
import json
import sys

from . import paths

FROZEN = paths.DESIGN / "freeze.json"
COVERED = ["design/protocol.md", "design/alarms.json", "lab/agents.py", "lab/prompts.py", "lab/model.py",
           "lab/experiments.py", "lab/analysis.py", "lab/scoring.py", "lab/data.py", "lab/sandbox.py",
           "lab/stats.py", "lab/sets.py", "loop/graph.py", "lab/followup.py"]


def current_hash():
    h = hashlib.sha256()
    for rel in COVERED:
        h.update(rel.encode())
        h.update((paths.ROOT / rel).read_bytes())
    prompts = paths.REPO / "programming_runs/generators/py_generate.py"
    h.update(prompts.read_bytes())
    return h.hexdigest()


def write():
    if FROZEN.exists():
        raise SystemExit("already frozen: add a dated entry to design/amendments.md, then run python -m lab.freeze --amend")
    return _write()


def _write():
    with open(FROZEN, "w") as f:
        json.dump({"sha256": current_hash(), "covers": COVERED}, f, indent=1)
    return current_hash()


def is_current():
    if not FROZEN.exists():
        return False
    with open(FROZEN) as f:
        return json.load(f)["sha256"] == current_hash()


def require_current():
    if not is_current():
        raise SystemExit("design changed since it was frozen: record it in design/amendments.md, then run python -m lab.freeze")


if __name__ == "__main__":
    print(_write() if "--amend" in sys.argv else write())
