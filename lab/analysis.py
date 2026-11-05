"""Turns raw rows into every number the report uses. No model calls."""
import hashlib
import json
import sys

import numpy as np

from . import agents, data, experiments, paths, scoring, sets, stats

ROUTES = ["never_change", "raw", "reflection_plus", "reflection_only", "opinion_then_reflection",
          "runit_then_reflection", "unanimous_then_reflection", "runit_then_fresh"]
BAR_FALSE_MIN, BAR_REAL_MAX = 50.0, 25.0
PRIMARY_SCORE = "evalplus"


def _pct(x):
    return round(100.0 * float(x), 1)


def route_code(route, alarm, row, vote_list, solutions):
    code = alarm["code"]
    if route == "never_change":
        return code
    if route in agents.MESSAGES:
        return row["codes"][route]
    if route == "opinion_then_reflection":
        return code if row.get("opinion") == "TEST_WRONG" else row["codes"]["reflection_plus"]
    if route == "runit_then_reflection":
        return code if agents.judged_wrong(vote_list) else row["codes"]["reflection_plus"]
    if route == "unanimous_then_reflection":
        return code if vote_list and vote_list[0] == "code" and agents.unanimous(vote_list) else row["codes"]["reflection_plus"]
    if route == "runit_then_fresh":
        if agents.judged_wrong(vote_list):
            return code
        for vote, solution in zip(vote_list, solutions):
            if vote == "test":
                return solution
        return row["codes"]["reflection_plus"]
    raise KeyError(route)


class Scores:
    def __init__(self, rows):
        self.by_key = {r["key"]: r for r in rows}

    def get(self, alarm, code, field):
        row = self.by_key.get(scoring.code_key(alarm["task"], alarm["shown_raw"], code))
        if row is None:
            return None
        return row[field]


def _success(arm, passed):
    """Kept (false alarm) or fixed (real alarm): both mean the final code is correct."""
    return None if passed is None else float(bool(passed))


def outcomes(alarms, rows, votes, fresh, scores, field):
    """{alarm id: {route: mean success over seeds}}, for alarms the score can judge.
    Real alarms whose starting code already passes this score are dropped: nothing to fix."""
    by_alarm = {}
    vote_map = {(v["alarm"], v["seed"]): v["votes"] for v in votes}
    fresh_map = {(f["task"], f["seed"]): f["solutions"] for f in fresh}
    alarm_map = {a["id"]: a for a in alarms}
    for row in rows:
        if "error" in row:
            continue
        alarm = alarm_map[row["alarm"]]
        vote_list = vote_map.get((row["alarm"], row["seed"]))
        solutions = fresh_map.get((alarm["task"], row["seed"]))
        if vote_list is None or solutions is None:
            continue
        if field == "hidden_except" and alarm["source"] == "evalplus":
            continue
        start = scores.get(alarm, alarm["code"], field)
        if start is None or (alarm["arm"] == "real" and start):
            continue
        result = {}
        for route in ROUTES:
            passed = scores.get(alarm, route_code(route, alarm, row, vote_list, solutions), field)
            result[route] = _success(alarm["arm"], passed)
        by_alarm.setdefault(row["alarm"], []).append(result)
    out = {}
    for ident, seeds in by_alarm.items():
        out[ident] = {r: float(np.mean([s[r] for s in seeds if s[r] is not None])) if any(s[r] is not None for s in seeds) else None for r in ROUTES}
    return out


def _select(alarms, group, arm, source=None):
    return [a["id"] for a in alarms if a["set"] == group and a["arm"] == arm and (source is None or a["source"] == source)]


def _table(outcome, ids):
    ids = [i for i in ids if i in outcome]
    table = {"n": len(ids)}
    for route in ROUTES:
        values = [outcome[i][route] for i in ids if outcome[i][route] is not None]
        table[route] = _pct(np.mean(values)) if values else None
    return table


