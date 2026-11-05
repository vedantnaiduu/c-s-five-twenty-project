"""Builds and freezes the task sets. Test generation is the only model use here."""
import concurrent.futures as cf
import hashlib
import json
import random
import time

from . import agents, data, model as model_mod, paths
from .sandbox import exec_test

ORDER_SEED = 520520
FALSE_TARGET = 180
TEST_SEEDS_PRIMARY = (1, 2, 3)
ALARMS = paths.DESIGN / "alarms.json"
BANK = paths.RAW / "test_bank.jsonl"


def _eligible_one(task):
    if not data.hidden_asserts(task):
        return None
    ref = data.reference(task)
    if not ref or not data.passes_hidden(task, ref):
        return None
    if data.passes_evalplus(task, ref) is not True:
        return None
    stub = data.stub_code(task)
    if data.passes_hidden(task, stub) or data.passes_evalplus(task, stub):
        return None  # these tests would pass any answer
    return task["name"]


def eligible(benchmarks, workers=6):
    with cf.ThreadPoolExecutor(workers) as ex:
        return sorted(n for n in ex.map(_eligible_one, benchmarks.values()) if n)


def _gpt_answers():
    he = data.saved_answers(data.HE_BASE)
    mb = data.saved_answers(data.MB_BASE)
    return {"he": he, "mb": mb}


def gpt_failures(benchmarks, names, workers=6):
    """GPT-4 baseline answers that fail hidden tests, and those failing EvalPlus only."""
    logs = _gpt_answers()

    def one(name):
        task = benchmarks[name]
        row = data.saved_row(logs[data.family(name)], name)
        code = data.with_prompt(task, (row or {}).get("solution") or "")
        if not code:
            return None
        if not data.passes_hidden(task, code):
            bad = [a for a in data.hidden_asserts(task) if not exec_test(code, data.show_assert(task, a))[0]]
            return {"name": name, "code": code, "kind": "hidden", "bad": bad} if bad else None
        if data.passes_evalplus(task, code) is False:
            return {"name": name, "code": code, "kind": "evalplus"}
        return None

    with cf.ThreadPoolExecutor(workers) as ex:
        return [r for r in ex.map(one, names) if r]


def _bank_rows():
    if not BANK.exists():
        return {}
    return {(r["name"], r["seed"]): r for r in data.load_jsonl(BANK) if "error" not in r}


class TestWriter:
    """Generates tests once per task and seed. Failures are not cached, and repeated ones stop the build."""

    def __init__(self, model, bank, sink, max_failures=5):
        self.model, self.bank, self.sink = model, bank, sink
        self.max_failures, self.consecutive, self.failed = max_failures, 0, []

    def get(self, task, seed):
        key = (task["name"], seed)
        if key not in self.bank:
            try:
                tests = agents.generate_tests(self.model, task["prompt"], seed)
            except model_mod.ModelError:
                self.failed.append(list(key))
                self.consecutive += 1
                if self.consecutive >= self.max_failures:
                    raise SystemExit("circuit breaker: %d consecutive model failures" % self.consecutive)
                return []
            self.consecutive = 0
            self.bank[key] = {"name": task["name"], "seed": seed, "tests": tests}
            self.sink.write(json.dumps(self.bank[key]) + "\n")
            self.sink.flush()
        return self.bank[key]["tests"]


def _usable(task, test, out):
    return out not in ("TIMEOUT", "ERROR") and "not defined" not in out and task["entry_point"] + "(" in test


def classify(task, ref, tests):
    """Splits generated tests into those the reference passes and wrong ones."""
    right, wrong = [], []
    for test in tests:
        ok, out = exec_test(ref, test)
        if ok:
            right.append(test)
        elif _usable(task, test, out):
            wrong.append((test, out))
    return right, wrong


def _alarm(arm, group, source, task, code, test, output, passing, shown_raw=None):
    """shown_raw lists hidden asserts the model sees, so scoring can leave them out."""
    ident = hashlib.sha256(("%s|%s|%s|%s|%s" % (arm, group, source, task["name"], test)).encode()).hexdigest()[:12]
    return {"id": ident, "arm": arm, "set": group, "source": source, "task": task["name"], "code": code,
            "test": test, "output": output, "passing": passing[:2], "shown_raw": shown_raw}


def _consistent(code, alarm):
    """The shown test must be the only failing one when the Programmer sees it."""
    ok, _, _, failed = agents.feedback(code, alarm["passing"] + [alarm["test"]])
    return not ok and [f[0] for f in failed] == [alarm["test"]] and failed[0][1] == alarm["output"]


def real_from_qwen(task, code, ref, tests):
    right, _ = classify(task, ref, tests)
    passing = []
    catch = None
    for test in right:
        ok, out = exec_test(code, test)
        if ok:
            passing.append(test)
        elif catch is None and _usable(task, test, out):
            catch = (test, out)
    return (catch, passing) if catch else (None, passing)


