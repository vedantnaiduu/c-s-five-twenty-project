"""Streams tasks in a fixed hashed order: first answer + own tests; if it fails its own tests, run all arms."""
import hashlib, json, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from common import *
import ksw
B = data.benchmarks(); ksw.B = B
m = Qwen35()
TARGET, MAX_H = int(sys.argv[1]), float(sys.argv[2])
POOL, OUT = PILOT + '/pool.jsonl', ksw.OUT
order = sorted(B, key=lambda n: hashlib.sha256(('pilot-dev:' + n).encode()).hexdigest())
pool = {r['task']: r for r in jl_read(POOL)}
done = {r['task'] for r in jl_read(OUT)}
t0 = time.time()
def one(n):
    r = pool.get(n)
    if r is None:
        t = B[n]
        first = agents.write_solution(m, t['prompt'], 1)
        tests = agents.generate_tests(m, t['prompt'], 5)
        r = {'task': n, 'first': first, 'tests': tests}
        if first and tests:
            ok, fb, passed, failed = agents.feedback(first, tests)
            r['self_pass'] = ok; r['n_failed'] = len(failed)
        r['evalplus'] = bool(first) and data.passes_evalplus(t, first)
        r['new'] = True
    row = ksw.run_task(m, n, r) if r.get('self_pass') is False and n not in done else None
    return r, row
alarms = len(done)
with open(POOL, 'a') as fp, open(OUT, 'a') as fo, ThreadPoolExecutor(4) as ex:
    it = iter(order); running = set()
    def fill():
        while len(running) < 4 and alarms < TARGET and time.time() - t0 < MAX_H * 3600:
            n = next(it, None)
            if n is None: return
            if n in done or (n in pool and pool[n].get('self_pass') is not False): continue
            running.add(ex.submit(one, n))
    fill()
    while running:
        f = next(as_completed(running)); running.discard(f)
        try:
            r, row = f.result()
        except Exception as e:
            print('ERR', repr(e)[:200], flush=True); fill(); continue
        if r.pop('new', False):
            pool[r['task']] = r; fp.write(json.dumps(r) + '\n'); fp.flush()
        if row:
            alarms += 1; done.add(r['task']); fo.write(json.dumps(row) + '\n'); fo.flush()
        print('%5.0fs calls=%d pool=%d alarms=%d %s %s' % (time.time() - t0, m.calls, len(pool), alarms, r['task'], 'ALARM' if row else ''), flush=True)
        fill()
print('FINISHED', alarms)
