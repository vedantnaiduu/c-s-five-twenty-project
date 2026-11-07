import json

import pytest

from lab import agents, analysis, experiments, scoring, stats
from lab.sandbox import exec_test, passes, PRELUDE


CODE = "def add(a, b):\n    return a + b\n"


def test_exec_test_pass_and_fail_output():
    assert exec_test(CODE, "assert add(1, 2) == 3") == (True, "")
    assert exec_test(CODE, "assert add(1, 2) == 4") == (False, "3")


def test_exec_test_timeout():
    assert exec_test("def f():\n    while True: pass\n", "assert f() == 1", timeout=1) == (False, "TIMEOUT")


def test_sandbox_blocks_network_and_home_writes():
    code = "import socket\nsocket.create_connection(('1.1.1.1', 80), 2)\n"
    assert not passes(code, 10)
    assert not passes("open('/Users/Shared/_lab_probe', 'w')\n", 10)


def test_judged_wrong_ties_retry():
    assert agents.judged_wrong(["code", "code", "other"])
    assert not agents.judged_wrong(["code", "test", "other"])
    assert not agents.judged_wrong(["other", "other", "other"])


def test_votes_categories():
    right = "def add(a, b):\n    return a + b\n"
    other = "def add(a, b):\n    return 0\n"
    assert agents.votes([right, other, ""], "assert add(1, 2) == 4", "3") == ["code", "other", "none"]
    assert agents.votes([right], "assert add(1, 2) == 3", "9") == ["test"]


def test_parse_code_and_message_inputs():
    assert agents.parse_code("x\n```python\nprint(1)\n```") == "print(1)"
    assert agents.message_inputs("reflection_only", "fb", "r") == (agents.NOT_AVAILABLE, "r")
    assert agents.message_inputs("raw", "fb", "r") == ("fb", agents.NOT_AVAILABLE)


def test_holm_and_sign_flip():
    assert stats.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert stats.sign_flip_p([0] * 30, [1] * 30) < 0.001
    assert stats.sign_flip_p([1, 0], [1, 0]) == 1.0


def test_breaker():
    b = experiments.Breaker(2, 100)
    assert not b.fail()
    b.ok()
    assert not b.fail()
    assert b.fail()


class Fake:
    """Scripted model: returns an answer based on which agent the prompt is for."""
    def __init__(self):
        self.calls = 0

    def chat(self, messages, seed, max_tokens=900, temperature=0.2):
        self.calls += 1
        system = messages[0]["content"]
        if "review automatically" in system:
            return "VERDICT: TEST_WRONG"
        if "self-reflection" in messages[-1]["content"]:
            return "reflection text"
        return "```python\ndef add(a, b):\n    return a + b\n```"


def test_run_alarm_produces_all_messages():
    pytest.importorskip("lab.prompts")
    task = {"prompt": "def add(a, b):\n    pass\n", "name": "t"}
    alarm = {"id": "a", "code": CODE, "passing": ["assert add(1, 1) == 2"], "test": "assert add(1, 2) == 4", "output": "3"}
    row = experiments.run_alarm(Fake(), task, alarm, 1)
    assert set(row["codes"]) == set(agents.MESSAGES)
    assert row["opinion"] == "TEST_WRONG" and row["reflection"] == "reflection text"


def test_full_loop_checker_clears_wrong_test_and_keeps_code():
    task = {"prompt": "def add(a, b):\n    pass\n"}
    tests = ["assert add(1, 1) == 2", "assert add(1, 2) == 4"]
    voters = [CODE, CODE, CODE]
    fake = Fake()
    out = experiments.run_full_loop(fake, task, CODE, tests, 1, True, voters)
    assert out["stop"] == "checker_cleared" and out["code"] == CODE and fake.calls == 0
    plain = experiments.run_full_loop(Fake(), task, CODE, tests, 1, False, voters)
    assert plain["stop"] == "attempts_exhausted" and len(plain["trace"]) == 4


def _fixture():
    alarms = [
        {"id": "f1", "arm": "false", "set": "primary", "source": "qwen", "task": "t1", "code": "REF1", "test": "T", "output": "O", "passing": [], "shown_raw": None},
        {"id": "r1", "arm": "real", "set": "primary", "source": "qwen", "task": "t2", "code": "BAD2", "test": "T", "output": "O", "passing": [], "shown_raw": None},
    ]
    rows = [
        {"alarm": "f1", "seed": 1, "reflection": "", "opinion": "TEST_RIGHT", "codes": {"raw": "REF1", "reflection_plus": "BROKE1", "reflection_only": "BROKE1"}},
        {"alarm": "r1", "seed": 1, "reflection": "", "opinion": "TEST_WRONG", "codes": {"raw": "BAD2", "reflection_plus": "GOOD2", "reflection_only": "BAD2"}},
    ]
    votes = [{"alarm": "f1", "seed": 1, "votes": ["code", "code", "code"]}, {"alarm": "r1", "seed": 1, "votes": ["test", "other", "code"]}]
    fresh = [{"task": "t1", "seed": 1, "solutions": ["REF1", "REF1", "REF1"]}, {"task": "t2", "seed": 1, "solutions": ["GOOD2", "BAD2", "BAD2"]}]
    good = {("t1", "REF1"), ("t2", "GOOD2")}
    scores = []
    for task, code in [("t1", "REF1"), ("t1", "BROKE1"), ("t2", "BAD2"), ("t2", "GOOD2")]:
        ok = (task, code) in good
        scores.append({"key": scoring.code_key(task, None, code), "task": task, "hidden": ok, "hidden_except": ok, "evalplus": ok})
    return alarms, rows, votes, fresh, scores


