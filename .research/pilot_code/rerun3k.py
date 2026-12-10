"""Rerun the dev pilot with the length cap raised to CAP tokens for every call (all arms equally).
Reuses earlier outputs that were not cut off (same prompt+seed gives the same text); regenerates the cut-off ones.
Reflexion is rerun in full. Pilot only; never commit."""
import json, sys, time, ast
from concurrent.futures import ThreadPoolExecutor, as_completed
from common import *
import ksw
from lab import experiments
B = data.benchmarks(); ksw.B = B
m = Qwen35()

def compiles(c):
    if not c: return False
    try: ast.parse(c); return True
    except Exception: return False

old_pool = jl_read(PILOT + '/pool.jsonl')
old_rows = {r['task']: r for r in jl_read(PILOT + '/ksw_rows.jsonl')}
t0 = time.time()
stats = dict(c0_regen=0, cand_regen=0, new_alarm=0, lost_alarm=0)

def do_pool(r):
    r = dict(r); t = B[r['task']]
    if not compiles(r['first']):
        r['first_old'] = r['first']
        r['first'] = agents.write_solution(m, t['prompt'], 1)
        r['regen'] = True
        if r['first'] and r['tests']:
            ok, fb, passed, failed = agents.feedback(r['first'], r['tests'])
            r['self_pass'] = ok; r['n_failed'] = len(failed)
        r['evalplus'] = bool(r['first']) and data.passes_evalplus(t, r['first'])
    return r

with ThreadPoolExecutor(4) as ex:
    pool = list(ex.map(do_pool, old_pool))
stats['c0_regen'] = sum(1 for r in pool if r.get('regen'))
with open(PILOT + '/pool.jsonl', 'w') as f:
    for r in pool: f.write(json.dumps(r) + '\n')
print('pool done', stats, '%.0fs' % (time.time() - t0), flush=True)

alarms = [r for r in pool if r.get('self_pass') is False and data.plus_record(r['task']) is not None]
old_alarm = set(old_rows)
stats['new_alarm'] = sum(1 for r in alarms if r['task'] not in old_alarm)
stats['lost_alarm'] = len(old_alarm - {r['task'] for r in alarms})
print('alarms', len(alarms), stats, flush=True)

def do_row(p):
    n = p['task']; t = B[n]; c0, tests = p['first'], p['tests']
    old = old_rows.get(n)
    if old:
        cands = list(old['cands'][:4]); calls = old['calls']
        for i in range(4):
            if not compiles(cands[i]):
                cands[i] = agents.write_solution(m, t['prompt'], 100 + i, ksw.RESAMPLE_T); stats['cand_regen'] += 1
    else:
        cands = [agents.write_solution(m, t['prompt'], 100 + i, ksw.RESAMPLE_T) for i in range(4)]
        calls = list(dict.fromkeys(ksw.gen_inputs(m, t) + ksw.test_calls(tests, t['entry_point'])))
    refl = experiments.run_full_loop(m, t, c0, tests, 1, False, [])['code']
    return {'task': n, 'cands': cands, 'calls': calls, 'reflexion': refl, 'c0_changed': bool(p.get('regen'))}

done = {r['task'] for r in jl_read(PILOT + '/rows3k.jsonl')}
with open(PILOT + '/rows3k.jsonl', 'a') as f, ThreadPoolExecutor(3) as ex:
    futs = {ex.submit(do_row, p): p['task'] for p in alarms if p['task'] not in done}
    for i, fu in enumerate(as_completed(futs)):
        try: row = fu.result()
        except Exception as e: print('ERR', futs[fu], repr(e)[:200], flush=True); continue
        f.write(json.dumps(row) + '\n'); f.flush()
        print(i, futs[fu], '%.0fs calls=%d' % (time.time() - t0, m.calls), stats, flush=True)
print('FINISHED', stats)
