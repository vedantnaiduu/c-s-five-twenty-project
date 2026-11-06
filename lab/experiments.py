"""Model runs for E1 and E2. Resumable: every row is appended as it finishes."""
import argparse
import collections
import json
import random
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from . import agents, data, freeze, model as model_mod, paths, sets

SEEDS = (1, 2, 3)
FRESH_PER_SEED = 3
ROWS = paths.RAW / "alarm_rows.jsonl"
FRESH = paths.RAW / "fresh.jsonl"
LOOP = paths.RAW / "real_loop.jsonl"
LOOP_TASKS = 30
MAX_ATTEMPTS = 5
MAX_ROW_ATTEMPTS = 3
LOOP_TEST_SEED = 4  # not used in the test bank
WORKERS = 4  # matches OLLAMA_NUM_PARALLEL=4; see design/amendments.md (2026-11-05)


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


def latest_rows(path, key):
    """One row per key: the last success, otherwise the last error with its attempt count."""
    if not path.exists():
        return {}
    out = {}
    for row in data.load_jsonl(path):
        k = key(row)
        previous = out.get(k)
        if "error" in row:
            if previous is not None and "error" not in previous:
                continue
            row = dict(row, attempts=(previous or {}).get("attempts", 0) + 1)
        out[k] = row
    return out


def alarm_key(row):
    return (row["alarm"], row["seed"])


def alarm_rows():
    return list(latest_rows(ROWS, alarm_key).values())


def successful_rows():
    return [r for r in alarm_rows() if "error" not in r]


def settled(row):
    """A success, or an error retried enough times to log it and leave it out."""
    return row is not None and ("error" not in row or row.get("attempts", 0) >= MAX_ROW_ATTEMPTS)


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


def run_alarms(model, breaker, log=print, workers=WORKERS):
    """Runs unsettled (alarm, seed) rows, `workers` at a time (amendment 2026-11-05).

    Workers only call the model; this thread alone writes files and updates the breaker.
    Fresh solutions are shared by every alarm on the same (task, seed), so one lock per
    key makes sure they are generated once.
    """
    benchmarks = data.benchmarks()
    alarms = sets.load_alarms()
    done = latest_rows(ROWS, alarm_key)
    fresh = latest_rows(FRESH, lambda r: (r["task"], r["seed"]))
    todo = [(a, s) for a, s in _work_order(alarms) if not settled(done.get((a["id"], s)))]
    fresh_locks = collections.defaultdict(threading.Lock)
    write_lock = threading.Lock()
    fresh_out = open(FRESH, "a")

    def work(alarm, seed):
        task = benchmarks[alarm["task"]]
        key = (alarm["task"], seed)
        with fresh_locks[key]:
            if key not in fresh:
                solutions = [agents.write_solution(model, task["prompt"], s, agents.FRESH_TEMPERATURE) for s in fresh_seeds(seed)]
                row = {"task": alarm["task"], "seed": seed, "solutions": solutions}
                with write_lock:
                    fresh_out.write(json.dumps(row) + "\n")
                    fresh_out.flush()
                fresh[key] = row
        return run_alarm(model, task, alarm, seed)

    finished, queue, running = True, iter(todo), {}
    try:
        with open(ROWS, "a") as rows_out, ThreadPoolExecutor(max_workers=workers) as pool:
            def fill():
                nonlocal finished
                while len(running) < workers:
                    item = next(queue, None)
                    if item is None:
                        return
                    if breaker.expired():
                        finished = False
                        return
                    running[pool.submit(work, *item)] = item
            fill()
            while running:
                ready, _ = wait(running, return_when=FIRST_COMPLETED)
                for future in ready:
                    alarm, seed = running.pop(future)
                    if future.cancelled():
                        continue
                    try:
                        row = future.result()
                        breaker.ok()
                    except model_mod.ModelError as e:
                        previous = done.get((alarm["id"], seed)) or {}
                        row = {"alarm": alarm["id"], "seed": seed, "error": str(e)[:200], "attempts": previous.get("attempts", 0) + 1}
                        if breaker.fail():
                            finished = None
                    done[alarm["id"], seed] = row
                    rows_out.write(json.dumps(row) + "\n")
                    rows_out.flush()
                    if "error" not in row:
                        log("%s seed %d (%d rows, %d model calls)" % (alarm["id"], seed, len(done), getattr(model, "calls", 0)))
                if finished is None:
                    for future in running:
                        future.cancel()
                    continue
                fill()
    finally:
        fresh_out.close()
    if finished is None:
        raise SystemExit("circuit breaker: %d consecutive model failures" % breaker.failures)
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
    names = list(sets.load_summary()["eligible_names"])
    random.Random(sets.ORDER_SEED + 1).shuffle(names)
    done = {k: v for k, v in latest_rows(LOOP, lambda r: r.get("task", "")).items() if "error" not in v}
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
                tests = agents.generate_tests(model, task["prompt"], LOOP_TEST_SEED)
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
                out.write(json.dumps(row) + "\n")
                out.flush()
                if breaker.fail():
                    raise SystemExit("circuit breaker in real loop")
                continue
            out.write(json.dumps(row) + "\n")
            out.flush()
            log("loop %s (%d of %d)" % (name, used, LOOP_TASKS))
        if used < LOOP_TASKS:
            # The pool ran out: a real shortfall to report, not something to retry.
            out.write(json.dumps({"task": "", "exhausted": True, "first_failed": False, "used": used}) + "\n")
    return True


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