def test_routes_score_correctly():
    alarms, rows, votes, fresh, scores = _fixture()
    o = analysis.outcomes(alarms, rows, votes, fresh, analysis.Scores(scores), "evalplus")
    assert o["f1"]["reflection_plus"] == 0.0 and o["f1"]["raw"] == 1.0
    assert o["f1"]["runit_then_reflection"] == 1.0 and o["f1"]["opinion_then_reflection"] == 0.0
    assert o["r1"]["reflection_plus"] == 1.0 and o["r1"]["never_change"] == 0.0
    assert o["r1"]["opinion_then_reflection"] == 0.0
    assert o["r1"]["runit_then_fresh"] == 1.0
    result = analysis.analyze(alarms, rows, votes, fresh, scores, [], 0.5)
    assert result["e2a"]["primary"]["runit"]["flag_false_pct"] == 100.0
    assert result["e2a"]["primary"]["runit"]["flag_real_pct"] == 0.0
    assert result["e2a"]["primary"]["runit"]["passes_bars"] is True
    json.dumps(result)


def test_real_alarm_that_already_passes_is_dropped():
    alarms, rows, votes, fresh, scores = _fixture()
    for s in scores:
        s["evalplus"] = True
    o = analysis.outcomes(alarms, rows, votes, fresh, analysis.Scores(scores), "evalplus")
    assert "r1" not in o and "f1" in o


def test_early_exit_is_not_a_pass():
    assert not passes("import sys\nsys.exit(0)\nassert False\n", 10)
    assert passes("x = 1\n", 10)


def test_huge_output_is_capped():
    from lab.sandbox import run_python
    rc, out = run_python("while True:\n    print('x' * 1000)\n", 2)
    assert rc != 0 and len(out) <= 1_000_000


def test_error_rows_retry_then_settle(tmp_path):
    path = tmp_path / "rows.jsonl"
    error = json.dumps({"alarm": "a", "seed": 1, "error": "down"}) + "\n"
    path.write_text(error)
    row = experiments.latest_rows(path, experiments.alarm_key)["a", 1]
    assert not experiments.settled(row)
    path.write_text(error * 3)
    assert experiments.settled(experiments.latest_rows(path, experiments.alarm_key)["a", 1])
    path.write_text(error + json.dumps({"alarm": "a", "seed": 1, "codes": {}}) + "\n" + error)
    assert "error" not in experiments.latest_rows(path, experiments.alarm_key)["a", 1]


def test_hidden_except_leaves_out_every_shown_test():
    from lab import data
    task = {"entry_point": "add", "test": "def check(candidate):\n    assert candidate(1, 1) == 2\n    assert candidate(1, 2) == 9\n"}
    assert not data.passes_hidden(task, CODE)
    assert data.passes_hidden_except(task, CODE, ["assert candidate(1, 2) == 9"])
    assert not data.passes_hidden_except(task, CODE, ["assert candidate(1, 1) == 2"])
    assert data.passes_hidden_except(task, CODE, ["assert candidate(1, 1) == 2", "assert candidate(1, 2) == 9"])


def test_test_writer_does_not_cache_failures():
    from lab import sets as sets_mod
    from lab.model import ModelError

    class Down:
        def chat(self, *a, **k):
            raise ModelError("down")

    class Sink:
        def write(self, _):
            raise AssertionError("failed calls must not be written")

        def flush(self):
            pass

    bank = {}
    writer = sets_mod.TestWriter(Down(), bank, Sink(), max_failures=2)
    assert writer.get({"name": "t", "prompt": "p"}, 1) == [] and not bank
    with pytest.raises(SystemExit):
        writer.get({"name": "t", "prompt": "p"}, 1)


