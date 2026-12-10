"""Hybrid test (pre-registered Dec 9, before seeing next-42 results).

Arms per alarm task:
  kos     : KoS v2 (soft-MBR proposal over 4 blind resamples + prediction check). Same as propose_verify.py pred.
  refl    : plain Reflexion output.
  reflchk : Reflexion output is the proposal; same prediction check decides (c0 non-compiling -> switch).
  hybrid  : if KoS switches, take KoS; else reflchk.
Next 42 is the test; original 40 is post hoc (the idea came from looking at it).
"""
import sys, json, os, hashlib
sys.argv = sys.argv[:1]
import selbench as S, analyze2 as A, softmbr
from fuzz import fuzz
from fuzzeval import compiles
from common import Qwen35, jl_read
from lab import experiments

orig = {r['task'] for r in json.load(open('selbench_offline.json'))}
RC_P = 'refl_cache.jsonl'
RC = {r['task']: r['code'] for r in jl_read(RC_P)}
m = Qwen35()


def reflexion(t):
    if t['refl'] is not None:
        return t['refl']
    if t['task'] not in RC:
        code = experiments.run_full_loop(m, S.B[t['task']], t['c0'], t['tests'], 1, False, [])['code']
        RC[t['task']] = code
        open(RC_P, 'a').write(json.dumps({'task': t['task'], 'code': code}) + '\n')
    return RC[t['task']]


def check(t, prop_code):
    """Returns ('prop'|'c0', why). Same rule as propose_verify.py MODE=pred."""
    if not prop_code or not compiles(prop_code):
        return 'c0', 'proposal does not compile'
    if not (t['c0'] and compiles(t['c0'])):
        return 'prop', 'c0 broken'
    fn = S.B[t['task']]['entry_point']
    base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    calls = base + fuzz(base, fn, 150, seed=7)
    v0 = S.run_values(t['c0'], calls); v1 = S.run_values(prop_code, calls)
    diff = [i for i in range(len(calls)) if v0[i] != v1[i] and not v0[i].startswith('raises') and not v1[i].startswith('raises')]
    diff.sort(key=lambda i: len(calls[i]))
    if not diff:
        return 'c0', 'no clean disagreement'
    seed = int(hashlib.sha256(t['task'].encode()).hexdigest()[:6], 16)
    votes = []
    for i in diff[:2]:
        p = S.predict_vote(t, calls[i], seed + i * 10 + 5)
        votes.append('prop' if p is not None and p == S.lit(v1[i]) else ('c0' if p is not None and p == S.lit(v0[i]) else None))
    return ('prop' if all(x == 'prop' for x in votes) else 'c0'), 'votes %s' % votes


rows = []
for t in S.load():
    tt = dict(t); tt['cands'] = t['cands'][:4]
    labels = ['c0'] + ['r%d' % i for i in range(4)]
    code = dict(zip(labels, [t['c0']] + tt['cands']))
    ok0 = S.label(t['task'], t['c0'])
    prop, _ = softmbr.soft(tt, 150, 0)
    kos_code, kos_why = t['c0'], 'no proposal'
    if prop != 'c0':
        d, kos_why = check(t, code[prop])
        if d == 'prop': kos_code = code[prop]
    rf = reflexion(t)
    rc_code, rc_why = t['c0'], 'same as c0'
    if rf and rf != t['c0']:
        d, rc_why = check(t, rf)
        if d == 'prop': rc_code = rf
    hy_code = kos_code if kos_code != t['c0'] else rc_code
    r = dict(task=t['task'], orig=t['task'] in orig, keep=ok0, kos=S.label(t['task'], kos_code),
             refl=S.label(t['task'], rf), reflchk=S.label(t['task'], rc_code), hybrid=S.label(t['task'], hy_code),
             kos_why=kos_why, rc_why=rc_why, refl_ok=S.label(t['task'], rf))
    rows.append(r)
    print(r, flush=True)
    json.dump(A.EP, open(A.CACHE_P, 'w')); json.dump(A.BCACHE, open(A.BCACHE_P, 'w'))

json.dump(rows, open('hybrid_rows.json', 'w'), indent=1)
for split, name in [(False, 'NEXT-42 (test)'), (True, 'ORIG-40 (post hoc)')]:
    R = [r for r in rows if r['orig'] == split]
    print('\n%s n=%d' % (name, len(R)))
    for arm in ['keep', 'refl', 'kos', 'reflchk', 'hybrid']:
        print('  %-8s pass %2d broke %d fixed %d' % (arm, sum(r[arm] for r in R),
              sum(r['keep'] and not r[arm] for r in R), sum((not r['keep']) and r[arm] for r in R)))
print('FINISHED')
