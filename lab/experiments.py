"""Model runs for E1 and E2. Resumable: every row is appended as it finishes."""
import argparse
import json
import random
import sys
import time

from . import agents, data, freeze, model as model_mod, paths, sets

SEEDS = (1, 2, 3)
FRESH_PER_SEED = 3
ROWS = paths.RAW / "alarm_rows.jsonl"
FRESH = paths.RAW / "fresh.jsonl"
LOOP = paths.RAW / "real_loop.jsonl"
LOOP_TASKS = 30
MAX_ATTEMPTS = 5


class Breaker:
    """Stops after consecutive model failures or past the wall-clock limit."""

    def __init__(self, max_failures, max_minutes):
        self.max_failures, self.failures = max_failures, 0
        self.deadline = time.time() + 60 * max_minutes

    def expired(self):
        return time.time() > self.deadline

    def ok(self):
        self.failures = 0

    def fail(self):
        self.failures += 1
        return self.failures >= self.max_failures


def _existing(path, key):
    if not path.exists():
        return {}
    out = {}
    for row in data.load_jsonl(path):
        out[key(row)] = row
    return out


def fresh_seeds(seed):
    return [seed * 100 + i for i in range(1, FRESH_PER_SEED + 1)]


def run_alarm(model, task, alarm, seed):
    """One false or real alarm: the reflection, all messages, and the opinion check."""
    code, sig = alarm["code"], task["prompt"]
    _, fb, _, _ = agents.feedback(code, alarm["passing"] + [alarm["test"]])
    reflection = agents.reflect(model, code, fb, seed)
    row = {"alarm": alarm["id"], "seed": seed, "reflection": reflection, "codes": {}}
    for kind in agents.MESSAGES:
        shown_fb, shown_reflection = agents.message_inputs(kind, fb, reflection)
        row["codes"][kind] = agents.retry(model, sig, code, shown_fb, shown_reflection, seed + 1000)
    row["opinion"] = agents.opinion_check(model, sig, alarm["test"], alarm["output"], seed)
    return row


def _work_order(alarms):
    """All primary seeds first, then the broad set one whole seed at a time."""
    primary = sorted((a for a in alarms if a["set"] == "primary"), key=lambda a: a["id"])
    broad = sorted((a for a in alarms if a["set"] == "broad"), key=lambda a: a["id"])
    random.Random(sets.ORDER_SEED).shuffle(broad)
    for seed in SEEDS:
        for a in primary:
            yield a, seed
    for seed in SEEDS:
        for a in broad:
            yield a, seed


def run_alarms(model, breaker, log=print):
    benchmarks = data.benchmarks()
    alarms = sets.load_alarms()
    done = _existing(ROWS, lambda r: (r["alarm"], r["seed"]))
    fresh = _existing(FRESH, lambda r: (r["task"], r["seed"]))
    finished = True
    with open(ROWS, "a") as rows_out, open(FRESH, "a") as fresh_out:
        for alarm, seed in _work_order(alarms):
            if breaker.expired():
                finished = False
                break
            task = benchmarks[alarm["task"]]
            try:
                if (alarm["task"], seed) not in fresh:
                    solutions = [agents.write_solution(model, task["prompt"], s, agents.FRESH_TEMPERATURE) for s in fresh_seeds(seed)]
                    row = {"task": alarm["task"], "seed": seed, "solutions": solutions}
                    fresh[alarm["task"], seed] = row
                    fresh_out.write(json.dumps(row) + "\n")
                    fresh_out.flush()
                if (alarm["id"], seed) in done:
                    continue
                row = run_alarm(model, task, alarm, seed)
                breaker.ok()
            except model_mod.ModelError as e:
                row = {"alarm": alarm["id"], "seed": seed, "error": str(e)[:200]}
                if breaker.fail():
                    rows_out.write(json.dumps(row) + "\n")
                    raise SystemExit("circuit breaker: %d consecutive model failures" % breaker.failures)
            done[alarm["id"], seed] = row
            rows_out.write(json.dumps(row) + "\n")
            rows_out.flush()
            log("%s seed %d (%d rows, %d model calls)" % (alarm["id"], seed, len(done), getattr(model, "calls", 0)))
    return finished