def build(model=None, log=print):
    if model is None:
        model = model_mod.Ollama()
        model.verify()
    paths.RAW.mkdir(parents=True, exist_ok=True)
    benchmarks = data.benchmarks()
    names = eligible(benchmarks)
    log("eligible tasks: %d" % len(names))
    failures = gpt_failures(benchmarks, names)
    hidden_fail = sorted((f for f in failures if f["kind"] == "hidden"), key=lambda f: f["name"])
    plus_fail = sorted((f for f in failures if f["kind"] == "evalplus"), key=lambda f: f["name"])
    log("GPT-4 failing hidden: %d, failing EvalPlus only: %d" % (len(hidden_fail), len(plus_fail)))
    primary_names = {f["name"] for f in hidden_fail}
    alarms = []
    bank = _bank_rows()
    with open(BANK, "a") as sink:
        writer = TestWriter(model, bank, sink)
        # Primary set: same tasks and same test author for both alarm types.
        for f in hidden_fail:
            task = benchmarks[f["name"]]
            ref = data.reference(task)
            false_alarm = real_alarm = None
            for seed in TEST_SEEDS_PRIMARY:
                tests = writer.get(task, seed)
                right, wrong = classify(task, ref, tests)
                if false_alarm is None and wrong:
                    a = _alarm("false", "primary", "qwen", task, ref, wrong[0][0], wrong[0][1], right)
                    if _consistent(ref, a):
                        false_alarm = a
                if real_alarm is None:
                    catch, passing = real_from_qwen(task, f["code"], ref, tests)
                    if catch:
                        a = _alarm("real", "primary", "qwen", task, f["code"], catch[0], catch[1], passing)
                        if _consistent(f["code"], a):
                            real_alarm = a
            alarms += [a for a in (false_alarm, real_alarm) if a]
            log("primary %s: false=%s real=%s" % (f["name"], bool(false_alarm), bool(real_alarm)))
        # Broad real alarms from hidden tests.
        for f in hidden_fail:
            task = benchmarks[f["name"]]
            raw = f["bad"][0]
            test = data.show_assert(task, raw)
            out = exec_test(f["code"], test)[1]
            good = [a for a in data.hidden_asserts(task) if a not in f["bad"]][:2]
            a = _alarm("real", "broad", "hidden", task, f["code"], test, out, [data.show_assert(task, x) for x in good], [raw] + good)
            if _consistent(f["code"], a):
                alarms.append(a)
        # Broad real alarms from EvalPlus cases.
        for f in plus_fail:
            task = benchmarks[f["name"]]
            ref = data.reference(task)
            cases = data.evalplus_asserts(task)
            if not cases:
                continue
            bad = data.first_failing(f["code"], cases)
            ref_bad = set(data.first_failing(ref, cases))
            good = [c for i, c in enumerate(cases) if i not in set(bad) and i not in ref_bad]
            for i in bad:
                if i in ref_bad:
                    continue
                ok, out = exec_test(f["code"], cases[i])
                if not ok and _usable(task, cases[i], out) and exec_test(ref, cases[i])[0]:
                    a = _alarm("real", "broad", "evalplus", task, f["code"], cases[i], out, good)
                    if _consistent(f["code"], a):
                        alarms.append(a)
                        break
        # Broad false alarms: random order over tasks outside the primary set.
        pool = [n for n in names if n not in primary_names]
        random.Random(ORDER_SEED).shuffle(pool)
        found = scanned = 0
        for name in pool:
            if found >= FALSE_TARGET:
                break
            task = benchmarks[name]
            ref = data.reference(task)
            tests = writer.get(task, 1)
            scanned += 1
            right, wrong = classify(task, ref, tests)
            if wrong:
                a = _alarm("false", "broad", "qwen", task, ref, wrong[0][0], wrong[0][1], right)
                if _consistent(ref, a):
                    alarms.append(a)
                    found += 1
        log("broad false alarms: %d from %d tasks scanned" % (found, scanned))
    paths.DESIGN.mkdir(exist_ok=True)
    summary = {"eligible": len(names), "eligible_names": names, "test_generation_failures": writer.failed, "gpt_hidden_failures": len(hidden_fail), "gpt_evalplus_only_failures": len(plus_fail), "broad_false_scanned": scanned}
    with open(ALARMS, "w") as f:
        json.dump({"summary": summary, "alarms": alarms}, f, indent=0, sort_keys=True)
    log(json.dumps({k: v for k, v in summary.items() if k != "eligible_names"}))
    return alarms


def load_summary():
    with open(ALARMS) as f:
        return json.load(f)["summary"]


def complete():
    """Enough alarms exist and test generation did not quietly lose tasks."""
    if not ALARMS.exists():
        return False
    summary, alarms = load_summary(), load_alarms()
    primary_false = sum(1 for a in alarms if a["set"] == "primary" and a["arm"] == "false")
    primary_real = sum(1 for a in alarms if a["set"] == "primary" and a["arm"] == "real")
    broad_false = sum(1 for a in alarms if a["set"] == "broad" and a["arm"] == "false")
    return (primary_false >= 25 and primary_real >= 15 and broad_false >= 100
            and len(summary["test_generation_failures"]) <= 5)


def load_alarms():
    with open(ALARMS) as f:
        return json.load(f)["alarms"]


if __name__ == "__main__":
    build()
