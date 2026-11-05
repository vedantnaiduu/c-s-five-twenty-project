"""RP1, RP2 and E3: everything here reruns the paper's saved answers. No model calls."""
import concurrent.futures as cf
import glob
import json

from . import data, paths, stats

# Published values: Shinn et al., NeurIPS 2023, Table 1 and Table 2 (Python rows).
PAPER = {
    "humaneval": {"base": 80.1, "reflexion": 91.0, "text_base": 82.0, "fp_rate": 1.4, "fn_rate": 40.0},
    "mbpp": {"base": 80.1, "reflexion": 77.1, "fp_rate": 16.3, "fn_rate": 59.0},
    "humaneval_rs_hard50": {"base": 60.0, "reflexion": 68.0},
    "mbpp_rs": {"base": 70.9, "reflexion": 75.4},
}
FILES = {
    "humaneval": (data.HE_BASE, data.HE_REFL),
    "mbpp": (data.MB_BASE, data.MB_REFL),
}


def _score(task, row):
    code = data.with_prompt(task, row.get("solution") or "")
    return {
        "name": task["name"],
        "logged": bool(row["is_solved"]),
        "empty": not code,
        "reflections": len(row.get("reflections", [])),
        "hidden": data.passes_hidden(task, code, 30),
        "evalplus": data.passes_evalplus(task, code, 90),
    }


def _log_task(benchmarks, row):
    """A pseudo-task for log rows; uses the log's own tests, as the paper did."""
    name = row.get("name") or ""
    if name in benchmarks:
        return dict(benchmarks[name], test=row["test"], prompt=row["prompt"], entry_point=row["entry_point"])
    if row.get("task_id"):
        number = row["task_id"].split("/")[1]
        return {"name": "HumanEval_%s_%s" % (number, row["entry_point"]), "test": row["test"], "prompt": row["prompt"], "entry_point": row["entry_point"]}
    return {"name": name, "test": row["test"], "prompt": row["prompt"], "entry_point": row["entry_point"]}


def rerun_all(benchmarks, workers=6):
    rows = {}
    for dataset, (base, refl) in FILES.items():
        for arm, rel in (("base", base), ("reflexion", refl)):
            logged = data.load_jsonl(paths.LOGS / rel)
            with cf.ThreadPoolExecutor(workers) as ex:
                rows[dataset, arm] = list(ex.map(lambda r: _score(_log_task(benchmarks, r), r), logged))
    return rows


def _pct(x, n):
    return round(100.0 * x / n, 1) if n else None


def _paired(base, refl, field):
    b = {r["name"]: r[field] for r in base if r[field] is not None}
    r = {x["name"]: x[field] for x in refl if x[field] is not None}
    ids = sorted(set(b) & set(r))
    a_vec = [int(b[i]) for i in ids]
    b_vec = [int(r[i]) for i in ids]
    gains = sum(1 for x, y in zip(a_vec, b_vec) if y and not x)
    losses = sum(1 for x, y in zip(a_vec, b_vec) if x and not y)
    ci = stats.bootstrap_diff_ci(a_vec, b_vec)
    return {
        "n": len(ids), "base_pct": _pct(sum(a_vec), len(ids)), "reflexion_pct": _pct(sum(b_vec), len(ids)),
        "fixed": gains, "broken": losses, "mcnemar_p": round(stats.mcnemar_exact(gains, losses), 3),
        "diff_ci_points": [round(100 * ci[0], 1), round(100 * ci[1], 1)],
    }


def _second_baseline():
    path = glob.glob(str(paths.LOGS / data.MB_BASE2_GLOB / "*.jsonl"))[0]
    return {data.log_key(r): r for r in data.load_jsonl(path)}