def _loop_step(model, task, code, tests, seed, attempt, checked, fresh_solutions):
    """One round of the loop. Returns (next_code, stop_reason, tests_left, verdicts)."""
    ok, fb, _, failed = agents.feedback(code, tests)
    if ok:
        return code, "tests_pass", tests, []
    verdicts = []
    if checked:
        wrong = []
        for test, out in failed:
            vote = agents.votes(fresh_solutions, test, out)
            verdicts.append({"test": test, "votes": vote})
            if agents.judged_wrong(vote):
                wrong.append(test)
        tests = [t for t in tests if t not in wrong]
        ok, fb, _, failed = agents.feedback(code, tests)
        if ok:
            return code, "checker_cleared", tests, verdicts
    reflection = agents.reflect(model, code, fb, seed + attempt)
    return agents.retry(model, task["prompt"], code, fb, reflection, seed + attempt + 1000), None, tests, verdicts


def run_full_loop(model, task, first, tests, seed, checked, fresh_solutions):
    code, stop, trace = first, "attempts_exhausted", []
    current = list(tests)
    for attempt in range(1, MAX_ATTEMPTS):
        code_next, reason, current, verdicts = _loop_step(model, task, code, current, seed, attempt, checked, fresh_solutions)
        trace.append({"attempt": attempt, "verdicts": verdicts, "stop": reason})
        if reason:
            stop = reason
            break
        code = code_next
    return {"code": code, "stop": stop, "trace": trace}


def run_real_loop(model, breaker, log=print):
    """E2c check: the full 5-try loop, plain and checked, on natural first failures."""
    benchmarks = data.benchmarks()
    design = json.load(open(sets.ALARMS))
    primary = sorted({a["task"] for a in design["alarms"] if a["set"] == "primary"})
    names = sorted({a["task"] for a in design["alarms"]} - set(primary))
    random.Random(sets.ORDER_SEED + 1).shuffle(names)
    done = _existing(LOOP, lambda r: r["task"])
    used = sum(1 for r in done.values() if r.get("first_failed"))
    with open(LOOP, "a") as out:
        for name in names:
            if used >= LOOP_TASKS:
                return True
            if breaker.expired():
                return False
            if name in done:
                continue
            task = benchmarks[name]
            try:
                first = agents.write_solution(model, task["prompt"], 1)
                tests = agents.generate_tests(model, task["prompt"], 1)
                ok, _, _, _ = agents.feedback(first, tests) if first and tests else (True, "", [], [])
                row = {"task": name, "first": first, "tests": tests, "first_failed": not ok}
                if not ok:
                    solutions = [agents.write_solution(model, task["prompt"], s, agents.FRESH_TEMPERATURE) for s in fresh_seeds(1)]
                    row["plain"] = run_full_loop(model, task, first, tests, 1, False, solutions)
                    row["checked"] = run_full_loop(model, task, first, tests, 1, True, solutions)
                    used += 1
                breaker.ok()
            except model_mod.ModelError as e:
                row = {"task": name, "error": str(e)[:200], "first_failed": False}
                if breaker.fail():
                    out.write(json.dumps(row) + "\n")
                    raise SystemExit("circuit breaker in real loop")
            out.write(json.dumps(row) + "\n")
            out.flush()
            log("loop %s (%d of %d)" % (name, used, LOOP_TASKS))
    return used >= LOOP_TASKS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-minutes", type=float, default=600)
    parser.add_argument("--max-failures", type=int, default=5)
    args = parser.parse_args()
    freeze.require_current()
    model = model_mod.Ollama()
    model.verify()
    breaker = Breaker(args.max_failures, args.max_minutes)
    if not run_alarms(model, breaker):
        print("TIME_LIMIT alarms", flush=True)
        sys.exit(75)
    if not run_real_loop(model, breaker):
        print("TIME_LIMIT loop", flush=True)
        sys.exit(75)
    print("COMPLETE", flush=True)


if __name__ == "__main__":
    main()
