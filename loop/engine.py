"""Runs units in dependency order: at most 3 attempts each, every attempt logged, one writer at a time."""
import argparse
import fcntl
import json
import subprocess
import sys
import time

from lab import paths
from loop.graph import MAX_MODEL_HOURS, UNITS

LOG = paths.ROOT / "loop" / "attempts.jsonl"
LOCK = paths.ROOT / "loop" / ".lock"
SPENT = paths.ROOT / "loop" / "model_hours.json"
RESUME_CODE = 75  # the unit reached its time limit and can continue


def log(entry):
    with open(LOG, "a") as f:
        f.write(json.dumps(dict(entry, at=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")


def spent():
    return json.loads(SPENT.read_text())["hours"] if SPENT.exists() else 0.0


def add_spent(hours):
    SPENT.write_text(json.dumps({"hours": spent() + hours}))


def run_unit(unit):
    failures = 0
    while True:
        started = time.time()
        proc = subprocess.run(unit["cmd"], cwd=paths.ROOT, capture_output=True, text=True)
        minutes = (time.time() - started) / 60
        if unit.get("long"):
            add_spent(minutes / 60)
        done = unit["done"]()
        log({"unit": unit["name"], "rc": proc.returncode, "minutes": round(minutes, 1), "done": done, "tail": (proc.stdout + proc.stderr)[-400:]})
        if proc.returncode == 0 and done:
            return True
        # A resume that ends within a minute made no real progress, so it counts as a failure.
        if proc.returncode == RESUME_CODE and minutes >= 1:
            if spent() > MAX_MODEL_HOURS:
                print("STOP budget: %.1f model hours used" % spent(), flush=True)
                return False
            continue
        failures += 1
        if failures >= 3:
            print("UNIT %s\nVERDICT failed 3 times\nREASON %s\nEVIDENCE %s\nSCOPE this unit only" % (unit["name"], unit["failure"], (proc.stdout + proc.stderr)[-500:]), flush=True)
            return False


def status():
    return {u["name"]: bool(u["done"]()) for u in UNITS}


def run():
    with open(LOCK, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("another engine is running")
        done = set()
        for unit in UNITS:
            if not all(n in done for n in unit["needs"]):
                print("SKIP %s: a dependency did not finish" % unit["name"], flush=True)
                continue
            if unit["done"]():
                print("PASS %s (already done)" % unit["name"], flush=True)
                done.add(unit["name"])
                continue
            print("RUN %s: %s" % (unit["name"], unit["job"]), flush=True)
            if run_unit(unit):
                print("PASS %s" % unit["name"], flush=True)
                done.add(unit["name"])
            else:
                print("STOP at %s" % unit["name"], flush=True)
                return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["run", "status"])
    args = parser.parse_args()
    if args.command == "status":
        print(json.dumps(dict(status(), model_hours=spent()), indent=1))
    else:
        sys.exit(run())
