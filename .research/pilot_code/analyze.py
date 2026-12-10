import json, hashlib
from common import *
B = data.benchmarks()
CACHE = PILOT + '/ep_cache.json'
try: cache = json.load(open(CACHE))
except FileNotFoundError: cache = {}
def ep(task, code):
    k = hashlib.sha256((task + '\0' + (code or '')).encode()).hexdigest()
    if k not in cache: cache[k] = bool(code) and data.passes_evalplus(B[task], code)
    return cache[k]
pool = {r['task']: r for r in jl_read(PILOT + '/pool.jsonl')}
rows = jl_read(PILOT + '/ksw_rows.jsonl')
ARMS = ['keep', 'reflexion', 'resample', 'plurality', 'ksw']
res = {a: [] for a in ARMS}; c0ok = []; fp = []
for r in rows:
    c0 = pool[r['task']]['first']; ok0 = pool[r['task']]['evalplus']; c0ok.append(ok0)
    for a in ARMS:
        res[a].append(ep(r['task'], c0 if a == 'keep' else r[a]))
    if r.get('refl_footprint') is not None and r['reflexion'] != c0:
        fp.append((r['refl_footprint'], ok0, res['reflexion'][-1]))
json.dump(cache, open(CACHE, 'w'))
n = len(rows)
P = [r for r in pool.values() if r.get('first') is not None]
print('pool tasks %d, first-answer EvalPlus %.1f%%, alarm rate %.1f%%' % (len(P), 100*sum(r['evalplus'] for r in P)/len(P), 100*sum(r.get('self_pass') is False for r in P)/len(P)))
print('alarm tasks n=%d, first answer actually correct: %d (false alarms), wrong: %d' % (n, sum(c0ok), n - sum(c0ok)))
for a in ARMS:
    v = res[a]; broke = sum(o and not x for o, x in zip(c0ok, v)); fixed = sum((not o) and x for o, x in zip(c0ok, v))
    print('%-10s pass %2d/%d = %5.1f%%   broke %d   fixed %d' % (a, sum(v), n, 100*sum(v)/max(n,1), broke, fixed))
print('ksw switched on %d tasks' % sum(r['ksw_switch'] for r in rows))
# footprint: does a large behavior change mark breaking correct code?
broke_fp = [f for f, o, x in fp if o and not x]; fixed_fp = [f for f, o, x in fp if not o and x]
def auroc(pos, neg):
    if not pos or not neg: return None
    return sum((p > q) + 0.5*(p == q) for p in pos for q in neg) / (len(pos)*len(neg))
print('Reflexion changed code on %d tasks; footprint broke=%s fixed=%s AUROC(broke>fixed)=%s' % (len(fp), [round(x,2) for x in broke_fp], [round(x,2) for x in fixed_fp], auroc(broke_fp, fixed_fp)))
