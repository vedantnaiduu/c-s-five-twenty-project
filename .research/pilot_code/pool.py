"""First answer + own tests + EvalPlus truth for every task (resumable)."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from common import *
OUT = PILOT + '/pool.jsonl'
m = Qwen35(); B = data.benchmarks()
done = {r['task'] for r in jl_read(OUT)}
names = [n for n in sorted(B) if n not in done]
limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(names)
def one(n):
    t = B[n]
    first = agents.write_solution(m, t['prompt'], 1)
    tests = agents.generate_tests(m, t['prompt'], 5)
    r = {'task': n, 'first': first, 'tests': tests}
    if first and tests:
        ok, fb, passed, failed = agents.feedback(first, tests)
        r['self_pass'] = ok; r['n_failed'] = len(failed)
    r['evalplus'] = bool(first) and data.passes_evalplus(t, first)
    return r
t0 = time.time()
with open(OUT, 'a') as f, ThreadPoolExecutor(4) as ex:
    for i, fut in enumerate(as_completed([ex.submit(one, n) for n in names[:limit]])):
        try: r = fut.result()
        except Exception as e: print('ERR', e); continue
        f.write(json.dumps(r) + '\n'); f.flush()
        if i % 20 == 0: print(i, '%.0fs' % (time.time() - t0), m.calls, flush=True)
print('done', m.calls, '%.0fs' % (time.time() - t0))