def _parallel_setup(tmp_path, monkeypatch, n_alarms=6):
    """Temp files and two-task alarm set so several alarms share one (task, seed)."""
    import threading
    monkeypatch.setattr(experiments, "ROWS", tmp_path / "rows.jsonl")
    monkeypatch.setattr(experiments, "FRESH", tmp_path / "fresh.jsonl")
    alarms = [{"id": "a%d" % i, "set": "primary", "task": "t%d" % (i % 2), "code": CODE,
               "passing": ["assert add(1, 1) == 2"], "test": "assert add(1, 2) == 4", "output": "3"}
              for i in range(n_alarms)]
    monkeypatch.setattr(experiments.sets, "load_alarms", lambda: alarms)
    bench = {"t0": {"prompt": "def add(a, b):\n    pass\n"}, "t1": {"prompt": "def add(a, b):\n    pass\n"}}
    monkeypatch.setattr(experiments.data, "benchmarks", lambda: bench)
    return alarms, threading


def test_parallel_run_alarms_writes_each_row_and_fresh_once(tmp_path, monkeypatch):
    pytest.importorskip("lab.prompts")
    import time as _time
    alarms, threading = _parallel_setup(tmp_path, monkeypatch)
    lock, state = threading.Lock(), {"now": 0, "peak": 0}

    class Slow(Fake):
        def chat(self, *a, **k):
            with lock:
                state["now"] += 1
                state["peak"] = max(state["peak"], state["now"])
            _time.sleep(0.01)
            with lock:
                state["now"] -= 1
            return Fake.chat(self, *a, **k)

    assert experiments.run_alarms(Slow(), experiments.Breaker(5, 10), log=lambda *_: None, workers=4)
    rows = [json.loads(l) for l in open(experiments.ROWS)]
    fresh = [json.loads(l) for l in open(experiments.FRESH)]
    assert sorted((r["alarm"], r["seed"]) for r in rows) == sorted((a["id"], s) for a in alarms for s in experiments.SEEDS)
    assert sorted((f["task"], f["seed"]) for f in fresh) == sorted((t, s) for t in ("t0", "t1") for s in experiments.SEEDS)
    assert state["peak"] > 1
    # A second run finds everything settled and calls the model zero times.
    again = Slow()
    assert experiments.run_alarms(again, experiments.Breaker(5, 10), log=lambda *_: None, workers=4)
    assert again.calls == 0


def test_parallel_breaker_stops_and_keeps_error_rows(tmp_path, monkeypatch):
    alarms, _ = _parallel_setup(tmp_path, monkeypatch, n_alarms=10)

    class Down:
        calls = 0
        def chat(self, *a, **k):
            raise experiments.model_mod.ModelError("down")

    with pytest.raises(SystemExit):
        experiments.run_alarms(Down(), experiments.Breaker(3, 10), log=lambda *_: None, workers=4)
    rows = [json.loads(l) for l in open(experiments.ROWS)]
    assert len(rows) >= 3 and all("error" in r for r in rows)
    assert len(rows) < len(alarms) * len(experiments.SEEDS)


def test_report_traces_numbers_and_catches_typed_ones():
    from lab import report
    src = {"analysis": {"e1": [{"arm": "false", "a": "raw", "p": 0.0004}, {"arm": "real", "a": "raw", "p": 0.2}], "x": 12.34}}
    t = "<p>Gain {{analysis:x|pct}}, {{analysis:e1.[arm=real,a=raw].p|p}}, {{analysis:e1.[arm=false].p|p}}.</p>"
    assert report.render(t, src) == "<p>Gain 12.3%, p = 0.200, p < 0.001.</p>"
    assert report.problems(t, src) == []
    assert any("typed by hand" in p for p in report.problems(t + "<p>we gained 42%</p>", src))
    assert any("unresolved" in p for p in report.problems("{{analysis:e1.[arm=none].p}}", src))
    assert any("TODO" in p for p in report.problems("TODO: write", src))


def test_e4_fresh_loop_picks_fresh_solution_that_passes_remaining_tests():
    from lab import followup
    task = {"prompt": "def add(a, b):\n    pass\n"}
    broken = "def add(a, b):\n    return a - b\n"
    tests = ["assert add(1, 1) == 2", "assert add(2, 2) == 4"]
    out = followup.run_fresh_loop(Fake(), task, broken, tests, 1, [broken, CODE, CODE])
    assert out["stop"] == "fresh_selected" and out["code"] == CODE


def test_e4_selection_is_by_order_and_waits_for_unsettled(monkeypatch):
    from lab import followup
    monkeypatch.setattr(followup, "TARGET", 2)
    rows = {"a": {"first_failed": True, "plain": {}}, "b": {"first_failed": False}, "d": {"first_failed": True, "plain": {}}}
    out, complete = followup.selected(rows, ["a", "b", "c", "d"])
    assert [r for r in out] == [rows["a"]] and not complete
    rows["c"] = {"first_failed": True, "plain": {}}
    out, complete = followup.selected(rows, ["a", "b", "c", "d"])
    assert complete and out == [rows["a"], rows["c"]]
