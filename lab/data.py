"""Benchmarks, saved GPT-4 answers, reference solutions and hidden-test parsing."""
import ast
import json
import re

from . import paths
from .sandbox import PRELUDE, passes, run_python

HE_BASE = "simple_human_eval_py_logging/humaneval-py..gz_simple_1_gpt-4_pass_at_k_1_py.jsonl"
HE_REFL = "reflexion_humaneval_py_pass_at_1/reflexion_humaneval_py_pass_at_1.jsonl"
MB_BASE = "simple_mbpp_py/mbpp-py._simple_1_gpt-4_pass_at_k_1_py.jsonl"
MB_BASE2_GLOB = "simple_mbpp_py2"
MB_REFL = "reflexion_mbpp_py/mbpp-py._reflexion_5_gpt-4_pass_at_k_1_py.jsonl"


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def benchmarks():
    he = load_jsonl(paths.BENCH / "humaneval-py.jsonl")
    mb = load_jsonl(paths.BENCH / "mbpp-py.jsonl")
    return {t["name"]: t for t in he + mb}


def _evalplus():
    he = {x["task_id"]: x for x in load_jsonl(paths.EVALPLUS / "HumanEvalPlus-OriginFmt.jsonl")}
    mb = {str(x["task_id"]): x for x in load_jsonl(paths.EVALPLUS / "MbppPlus-OriginFmt.jsonl")}
    return he, mb


_EP = None


def plus_record(name):
    """Matching EvalPlus record for a benchmark task name, or None."""
    global _EP
    if _EP is None:
        _EP = _evalplus()
    m = re.match(r"HumanEval_(\d+)_", name)
    if m:
        return _EP[0].get("HumanEval/" + m.group(1))
    m = re.match(r"mbpp_(\d+)_", name)
    return _EP[1].get(m.group(1)) if m else None


def family(name):
    return "he" if name.startswith("HumanEval") else "mb"


def reference(task):
    rec = plus_record(task["name"])
    if not rec:
        return None
    source = task["prompt"] + rec["canonical_solution"] if "canonical_solution" in rec else rec["code"]
    # EvalPlus marks input contracts with this comment; the Programmer must not see them.
    return "\n".join(line for line in source.splitlines() if "$_CONTRACT_$" not in line) + "\n"


def with_prompt(task, solution):
    """Saved HumanEval Reflexion answers can omit the signature."""
    if solution and not re.search(r"^\s*def\s+" + re.escape(task["entry_point"]), solution, re.M):
        return task["prompt"] + solution
    return solution


def log_key(row):
    if row.get("name"):
        return row["name"]
    return "HumanEval_" + row["task_id"].split("/")[1]


def _log_lookup(rows):
    return {log_key(r): r for r in rows}


def saved_answers(relpath):
    """Log rows keyed so both 'HumanEval_N' and full benchmark names resolve."""
    return _log_lookup(load_jsonl(paths.LOGS / relpath))


def saved_row(logs, name):
    return logs.get(name) or logs.get("_".join(name.split("_")[:2]))


def hidden_asserts(task):
    """Top-level single-line asserts of check(), or None if check() does more."""
    tree = ast.parse(task["test"])
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "check"]
    if not found:
        return None
    out = []
    for node in found[0].body:
        if isinstance(node, ast.Assert):
            if node.end_lineno != node.lineno:
                return None
            out.append(ast.get_source_segment(task["test"], node))
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        else:
            return None
    return out or None


def show_assert(task, raw):
    return re.sub(r"\bcandidate\b", task["entry_point"], raw)


def passes_hidden(task, code, timeout=15):
    if not code:
        return False
    return passes(PRELUDE + code + "\n" + task["test"] + "\ncheck(%s)\n" % task["entry_point"], timeout)


def passes_hidden_except(task, code, shown, timeout=15):
    """Hidden tests minus every hidden test the model saw. Nothing left means no evidence."""
    if not code:
        return False
    rest = [a for a in hidden_asserts(task) if a not in set(shown)]
    if not rest:
        return True
    body = "".join("    " + a + "\n" for a in rest)
    return passes(PRELUDE + code + "\ndef check(candidate):\n" + body + "check(%s)\n" % task["entry_point"], timeout)


def stub_code(task):
    """Code that is wrong on every input: used to find tests that pass anything."""
    return ("class _Never:\n    def __eq__(self, other):\n        return False\n"
            "def %s(*a, **k):\n    return _Never()\n" % task["entry_point"])


def passes_evalplus(task, code, timeout=75):
    """None when the task has no EvalPlus record."""
    rec = plus_record(task["name"])
    if rec is None:
        return None
    if not code:
        return False
    tail = "\ncheck(%s)\n" % task["entry_point"] if family(task["name"]) == "he" else "\n"
    return passes(PRELUDE + code + "\n" + rec["test"] + tail, timeout)


def _literal_cases(test_source):
    """(inputs, results) from an EvalPlus test when both are plain literals."""
    tree = ast.parse(test_source)
    scopes = [tree.body] + [n.body for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "check"]
    values = {}
    for body in scopes:
        for node in body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("inputs", "results"):
                    try:
                        values[name] = ast.literal_eval(node.value)
                    except (ValueError, SyntaxError):
                        return None
    if "inputs" in values and "results" in values and len(values["inputs"]) == len(values["results"]):
        return values["inputs"], values["results"]
    return None


def evalplus_asserts(task, limit=400):
    """EvalPlus cases rewritten as single asserts, shortest source first."""
    rec = plus_record(task["name"])
    if rec is None:
        return []
    cases = _literal_cases(rec["test"])
    if not cases:
        return []
    out = []
    for inp, exp in list(zip(*cases))[:limit]:
        if not isinstance(inp, (list, tuple)):
            continue
        text = "assert %s(%s) == %r" % (task["entry_point"], ", ".join(repr(a) for a in inp), exp)
        if len(text) <= 200:
            out.append(text)
    return sorted(out, key=len)


def first_failing(code, tests, timeout=30):
    """Indices of tests that fail or error, stopping at 5. Runs in one process."""
    script = PRELUDE + code + """
_tests = %r
_bad = []
for _i, _t in enumerate(_tests):
    try:
        exec(_t)
    except BaseException:
        _bad.append(_i)
        if len(_bad) >= 5:
            break
print('@@' + repr(_bad))
""" % (tests,)
    rc, out = run_python(script, timeout)
    i = out.rfind("@@")
    if i < 0:
        return []
    try:
        return ast.literal_eval(out[i + 2:].strip())
    except (ValueError, SyntaxError):
        return []
