"""Dec 11 data generation for exp4.py. Pilot only.

Streams tasks in the fixed hashed order. For each task: first answer and self-tests (same seeds as the earlier pilots).
For each alarm task (first answer fails a self-test, task has EvalPlus tests) it also writes:
  cands    4 blind same-prompt resamples (seeds 100-103, T=0.8)                      [as before]
  calls    model-written test inputs + inputs of the self-tests                      [as before]
  views    4 short notes on the task, each from a different instruction (change 4)
  pcands   4 blind solutions, one per note: note + original prompt (seeds 200-203, T=0.8)
  reflexion  the paper loop's final code (skipped when SKIP_REFL=1)
No step sees the first answer, the self-tests or any hidden test.

Env: N_ALARMS (stop after this many alarm rows), START/END (index range in the hashed order; dev = 0..173),
     THREADS, SKIP_REFL. Indexes >= 173 are the held-out set and need ALLOW_HELDOUT=1 (team decision).
"""
import hashlib, json, os, sys, time, threading
from concurrent.futures import ThreadPoolExecutor
from common import *
import ksw
from lab import experiments

B = data.benchmarks(); ksw.B = B
m = Qwen35()
POOL_P, ROWS_P = PILOT + '/pool.jsonl', PILOT + '/rows4.jsonl'
DEV_END = 173
START, END = int(os.environ.get('START', 0)), int(os.environ.get('END', DEV_END))
if END > DEV_END and not os.environ.get('ALLOW_HELDOUT'):
    sys.exit('END > %d touches the held-out set; set ALLOW_HELDOUT=1 only with the team\'s approval' % DEV_END)
N_ALARMS = int(os.environ.get('N_ALARMS', 10 ** 6))
ORDER = sorted(B, key=lambda n: hashlib.sha256(('pilot-dev:' + n).encode()).hexdigest())[START:END]

VIEWS = [
    "Restate the task below in your own words as a short, precise specification. Keep every requirement and every "
    "example. Do not write code.",
    "List the requirements of the task below as numbered rules: what the inputs are, what must be returned (value and "
    "type), and how each edge case that the description mentions is handled. Do not write code.",
    "Read the task below. Name the two parts of the description that a programmer is most likely to misread, and state "
    "the correct reading of each, quoting the words of the description that support it. Do not write code.",
    "Read the task below. Work through two small example inputs by hand, step by step, following the description "
    "literally, and give the result for each. Do not write code.",
]
NOTE_WRAP = ("Notes about the task, written before coding. They may help, but the function description below is "
             "authoritative.\n\n%s\n\n%s")


def view_solution(task, i):
    note = m.chat([{"role": "user", "content": VIEWS[i] + "\n\n[task]:\n" + task['prompt']}], 300 + i, 700, 0.2)
    if '[CUT OFF]' in note:
        note = note[:3000]
    code = agents.write_solution(m, NOTE_WRAP % (note.strip(), task['prompt']), 200 + i, ksw.RESAMPLE_T)
    return note, code


def one(n, pool, rows):
    t = B[n]
    r = pool.get(n)
    new = r is None
    if new:
        first = agents.write_solution(m, t['prompt'], 1)
        tests = agents.generate_tests(m, t['prompt'], 5)
        r = {'task': n, 'first': first, 'tests': tests}
        if first and tests:
            ok, fb, passed, failed = agents.feedback(first, tests)
            r['self_pass'] = ok; r['n_failed'] = len(failed)
        r['evalplus'] = bool(first) and data.passes_evalplus(t, first)
    row = None
    if r.get('self_pass') is False and data.plus_record(n) is not None and n not in rows:
        row = {'task': n}
        row['cands'] = [agents.write_solution(m, t['prompt'], 100 + i, ksw.RESAMPLE_T) for i in range(4)]
        calls = ksw.gen_inputs(m, t)
        row['calls'] = list(dict.fromkeys(calls + ksw.test_calls(r['tests'], t['entry_point'])))
        vs = [view_solution(t, i) for i in range(4)]
        row['views'] = [v for v, _ in vs]; row['pcands'] = [c for _, c in vs]
        row['reflexion'] = None if os.environ.get('SKIP_REFL') else \
            experiments.run_full_loop(m, t, r['first'], r['tests'], 1, False, [])['code']
    return n, r, new, row


if __name__ == '__main__':
    pool = {r['task']: r for r in jl_read(POOL_P)}
    rows = {r['task'] for r in jl_read(ROWS_P)}
    lock, t0 = threading.Lock(), time.time()
    state = {'alarms': len([n for n in ORDER if n in rows])}

    def work(n):
        with lock:
            if state['alarms'] >= N_ALARMS:
                return
        try:
            n, r, new, row = one(n, pool, rows)
        except Exception as e:
            print('ERR', n, repr(e)[:200], flush=True); return
        with lock:
            if new:
                pool[n] = r; open(POOL_P, 'a').write(json.dumps(r) + '\n')
            if row:
                rows.add(n); state['alarms'] += 1; open(ROWS_P, 'a').write(json.dumps(row) + '\n')
            print('%6.0fs calls=%d alarms=%d %s %s' % (time.time() - t0, m.calls, state['alarms'], n, 'ALARM' if row else ''), flush=True)

    with ThreadPoolExecutor(int(os.environ.get('THREADS', 2))) as ex:
        list(ex.map(work, ORDER))
    P = [pool[n] for n in ORDER if n in pool and pool[n].get('first')]
    print('POOL %d tasks; first answer passes EvalPlus %d; alarms %d; silently wrong (own tests pass, EvalPlus fails) %d'
          % (len(P), sum(bool(r['evalplus']) for r in P), sum(r.get('self_pass') is False for r in P),
             sum(bool(r.get('self_pass')) and r['evalplus'] is False for r in P)))
    print('FINISHED')
