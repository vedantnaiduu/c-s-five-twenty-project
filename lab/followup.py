"""E4: a follow-up on held-out tasks (design/amendments.md, 2026-11-07).

Four policies from the same first answer, tests and fresh solutions:
never_retry, plain (Reflexion loop), checked (run-it drops wrong tests), fresh (checked, then a
fresh solution that passes the remaining tests). Resumable: one row per task, appended as it ends.
"""
import argparse
import json
import random
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import numpy as np

from . import agents, data, experiments, freeze, model as model_mod, paths, sets, stats

ROWS = paths.RAW / "e4_rows.jsonl"
SCORES = paths.RAW / "e4_scores.jsonl"
OUT = paths.RESULTS / "e4.json"
TARGET = 60
TEST_SEED = 5
ORDER_OFFSET = 2
SEED = 1
WORKERS = 4
POLICIES = ["never_retry", "plain", "checked", "fresh"]
CONFIRMATORY = [("plain", "checked"), ("plain", "fresh"), ("never_retry", "fresh")]
DESCRIPTIVE = [("never_retry", "plain"), ("never_retry", "checked"), ("checked", "fresh")]


def pool():
    """Eligible tasks never used by E1/E2 alarms or tried by the E2c loop, in a fixed order."""
    used = {a["task"] for a in sets.load_alarms()}
    tried = {r.get("task") for r in data.load_jsonl(experiments.LOOP)} if experiments.LOOP.exists() else set()
    names = [n for n in sets.load_summary()["eligible_names"] if n not in used and n not in tried]
    names.sort()
    random.Random(sets.ORDER_SEED + ORDER_OFFSET).shuffle(names)
    return names


def run_fresh_loop(model, task, first, tests, seed, fresh_solutions):
    """The checked loop, but a fresh solution that passes every remaining test replaces reflection."""
    code, stop, trace, current = first, "attempts_exhausted", [], list(tests)
    for attempt in range(1, experiments.MAX_ATTEMPTS):
        ok, fb, _, failed = agents.feedback(code, current)
        if ok:
            stop = "tests_pass"
            break
        verdicts, wrong = [], []
        for test, out in failed:
            vote = agents.votes(fresh_solutions, test, out)
            verdicts.append({"test": test, "votes": vote})
            if agents.judged_wrong(vote):
                wrong.append(test)
        current = [t for t in current if t not in wrong]
        ok, fb, _, failed = agents.feedback(code, current)
        if ok:
            trace.append({"attempt": attempt, "verdicts": verdicts, "stop": "checker_cleared"})
            stop = "checker_cleared"
            break
        chosen = next((s for s in fresh_solutions if s and agents.feedback(s, current)[0]), None)
        if chosen is not None:
            trace.append({"attempt": attempt, "verdicts": verdicts, "stop": "fresh_selected"})
            code, stop = chosen, "fresh_selected"
            break
        trace.append({"attempt": attempt, "verdicts": verdicts, "stop": None})
        reflection = agents.reflect(model, code, fb, seed + attempt)
        code = agents.retry(model, task["prompt"], code, fb, reflection, seed + attempt + 1000)
    return {"code": code, "stop": stop, "trace": trace}


def run_task(model, task, name, order):
    first = agents.write_solution(model, task["prompt"], SEED)
    tests = agents.generate_tests(model, task["prompt"], TEST_SEED)
    row = {"task": name, "order": order, "first": first, "tests": tests}
    if not first or not tests:
        row["first_failed"], row["skipped"] = False, "no answer or no tests"
        return row
    ok = agents.feedback(first, tests)[0]
    row["first_failed"] = not ok
    if ok:
        return row
    solutions = [agents.write_solution(model, task["prompt"], s, agents.FRESH_TEMPERATURE) for s in experiments.fresh_seeds(SEED)]
    row["fresh_solutions"] = solutions
    row["plain"] = experiments.run_full_loop(model, task, first, tests, SEED, False, solutions)
    row["checked"] = experiments.run_full_loop(model, task, first, tests, SEED, True, solutions)
    row["fresh"] = run_fresh_loop(model, task, first, tests, SEED, solutions)
    return row


def load_rows():
    rows = {}
    for r in (data.load_jsonl(ROWS) if ROWS.exists() else []):
        if "error" in r and r["task"] in rows and "error" not in rows[r["task"]]:
            continue
        if "error" in r:
            r = dict(r, attempts=rows.get(r["task"], {}).get("attempts", 0) + 1)
        rows[r["task"]] = r
    return rows


def selected(rows, names):
    """The first TARGET tasks, in pool order, whose first answer failed. Stops at the first unsettled task."""
    out = []
    for name in names:
        r = rows.get(name)
        if r is None or ("error" in r and r.get("attempts", 0) < experiments.MAX_ROW_ATTEMPTS):
            return out, False
        if r.get("first_failed") and "plain" in r:
            out.append(r)
            if len(out) >= TARGET:
                return out, True
    return out, True


def done():
    if not ROWS.exists():
        return False
    _, complete = selected(load_rows(), pool())
    return complete