def compare(outcome, ids, a, b):
    ids = [i for i in ids if i in outcome and outcome[i][a] is not None and outcome[i][b] is not None]
    x = [outcome[i][a] for i in ids]
    y = [outcome[i][b] for i in ids]
    ci = stats.bootstrap_diff_ci(x, y)
    return {"a": a, "b": b, "n": len(ids), "a_pct": _pct(np.mean(x)) if x else None, "b_pct": _pct(np.mean(y)) if y else None,
            "diff_points": round(100 * (np.mean(y) - np.mean(x)), 1) if x else None,
            "ci_points": [None if c is None else round(100 * c, 1) for c in ci], "p": round(stats.sign_flip_p(x, y), 4)}


def _with_holm(items):
    adjusted = stats.holm([i["p"] for i in items])
    for item, value in zip(items, adjusted):
        item["p_holm"] = round(value, 4)
    return items


def checker_rates(alarms, rows, votes, group):
    """Flag rates per checker, averaged over seeds within alarm, and majority-of-seeds Fisher test."""
    alarm_map = {a["id"]: a for a in alarms if a["set"] == group}
    vote_map = {(v["alarm"], v["seed"]): v["votes"] for v in votes}
    per = {}
    for row in rows:
        alarm = alarm_map.get(row.get("alarm"))
        if alarm is None or "error" in row:
            continue
        vote_list = vote_map.get((row["alarm"], row["seed"]))
        if vote_list is None:
            continue
        entry = per.setdefault(row["alarm"], {"opinion": [], "runit": [], "unanimous": []})
        entry["opinion"].append(row.get("opinion") == "TEST_WRONG")
        entry["runit"].append(agents.judged_wrong(vote_list))
        entry["unanimous"].append(vote_list[0] == "code" and agents.unanimous(vote_list))
    out = {}
    for checker in ("opinion", "runit", "unanimous"):
        false_vals = [np.mean(per[i][checker]) for i in per if alarm_map[i]["arm"] == "false"]
        real_vals = [np.mean(per[i][checker]) for i in per if alarm_map[i]["arm"] == "real"]
        false_major = sum(v > 0.5 for v in false_vals)
        real_major = sum(v > 0.5 for v in real_vals)
        false_pct = _pct(np.mean(false_vals)) if false_vals else None
        real_pct = _pct(np.mean(real_vals)) if real_vals else None
        out[checker] = {
            "false_n": len(false_vals), "real_n": len(real_vals), "flag_false_pct": false_pct, "flag_real_pct": real_pct,
            "fisher_p_majority": round(stats.fisher_p(false_major, len(false_vals), real_major, len(real_vals)), 4) if false_vals and real_vals else None,
            "passes_bars": bool(false_vals and real_vals and false_pct >= BAR_FALSE_MIN and real_pct <= BAR_REAL_MAX),
        }
    return out


def trust_strata(alarms, votes, fresh, scores, group):
    """E2b: accuracy by solvability (needs hidden tests) and by voter agreement (known at run time).
    Rows are alarm-seed pairs, so counts are descriptive; agreement is tested on seed 1 only."""
    alarm_map = {a["id"]: a for a in alarms if a["set"] == group}
    fresh_map = {(f["task"], f["seed"]): f["solutions"] for f in fresh}
    strata = {}
    agreement = {"unanimous": [0, 0], "split": [0, 0]}
    seed_one = {"unanimous": [0, 0], "split": [0, 0]}
    for v in votes:
        alarm = alarm_map.get(v["alarm"])
        if alarm is None:
            continue
        solutions = fresh_map.get((alarm["task"], v["seed"]))
        if solutions is None:
            continue
        passing = 0
        for s in solutions:
            row = scores.by_key.get(scoring.code_key(alarm["task"], alarm["shown_raw"], s))
            passing += bool(row and row["hidden"])
        label = "2+ voters solve" if passing >= 2 else "1 voter solves" if passing == 1 else "no voter solves"
        cell = strata.setdefault(label, {"false": [0, 0], "real": [0, 0]})[alarm["arm"]]
        flagged = agents.judged_wrong(v["votes"])
        cell[0] += flagged
        cell[1] += 1
        correct = flagged == (alarm["arm"] == "false")
        key = "unanimous" if agents.unanimous(v["votes"]) else "split"
        agreement[key][0] += correct
        agreement[key][1] += 1
        if v["seed"] == 1:
            seed_one[key][0] += correct
            seed_one[key][1] += 1
    u, s = seed_one["unanimous"], seed_one["split"]
    return {
        "solvability": strata,
        "agreement_all_seeds": {k: {"correct": v[0], "n": v[1], "pct": _pct(v[0] / v[1]) if v[1] else None} for k, v in agreement.items()},
        "agreement_seed1_fisher_p": round(stats.fisher_p(u[0], u[1], s[0], s[1]), 4) if u[1] and s[1] else None,
    }