def rp2(rows):
    """Where do Reflexion's MBPP failures come from? Uses logged flags, as Table 2 does."""
    first = {data.log_key(r): r for r in data.load_jsonl(paths.LOGS / data.MB_BASE)}
    second = _second_baseline()
    refl = {data.log_key(r): r for r in data.load_jsonl(paths.LOGS / data.MB_REFL)}
    no_reflection = [k for k, r in refl.items() if not r["reflections"]]
    no_reflection_failed = [k for k in no_reflection if not refl[k]["is_solved"]]
    both_pass = [k for k, r in refl.items() if first[k]["is_solved"] and second[k]["is_solved"]]
    reflected_both_pass = [k for k in both_pass if refl[k]["reflections"]]
    broken = [k for k in reflected_both_pass if not refl[k]["is_solved"]]
    both_fail = [k for k, r in refl.items() if not first[k]["is_solved"] and not second[k]["is_solved"] and r["reflections"]]
    he = {data.log_key(r): r for r in data.load_jsonl(paths.LOGS / data.HE_REFL)}
    he_no = [k for k, r in he.items() if not r["reflections"]]
    he_no_failed = [k for k in he_no if not he[k]["is_solved"]]
    test_acc = data.load_jsonl(glob.glob(str(paths.LOGS / "testacc_humaneval_py" / "*.jsonl"))[0])
    mbpp_fp_cost = sum(1 for k in no_reflection_failed if first[k]["is_solved"] or second[k]["is_solved"])
    return {
        "mbpp_reflections_sent": len(refl) - len(no_reflection),
        "mbpp_tasks": len(refl),
        "mbpp_no_reflection": len(no_reflection),
        "mbpp_no_reflection_failed": len(no_reflection_failed),
        "mbpp_no_reflection_failed_pct": _pct(len(no_reflection_failed), len(no_reflection)),
        "mbpp_no_reflection_failed_baseline_passed": mbpp_fp_cost,
        "mbpp_reflected_both_baselines_pass": len(reflected_both_pass),
        "mbpp_reflected_both_baselines_pass_failed": len(broken),
        "mbpp_broken_tasks": sorted(broken),
        "mbpp_reflected_both_baselines_fail": len(both_fail),
        "mbpp_reflected_both_baselines_fail_gained": sum(1 for k in both_fail if refl[k]["is_solved"]),
        "he_reflections_sent": len(he) - len(he_no),
        "he_no_reflection": len(he_no),
        "he_no_reflection_failed": len(he_no_failed),
        "he_no_reflection_failed_pct": _pct(len(he_no_failed), len(he_no)),
        "he_reference_rejected_by_gpt4_tests": sum(1 for r in test_acc if not r["is_solved"]),
        "he_reference_checked": len(test_acc),
    }


def logged_other():
    """Rust and LeetcodeHard rows: logged flags only; they are not rerun here."""
    out = {}
    pairs = {
        "humaneval_rs_hard50": ("simple_humaneval_rs_hard50", "reflexion_humaneval_rs_hard50"),
        "mbpp_rs": ("simple_mbpp_rs", "reflexion_mbpp_rs"),
        "leetcode_py": ("simple_leetcode_python3_gpt4", "reflexion_leetcode_python3_gpt4"),
    }
    for key, (b, r) in pairs.items():
        entry = {}
        for arm, folder in (("base", b), ("reflexion", r)):
            files = glob.glob(str(paths.LOGS / folder / "*.jsonl"))
            rows = data.load_jsonl(files[0]) if files else []
            entry[arm] = {"file_rows": len(rows), "solved": sum(1 for x in rows if x.get("is_solved")), "pct": _pct(sum(1 for x in rows if x.get("is_solved")), len(rows))}
        out[key] = entry
    return out


def run():
    benchmarks = data.benchmarks()
    rows = rerun_all(benchmarks)
    out = {"paper": PAPER, "rp1": {}, "e3": {}}
    for dataset in FILES:
        base, refl = rows[dataset, "base"], rows[dataset, "reflexion"]
        out["rp1"][dataset] = {
            "n": len(base),
            "logged_base_solved": sum(r["logged"] for r in base),
            "logged_reflexion_solved": sum(r["logged"] for r in refl),
            "logged_base_pct": _pct(sum(r["logged"] for r in base), len(base)),
            "logged_reflexion_pct": _pct(sum(r["logged"] for r in refl), len(refl)),
            "rerun_base_pct": _pct(sum(r["hidden"] for r in base), len(base)),
            "rerun_reflexion_pct": _pct(sum(r["hidden"] for r in refl), len(refl)),
            "reflexion_empty_answers": sum(r["empty"] for r in refl),
            "reflexion_logged_failures": sum(not r["logged"] for r in refl),
            "flag_flips_base": sum(r["logged"] != r["hidden"] for r in base),
            "flag_flips_reflexion": sum(r["logged"] != r["hidden"] for r in refl),
        }
        out["e3"][dataset] = {"hidden": _paired(base, refl, "hidden"), "evalplus": _paired(base, refl, "evalplus")}
    out["rp2"] = rp2(rows)
    out["other_logs"] = logged_other()
    paths.RESULTS.mkdir(exist_ok=True)
    with open(paths.RESULTS / "replication.json", "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    with open(paths.RESULTS / "replication_tasks.jsonl", "w") as f:
        for key in sorted(rows):
            for r in rows[key]:
                f.write(json.dumps(dict(r, dataset=key[0], arm=key[1]), sort_keys=True) + "\n")
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, sort_keys=True))
