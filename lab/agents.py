"""The agents: Programmer, Test Writer, Reflector, and the two Test Checkers."""
import ast
import random
import re

from .prompts import load
from .sandbox import exec_test

NOT_AVAILABLE = "(not available)"
MESSAGES = ("raw", "reflection_plus", "reflection_only")
FRESH_TEMPERATURE = 0.6
OPINION_SYSTEM = (
    "You review automatically generated unit tests. A test failed against an implementation. "
    "Decide whether the test's expected result correctly follows from the function description. "
    "Do not assume the implementation is correct and do not assume the test is correct. "
    "Work out the correct result for the test's input from the description alone, then compare "
    "it with the test's expected result."
)
OPINION_USER = (
    "[function description]:\n%s\n\n[failing test]:\n%s\n\n[implementation returned]:\n%s\n\n"
    "Reason in at most 5 sentences, then end with exactly one line, either:\n"
    "VERDICT: TEST_WRONG\nor\nVERDICT: TEST_RIGHT"
)
_P = None


def _prompts():
    global _P
    if _P is None:
        _P = load()
    return _P


def parse_code(text):
    m = re.search(r"```(?:python|py)?\n(.*?)\n```", text, re.S)
    if m:
        return m.group(1)
    return text if "def " in text else ""


def generate_tests(model, signature, seed, max_tests=6):
    P = _prompts()
    out = model.chat([
        {"role": "system", "content": P["PY_TEST_GENERATION_CHAT_INSTRUCTION"]},
        {"role": "user", "content": P["PY_TEST_GENERATION_FEW_SHOT"] + "\n\n[func signature]:\n" + signature + "\n\n[unit tests]:"},
    ], seed, 700)
    tests = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("assert"):
            try:
                ast.parse(line)
                tests.append(line)
            except SyntaxError:
                pass
    tests = list(dict.fromkeys(tests))
    random.Random(seed).shuffle(tests)
    return tests[:max_tests]


def write_solution(model, signature, seed, temperature=0.2):
    P = _prompts()
    return parse_code(model.chat([
        {"role": "system", "content": P["PY_SIMPLE_CHAT_INSTRUCTION"] + "\n" + P["USE_PYTHON_CODEBLOCK_INSTRUCTION"]},
        {"role": "user", "content": signature},
    ], seed, 900, temperature))


def feedback(code, tests):
    """Test results in the paper's format. Returns (all_passed, text, passed, failed)."""
    passed, failed = [], []
    for test in tests:
        ok, out = exec_test(code, test)
        if ok:
            passed.append(test)
        else:
            failed.append((test, out))
    text = "Tested passed:" + "".join("\n" + t for t in passed)
    text += "\n\nTests failed:" + "".join("\n%s # output: %s" % f for f in failed)
    return not failed, text, passed, failed


def reflect(model, code, fb, seed):
    P = _prompts()
    return model.chat([
        {"role": "system", "content": P["PY_SELF_REFLECTION_CHAT_INSTRUCTION"]},
        {"role": "user", "content": P["PY_SELF_REFLECTION_FEW_SHOT"] + "\n\n[function impl]:\n```python\n" + code + "\n```\n\n[unit test results]:\n" + fb + "\n\n[self-reflection]:"},
    ], seed, 300).strip()


def retry(model, signature, previous, fb, reflection, seed):
    P = _prompts()
    return parse_code(model.chat([
        {"role": "system", "content": P["PY_REFLEXION_CHAT_INSTRUCTION"] + "\n" + P["USE_PYTHON_CODEBLOCK_INSTRUCTION"]},
        {"role": "user", "content": P["PY_REFLEXION_FEW_SHOT_ADD"]},
        {"role": "assistant", "content": "```python\n" + previous + "\n```"},
        {"role": "user", "content": "[unit test results from previous impl]:\n" + fb + "\n\n[reflection on previous impl]:"},
        {"role": "assistant", "content": reflection},
        {"role": "user", "content": "[improved impl]:\n" + signature},
    ], seed))


def message_inputs(kind, fb, reflection):
    """What each message condition shows the Programmer: (test feedback, reflection)."""
    return {
        "raw": (fb, NOT_AVAILABLE),
        "reflection_plus": (fb, reflection),
        "reflection_only": (NOT_AVAILABLE, reflection),
    }[kind]


def opinion_check(model, signature, test, output, seed):
    """'TEST_WRONG', 'TEST_RIGHT', or None if no verdict could be parsed."""
    text = model.chat([
        {"role": "system", "content": OPINION_SYSTEM},
        {"role": "user", "content": OPINION_USER % (signature, test, output)},
    ], seed, 400)
    found = re.findall(r"VERDICT:\s*\**\s*(TEST_WRONG|TEST_RIGHT)", text)
    return found[-1] if found else None


def votes(solutions, test, output):
    """One vote per solution: 'test', 'code', 'other', or 'none' for an empty solution."""
    out = []
    for solution in solutions:
        if not solution:
            out.append("none")
            continue
        ok, seen = exec_test(solution, test)
        out.append("test" if ok else "code" if seen == output else "other")
    return out


def judged_wrong(vote_list):
    """More votes for the code than the test means the test is judged wrong. Ties retry."""
    return vote_list.count("code") > vote_list.count("test")


def unanimous(vote_list):
    return len(set(vote_list)) == 1 and vote_list[0] in ("code", "test")