def run(model, breaker, log=print, workers=WORKERS):
    benchmarks = data.benchmarks()
    names = pool()
    rows = load_rows()
    failing = lambda: sum(1 for n in names if rows.get(n, {}).get("first_failed") and "plain" in rows[n])
    order = iter([(i, n) for i, n in enumerate(names)])
    running = {}
    with open(ROWS, "a") as out, ThreadPoolExecutor(max_workers=workers) as ex:
        def fill():
            while len(running) < workers:
                if breaker.expired() or selected(rows, names)[1]:
                    return
                item = next(order, None)
                if item is None:
                    return
                i, name = item
                r = rows.get(name)
                if r is not None and ("error" not in r or r.get("attempts", 0) >= experiments.MAX_ROW_ATTEMPTS):
                    continue
                running[ex.submit(run_task, model, benchmarks[name], name, i)] = (i, name)
        fill()
        tripped = False
        while running:
            ready, _ = wait(running, return_when=FIRST_COMPLETED)
            for f in ready:
                i, name = running.pop(f)
                if f.cancelled():
                    continue
                try:
                    row = f.result()
                    breaker.ok()
                except model_mod.ModelError as e:
                    row = {"task": name, "order": i, "error": str(e)[:200]}
                    tripped = tripped or breaker.fail()
                out.write(json.dumps(row) + "\n")
                out.flush()
                rows = load_rows()
                log("e4 %s (%s; %d failing so far)" % (name, "error" if "error" in row else "failed first" if row.get("first_failed") else "passed first", failing()))
            if tripped:
                for f in running:
                    f.cancel()
                continue
            fill()
    if tripped:
        raise SystemExit("circuit breaker in E4")
    return selected(rows, names)[1]


def score_all():
    """Scores every final answer of the selected tasks, cached by content."""
    benchmarks = data.benchmarks()
    rows, _ = selected(load_rows(), pool())
    known = {r["key"]: r for r in (data.load_jsonl(SCORES) if SCORES.exists() else [])}
    with open(SCORES, "a") as out:
        for r in rows:
            for code in [r["first"]] + [r[p]["code"] for p in POLICIES[1:]]:
                key = _key(r["task"], code)
                if key in known:
                    continue
                task = benchmarks[r["task"]]
                row = {"key": key, "task": r["task"], "hidden": data.passes_hidden(task, code), "evalplus": data.passes_evalplus(task, code)}
                known[key] = row
                out.write(json.dumps(row) + "\n")
                out.flush()
    return known


def _key(task, code):
    from .scoring import code_key
    return code_key(task, None, code)


def final_code(row, policy):
    return row["first"] if policy == "never_retry" else row[policy]["code"]


def _compare(values, a, b):
    x, y = values[a], values[b]
    ci = stats.bootstrap_diff_ci(x, y)
    return {"a": a, "b": b, "n": len(x), "a_pct": round(100 * float(np.mean(x)), 1), "b_pct": round(100 * float(np.mean(y)), 1),
            "diff_points": round(100 * float(np.mean(y) - np.mean(x)), 1), "ci_points": [None if c is None else round(100 * c, 1) for c in ci],
            "p": round(stats.sign_flip_p(x, y), 4)}


def analyze(rows, scores):
    names = pool()
    all_rows = load_rows()
    last = max([r["order"] for r in rows], default=-1)
    tried = [all_rows[n] for n in names[: last + 1] if n in all_rows]
    result = {"target": TARGET, "n": len(rows), "pool": len(names), "tasks_tried": len(tried),
              "skipped": sum(1 for r in tried if r.get("skipped")), "error_rows": sum(1 for r in tried if "error" in r)}
    for field in ("evalplus", "hidden"):
        values = {p: [float(scores[_key(r["task"], final_code(r, p))][field]) for r in rows] for p in POLICIES}
        conf = [_compare(values, a, b) for a, b in CONFIRMATORY]
        for item, adj in zip(conf, stats.holm([c["p"] for c in conf])):
            item["p_holm"] = round(adj, 4)
            item["supported"] = bool(adj < 0.05 and item["ci_points"][0] is not None and (item["ci_points"][0] > 0 or item["ci_points"][1] < 0))
        result[field] = {"pass_pct": {p: round(100 * float(np.mean(v)), 1) for p, v in values.items()},
                         "confirmatory": conf, "descriptive": [_compare(values, a, b) for a, b in DESCRIPTIVE]}
    for p in POLICIES[1:]:
        stops = {}
        for r in rows:
            stops[r[p]["stop"]] = stops.get(r[p]["stop"], 0) + 1
        result.setdefault("stops", {})[p] = stops
        result.setdefault("same_as_first", {})[p] = sum(r[p]["code"] == r["first"] for r in rows)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-minutes", type=float, default=600)
    parser.add_argument("--analyze", action="store_true")
    args = parser.parse_args()
    freeze.require_current()
    if args.analyze:
        rows, complete = selected(load_rows(), pool())
        if not complete:
            raise SystemExit("E4 runs are not complete")
        result = analyze(rows, score_all())
        OUT.write_text(json.dumps(result, indent=1, sort_keys=True))
        print("e4 analysis written: n=%d" % result["n"])
        return
    model = model_mod.Ollama()
    model.verify()
    if not run(model, experiments.Breaker(5, args.max_minutes)):
        print("TIME_LIMIT e4", flush=True)
        sys.exit(75)
    print("COMPLETE", flush=True)


if __name__ == "__main__":
    main()
