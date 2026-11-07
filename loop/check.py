"""The whole-project pass condition. Exit 0 only when every gate passes. Measures correctness, never results."""
import json
import re
import subprocess
import sys
import tempfile

from lab import analysis, data, experiments, freeze, paths, scoring, sets

PY = sys.executable
MAX_ERROR_SHARE = 0.02
# Regression values from the first clean replication; they guard the scoring code.
EXPECTED = {("humaneval", "rerun_base_pct"): 86.6, ("humaneval", "rerun_reflexion_pct"): 90.2,
            ("mbpp", "rerun_base_pct"): 81.6, ("mbpp", "rerun_reflexion_pct"): 78.3}


def run(*cmd):
    return subprocess.run(cmd, cwd=paths.ROOT, capture_output=True, text=True)


def gate_tests():
    r = run(PY, "-m", "pytest", "-q", "tests")
    return r.returncode == 0, r.stdout[-200:]


def gate_inputs():
    head = run("git", "-C", "data/reflexion", "rev-parse", "--short=7", "HEAD").stdout.strip()
    return head == "218cf0e" and (paths.EVALPLUS / "MbppPlus-OriginFmt.jsonl").exists(), head


def gate_clean_repo():
    files = run("git", "ls-files").stdout.split()
    bad = [f for f in files if re.search(r"(^|/)(pilot|pilots|tc|tc2|tc3)(/|_|\.)", f) or f.endswith(".env") or f.startswith("data/")]
    return not bad, bad[:5]


def gate_replication():
    path = paths.RESULTS / "replication.json"
    if not path.exists():
        return False, "missing"
    d = json.loads(path.read_text())
    wrong = {k: d["rp1"][k[0]][k[1]] for k, v in EXPECTED.items() if d["rp1"][k[0]][k[1]] != v}
    return not wrong, str(wrong)


def gate_audit():
    path = paths.RESULTS / "rp2_audit.json"
    if not path.exists():
        return False, "missing"
    d = json.loads(path.read_text())
    wanted = json.loads((paths.RESULTS / "replication.json").read_text())["rp2"]["mbpp_broken_tasks"]
    return sorted(t["name"] for t in d["tasks"]) == sorted(wanted), "%d tasks" % len(d["tasks"])


def gate_freeze():
    return freeze.is_current(), "design hash"


def gate_coverage():
    if not sets.ALARMS.exists():
        return False, "no alarms"
    rows = experiments.latest_rows(experiments.ROWS, experiments.alarm_key)
    wanted = {(a["id"], s) for a in sets.load_alarms() for s in experiments.SEEDS}
    unsettled = sum(1 for k in wanted if not experiments.settled(rows.get(k)))
    errors = sum(1 for k in wanted if k in rows and "error" in rows[k])
    loop = data.load_jsonl(experiments.LOOP) if experiments.LOOP.exists() else []
    used = sum(1 for r in loop if r.get("first_failed"))
    exhausted = any(r.get("exhausted") for r in loop)
    good = not unsettled and errors <= MAX_ERROR_SHARE * len(wanted) and (used >= experiments.LOOP_TASKS or exhausted)
    pending = scoring.pending()
    return good and pending == 0, "unsettled=%d errors=%d loop=%d exhausted=%s unscored=%d" % (unsettled, errors, used, exhausted, pending)


def gate_e4():
    from lab import followup
    if not followup.done() or not followup.OUT.exists():
        return False, "E4 runs or analysis missing"
    # Rebuild, compare, and always put the committed file back, so a check never changes results.
    before = followup.OUT.read_bytes()
    try:
        r = run(PY, "-m", "lab.followup", "--analyze")
        same = r.returncode == 0 and followup.OUT.read_bytes() == before
    finally:
        followup.OUT.write_bytes(before)
    return same, "E4 analysis reproduces"


def gate_analysis_repro():
    path = paths.RESULTS / "analysis.json"
    if not path.exists() or not analysis.is_current():
        return False, "missing or built from older inputs"
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        r = run(PY, "-m", "lab.analysis", f.name)
        return r.returncode == 0 and path.read_bytes() == open(f.name, "rb").read(), "identical bytes"


def gate_report():
    html = paths.ROOT / "report" / "final_report.html"
    if not html.exists() or not (paths.ROOT / "report" / "final_report.pdf").exists():
        return False, "missing"
    r = run(PY, "-m", "lab.report", "--verify")
    return r.returncode == 0, (r.stdout + r.stderr)[-300:]


GATES = [gate_tests, gate_inputs, gate_clean_repo, gate_replication, gate_audit, gate_freeze, gate_coverage, gate_e4, gate_analysis_repro, gate_report]


def main():
    results = {}
    for gate in GATES:
        try:
            ok, detail = gate()
        except Exception as e:  # a broken gate must read as failing, not crash the check
            ok, detail = False, repr(e)
        results[gate.__name__[5:]] = {"pass": bool(ok), "detail": str(detail)}
    print(json.dumps(results, indent=1))
    sys.exit(0 if all(v["pass"] for v in results.values()) else 1)


if __name__ == "__main__":
    main()
