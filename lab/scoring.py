"""Scores generated code offline. No model calls; results are cached by content."""
import concurrent.futures as cf
import hashlib
import json

from . import agents, data, experiments, paths, sets

SCORES = paths.RAW / "scores.jsonl"
VOTES = paths.RAW / "votes.jsonl"


def code_key(task, shown_raw, code):
    return hashlib.sha256(json.dumps([task, shown_raw, code]).encode()).hexdigest()[:20]


def _score(benchmarks, name, shown_raw, code):
    task = benchmarks[name]
    row = {"key": code_key(name, shown_raw, code), "task": name}
    row["hidden"] = data.passes_hidden(task, code)
    row["hidden_except"] = data.passes_hidden_except(task, code, shown_raw) if shown_raw else row["hidden"]
    row["evalplus"] = data.passes_evalplus(task, code)
    return row


def _jobs(alarms, rows, fresh, loop):
    by_id = {a["id"]: a for a in alarms}
    for a in alarms:
        yield a["task"], a["shown_raw"], a["code"]
    for r in rows:
        if "error" in r:
            continue
        a = by_id[r["alarm"]]
        for code in r["codes"].values():
            yield a["task"], a["shown_raw"], code
    shown = {}
    for a in alarms:
        shown.setdefault(a["task"], set()).add(a["shown_raw"])
    for r in fresh:
        for code in r["solutions"]:
            for raw in shown.get(r["task"], {None}):
                yield r["task"], raw, code
    for r in loop:
        if r.get("first_failed"):
            for arm in ("plain", "checked"):
                yield r["task"], None, r[arm]["code"]
            yield r["task"], None, r["first"]


def _read(path):
    return data.load_jsonl(path) if path.exists() else []


def run(workers=6, log=print):
    benchmarks = data.benchmarks()
    alarms = sets.load_alarms()
    rows = _read(experiments.ROWS)
    fresh = _read(experiments.FRESH)
    loop = _read(experiments.LOOP)
    known = {r["key"] for r in _read(SCORES)}
    jobs = {}
    for name, raw, code in _jobs(alarms, rows, fresh, loop):
        key = code_key(name, raw, code)
        if key not in known:
            jobs[key] = (name, raw, code)
    log("scoring %d new answers" % len(jobs))
    with open(SCORES, "a") as out, cf.ThreadPoolExecutor(workers) as ex:
        for row in ex.map(lambda j: _score(benchmarks, *j), jobs.values()):
            out.write(json.dumps(row) + "\n")
            out.flush()
    seen = {(r["alarm"], r["seed"]) for r in _read(VOTES)}
    by_id = {a["id"]: a for a in alarms}
    fresh_map = {(r["task"], r["seed"]): r["solutions"] for r in fresh}
    wanted = [(r["alarm"], r["seed"]) for r in rows if (r["alarm"], r["seed"]) not in seen and (by_id[r["alarm"]]["task"], r["seed"]) in fresh_map]

    def vote_one(item):
        alarm = by_id[item[0]]
        solutions = fresh_map[alarm["task"], item[1]]
        return {"alarm": item[0], "seed": item[1], "votes": agents.votes(solutions, alarm["test"], alarm["output"])}

    with open(VOTES, "a") as out, cf.ThreadPoolExecutor(workers) as ex:
        for row in ex.map(vote_one, wanted):
            out.write(json.dumps(row) + "\n")
            out.flush()
    log("votes added: %d" % len(wanted))


if __name__ == "__main__":
    run()