def combined(outcome_false, outcome_real, ids_false, ids_real, route, baseline, m):
    a = [outcome_false[i][route] - outcome_false[i][baseline] for i in ids_false if i in outcome_false]
    b = [outcome_real[i][route] - outcome_real[i][baseline] for i in ids_real if i in outcome_real]
    if not a or not b:
        return {"m": m, "diff_points": None, "ci_points": [None, None]}
    rng = np.random.default_rng(520)
    a, b = np.array(a), np.array(b)
    boots = m * a[rng.integers(0, len(a), (10000, len(a)))].mean(axis=1) + (1 - m) * b[rng.integers(0, len(b), (10000, len(b)))].mean(axis=1)
    return {"m": round(m, 2), "diff_points": round(100 * (m * a.mean() + (1 - m) * b.mean()), 1),
            "ci_points": [round(100 * float(np.percentile(boots, 2.5)), 1), round(100 * float(np.percentile(boots, 97.5)), 1)]}


def estimate_m(replication):
    r = replication["rp2"]
    kept = r["mbpp_reflected_both_baselines_pass"]
    broken = r["mbpp_reflected_both_baselines_fail"]
    return round(kept / (kept + broken), 3)


def real_loop(loop, score_rows):
    scores = {r["key"]: r for r in score_rows}
    used = [r for r in loop if r.get("first_failed") and "plain" in r]
    out = {"tasks_tried": len(loop), "tasks_failing_first": len(used)}
    for field in ("hidden", "evalplus"):
        pairs = []
        for r in used:
            p = scores.get(scoring.code_key(r["task"], None, r["plain"]["code"]), {}).get(field)
            c = scores.get(scoring.code_key(r["task"], None, r["checked"]["code"]), {}).get(field)
            f = scores.get(scoring.code_key(r["task"], None, r["first"]), {}).get(field)
            if p is not None and c is not None and f is not None:
                pairs.append((float(f), float(p), float(c)))
        if not pairs:
            continue
        first, plain, checked = map(list, zip(*pairs))
        out[field] = {"n": len(pairs), "first_pct": _pct(np.mean(first)), "plain_pct": _pct(np.mean(plain)), "checked_pct": _pct(np.mean(checked)),
                      "checked_vs_plain_p": round(stats.sign_flip_p(plain, checked), 4),
                      "diff_ci_points": [round(100 * c, 1) for c in stats.bootstrap_diff_ci(plain, checked)]}
    stops = {}
    for r in used:
        stops[r["checked"]["stop"]] = stops.get(r["checked"]["stop"], 0) + 1
    out["checked_stop_reasons"] = stops
    return out


