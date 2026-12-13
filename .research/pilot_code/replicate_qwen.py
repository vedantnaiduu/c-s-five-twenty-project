"""Reflexion replication with Qwen: first answer vs the paper's loop (up to 5 tries) on every benchmark task.

Reuses finished tasks from REUSE (comma-separated run folders, same model build); only missing ones call the model.
Scored on the original hidden tests (as in the paper) and on EvalPlus. No Keep-or-Switch arm is run here.
"""
import json, os, threading, time
from concurrent.futures import ThreadPoolExecutor
from common import *
from lab import experiments

B, m = data.benchmarks(), Qwen35()
OUT = PILOT + '/replication.jsonl'
pool, refl = {}, {}
for d in os.environ['REUSE'].split(','):
    pool.update({r['task']: r for r in jl_read(d + '/pool.jsonl')})
    refl.update({r['task']: r['reflexion'] for r in jl_read(d + '/rows4.jsonl') if r.get('reflexion')})
done = {r['task'] for r in jl_read(OUT)}
lock, t0 = threading.Lock(), time.time()


def work(n):
    t, old = B[n], pool.get(n)
    try:
        if old:
            first, tests, failed_own = old['first'], old['tests'], old.get('self_pass') is False
        else:
            first = agents.write_solution(m, t['prompt'], 1)
            tests = agents.generate_tests(m, t['prompt'], 5)
            failed_own = bool(first and tests) and not agents.feedback(first, tests)[0]
        final = first
        if failed_own:
            final = refl.get(n) or experiments.run_full_loop(m, t, first, tests, 1, False, [])['code']
        r = {'task': n, 'reused': bool(old) and (not failed_own or n in refl), 'alarm': failed_own, 'first': first, 'tests': tests, 'final': final}
        plus = data.plus_record(n) is not None
        for k, c in (('first', first), ('final', final)):
            r[k + '_hidden'] = bool(c) and bool(data.passes_hidden(t, c, 30))
            r[k + '_plus'] = (bool(c) and bool(data.passes_evalplus(t, c, 90))) if plus else None
    except Exception as e:
        print('ERR', n, repr(e)[:200], flush=True); return
    with lock:
        open(OUT, 'a').write(json.dumps(r) + '\n')
        print('%6.0fs %s%s' % (time.time() - t0, n, ' reused' if r['reused'] else ''), flush=True)


with ThreadPoolExecutor(int(os.environ.get('THREADS', 8))) as ex:
    list(ex.map(work, [n for n in sorted(B) if n not in done]))
print('FINISHED')
