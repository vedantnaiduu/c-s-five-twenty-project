"""Pilot: Keep-or-Switch (incumbent-guarded behavioral consensus) vs Reflexion, blind resample, plurality.

Only on 'alarm' tasks: the first answer fails at least one of the model's own tests.
One model (qwen3.5, no thinking) plays every role. Pilot only; never commit.
"""
import ast, hashlib, json, random, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from common import *
from lab import experiments
from lab.sandbox import PRELUDE, run_python, TIMEOUT_RC

OUT = PILOT + '/ksw_rows.jsonl'
import os
K = int(os.environ.get('K', 4))                 # blind resamples
RESAMPLE_T = 0.8
INPUT_PROMPT = (
    "You write test INPUTS (not expected outputs) for a Python function.\n"
    "Write 8 different calls to `{fn}` that are valid according to the description: typical cases, "
    "edge cases the description allows (empty, single element, boundaries, ties), and one larger case.\n"
    "Output ONLY the calls, one per line, like `{fn}(...)`. No asserts, no expected values, no comments.\n\n"
    "[function]:\n{prompt}"
)

RUNNER = r'''
import json as _j, signal as _s
def _h(*a): raise TimeoutError()
_s.signal(_s.SIGALRM, _h)
_res = []
for _c in %r:
    try:
        _s.alarm(2)
        _v = eval(_c)
        _s.alarm(0)
        _r = repr(_v)[:200]
    except BaseException as _e:
        _s.alarm(0)
        _r = 'EXC:' + type(_e).__name__
    _res.append(_r)
print('@@OUT' + _j.dumps(_res))
'''


def behavior(code, calls):
    if not code or not calls:
        return None
    rc, out = run_python(PRELUDE + code + "\n" + RUNNER % (calls,), 60)
    i = out.rfind('@@OUT')
    if rc == TIMEOUT_RC or i < 0:
        return ['CRASH'] * len(calls)
    return json.loads(out[i + 5:].strip().splitlines()[0])


def gen_inputs(m, task, seed=7):
    fn = task['entry_point']
    text = m.chat([{"role": "user", "content": INPUT_PROMPT.format(fn=fn, prompt=task['prompt'])}], seed, 600, 0.2)
    calls = []
    for line in text.replace('```python', '').replace('```', '').splitlines():
        line = line.strip().rstrip(',;')
        if line.startswith(fn + '('):
            try:
                node = ast.parse(line, mode='eval').body
                if isinstance(node, ast.Call):
                    calls.append(line)
            except SyntaxError:
                pass
    return list(dict.fromkeys(calls))[:10]


def test_calls(tests, fn):
    """Inputs of the model's own asserts (left side call), with no expected values."""
    out = []
    for t in tests:
        try:
            node = ast.parse(t).body[0].test
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and getattr(sub.func, 'id', None) == fn:
                    out.append(ast.unparse(sub) if hasattr(ast, 'unparse') else None)
                    break
        except Exception:
            pass
    return [c for c in out if c]


def own_passed(code, tests):
    return len(agents.feedback(code, tests)[2]) if code else -1


def clusters(progs, calls):
    """progs: list of (label, code). Returns {signature: [labels]} over programs with code."""
    out = {}
    for label, code in progs:
        b = behavior(code, calls)
        if b is None:
            continue
        out.setdefault(json.dumps(b), []).append(label)
    return out


def run_task(m, name, prow):
    task = B[name]
    c0, tests = prow['first'], prow['tests']
    row = {'task': name}
    # Blind resamples: never see c0, tests, or any feedback.
    cands = [agents.write_solution(m, task['prompt'], 100 + i, RESAMPLE_T) for i in range(K)]
    calls = gen_inputs(m, task)
    calls_all = list(dict.fromkeys(calls + test_calls(tests, task['entry_point'])))
    row.update(cands=cands, calls=calls_all)
    # Arm: plain Reflexion (paper loop, up to 4 retries).
    row['reflexion'] = None if os.environ.get('SKIP_REFL') else experiments.run_full_loop(m, task, c0, tests, 1, False, [])['code']
    # Arm: blind resample, first that passes all own tests, else c0.
    row['resample'] = next((c for c in cands[:4] if c and agents.feedback(c, tests)[0]), c0)
    progs = [('c0', c0)] + [('r%d' % i, c) for i, c in enumerate(cands[:4])]
    code_of = dict(progs)
    cl = clusters(progs, calls_all)
    own = {lab: own_passed(code_of[lab], tests) for lab, _ in progs}
    row['clusters'] = list(cl.values()); row['own'] = own
    rank = sorted(cl.values(), key=lambda g: (-len(g), 'c0' not in g))
    pick = lambda g: sorted(g, key=lambda l: (l != 'c0', -own[l]))[0]
    # Arm: plurality (MBR-exec style), ties go to the cluster with c0.
    row['plurality'] = code_of[pick(rank[0])] if rank else c0
    # Arm: Keep-or-Switch. Switch only if c0 stands alone and >=3 of 4 fresh programs agree.
    c0_group = next((g for g in cl.values() if 'c0' in g), ['c0'])
    best = max((g for g in cl.values() if 'c0' not in g), key=len, default=[])
    switch = len(c0_group) == 1 and len(best) >= 3
    row['ksw_switch'] = switch
    row['ksw'] = code_of[sorted(best, key=lambda l: -own[l])[0]] if switch else c0
    # H4 footprint: share of inputs where Reflexion's final code behaves differently from c0.
    b0, b1 = behavior(c0, calls_all), behavior(row['reflexion'], calls_all) if row['reflexion'] else None
    row['refl_footprint'] = (sum(x != y for x, y in zip(b0, b1)) / len(b0)) if b0 and b1 else None
    return row


if __name__ == '__main__':
    B = data.benchmarks()
    m = Qwen35(sys.argv[2] if len(sys.argv) > 2 else MODEL)
    pool = [r for r in jl_read(PILOT + '/pool.jsonl') if r.get('self_pass') is False]
    order = sorted(pool, key=lambda r: hashlib.sha256(r['task'].encode()).hexdigest())
    done = {r['task'] for r in jl_read(OUT)}
    todo = [r for r in order if r['task'] not in done][: int(sys.argv[1])]
    t0 = time.time()
    with open(OUT, 'a') as f, ThreadPoolExecutor(4) as ex:
        futs = {ex.submit(run_task, m, r['task'], r): r['task'] for r in todo}
        for i, fut in enumerate(as_completed(futs)):
            try:
                row = fut.result()
            except Exception as e:
                print('ERR', futs[fut], repr(e)[:200], flush=True); continue
            f.write(json.dumps(row) + '\n'); f.flush()
            print(i, futs[fut], 'switch' if row['ksw_switch'] else 'keep', '%.0fs' % (time.time() - t0), m.calls, flush=True)