def analyze(alarms, rows, votes, fresh, score_rows, loop, m_hat):
    scores = Scores(score_rows)
    result = {"m_hat": m_hat, "counts": {
        "alarms": len(alarms), "rows": len(rows), "error_rows": sum(1 for r in rows if "error" in r),
        "by_group": {"%s_%s_%s" % (g, arm, s): len(_select(alarms, g, arm, s)) for g, arm, s in
                     [("primary", "false", "qwen"), ("primary", "real", "qwen"), ("broad", "false", "qwen"), ("broad", "real", "hidden"), ("broad", "real", "evalplus")]},
    }}
    for field in (PRIMARY_SCORE, "hidden_except"):
        o = outcomes(alarms, rows, votes, fresh, scores, field)
        tables = {}
        for group in ("primary", "broad"):
            for arm in ("false", "real"):
                tables["%s_%s" % (group, arm)] = _table(o, _select(alarms, group, arm))
        tables["broad_real_from_hidden"] = _table(o, _select(alarms, "broad", "real", "hidden"))
        tables["broad_real_from_evalplus"] = _table(o, _select(alarms, "broad", "real", "evalplus"))
        result.setdefault("tables", {})[field] = tables
    o = outcomes(alarms, rows, votes, fresh, scores, PRIMARY_SCORE)
    pairs = [("raw", "reflection_plus"), ("raw", "reflection_only"), ("reflection_plus", "reflection_only")]
    e1 = []
    for arm in ("false", "real"):
        ids = _select(alarms, "broad", arm)
        for a, b in pairs:
            e1.append(dict(compare(o, ids, a, b), arm=arm))
    result["e1"] = _with_holm(e1)
    e1_primary = []
    for arm in ("false", "real"):
        for a, b in pairs:
            e1_primary.append(dict(compare(o, _select(alarms, "primary", arm), a, b), arm=arm))
    result["e1_primary"] = _with_holm(e1_primary)
    result["e2a"] = {"primary": checker_rates(alarms, rows, votes, "primary"), "broad": checker_rates(alarms, rows, votes, "broad")}
    result["e2b"] = {"primary": trust_strata(alarms, votes, fresh, scores, "primary"), "broad": trust_strata(alarms, votes, fresh, scores, "broad")}
    named = [("runit_then_reflection", "reflection_plus"), ("runit_then_fresh", "reflection_plus"), ("opinion_then_reflection", "reflection_plus"), ("unanimous_then_reflection", "reflection_plus")]
    for group in ("primary", "broad"):
        items = []
        for route, baseline in named:
            for arm in ("false", "real"):
                items.append(dict(compare(o, _select(alarms, group, arm), baseline, route), arm=arm))
        result.setdefault("e2c", {})[group] = _with_holm(items)
    ids_false, ids_real = _select(alarms, "primary", "false"), _select(alarms, "primary", "real")
    sweep = {}
    for route, baseline in named:
        sweep[route] = [combined(o, o, ids_false, ids_real, route, baseline, m / 10) for m in range(0, 11)]
        sweep[route].append(dict(combined(o, o, ids_false, ids_real, route, baseline, m_hat), at_estimate=True))
    result["e2c_sweep_primary"] = sweep
    result["real_loop"] = real_loop(loop, score_rows)
    return result


def _read(path):
    return data.load_jsonl(path) if path.exists() else []


INPUTS = [sets.ALARMS, experiments.ROWS, experiments.FRESH, experiments.LOOP, scoring.SCORES, scoring.VOTES, paths.RESULTS / "replication.json"]


def inputs_hash():
    h = hashlib.sha256()
    for path in INPUTS:
        h.update(path.read_bytes() if path.exists() else b"")
    return h.hexdigest()


def is_current():
    """analysis.json counts as done only if it was built from the current inputs."""
    path = paths.RESULTS / "analysis.json"
    if not path.exists():
        return False
    with open(path) as f:
        return json.load(f).get("inputs_sha256") == inputs_hash()


def run(out=None):
    with open(paths.RESULTS / "replication.json") as f:
        replication = json.load(f)
    rows = experiments.alarm_rows()
    result = analyze(sets.load_alarms(), rows, _read(scoring.VOTES), _read(experiments.FRESH),
                     _read(scoring.SCORES), _read(experiments.LOOP), estimate_m(replication))
    result["inputs_sha256"] = inputs_hash()
    with open(out or paths.RESULTS / "analysis.json", "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    return result


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else None)
    print("analysis written")
