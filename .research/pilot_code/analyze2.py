"""Offline re-analysis of pilot rows with the review fixes (no model calls).

Fixes from the Codex/EGM reviews: exceptions never count as agreement, outputs are normalised
(floats rounded, full repr hashed), inputs where most programs crash are dropped, representative
choice is label-free (sample order), all selection arms share one pool, and the veto threshold is swept.
"""
import hashlib, json, sys
from collections import Counter
from common import *
from lab.sandbox import PRELUDE, run_python, TIMEOUT_RC

B = data.benchmarks()
BCACHE_P = PILOT + '/beh_cache.json'
try: BCACHE = json.load(open(BCACHE_P))
except FileNotFoundError: BCACHE = {}

RUNNER = r'''
import json as _j, signal as _s, hashlib as _h
def _h2(*a): raise TimeoutError()
_s.signal(_s.SIGALRM, _h2)
def _norm(v):
    if isinstance(v, float): return round(v, 6)
    if isinstance(v, (list, tuple)): return type(v)(_norm(x) for x in v)
    if isinstance(v, dict): return {k: _norm(x) for k, x in sorted(v.items(), key=lambda kv: repr(kv[0]))}
    if isinstance(v, (set, frozenset)): return sorted((_norm(x) for x in v), key=repr)
    return v
_res = []
for _c in %r:
    try:
        _s.alarm(2)
        _v = eval(_c)
        _s.alarm(0)
        _r = _h.sha1(repr(_norm(_v)).encode()).hexdigest()[:16]
    except BaseException as _e:
        _s.alarm(0)
        _r = 'ERR'
    _res.append(_r)
print('@@OUT' + _j.dumps(_res))
'''


def behavior(code, calls):
    if not code:
        return None
    k = hashlib.sha256(json.dumps([code, calls]).encode()).hexdigest()
    if k not in BCACHE:
        rc, out = run_python(PRELUDE + code + "\n" + RUNNER % (calls,), 90)
        i = out.rfind('@@OUT')
        BCACHE[k] = ['ERR'] * len(calls) if rc == TIMEOUT_RC or i < 0 else json.loads(out[i + 5:].strip().splitlines()[0])
    return BCACHE[k]


def groups(progs, calls):
    """progs: [(label, code)]. Returns (groups, valid input indices, behaviours)."""
    beh = {l: behavior(c, calls) for l, c in progs}
    beh = {l: b for l, b in beh.items() if b is not None}
    n = len(beh)
    valid = [i for i in range(len(calls)) if sum(b[i] == 'ERR' for b in beh.values()) * 2 < n]
    sig = {}
    for l, b in beh.items():
        # An ERR on a valid input makes the program unique there (crashes never agree).
        key = tuple(b[i] if b[i] != 'ERR' else 'ERR-' + l for i in valid)
        sig.setdefault(key, []).append(l)
    return list(sig.values()), valid, beh


import ksw, os
_CALLS = {}
DISC = {r['task']: r['disc'] for r in jl_read(PILOT + '/disc_inputs.jsonl')}
def frozen_calls(row, c0, tests):
    """Generated inputs plus inputs of the FAILING self-tests only (plan rule)."""
    if row['task'] not in _CALLS:
        fn = B[row['task']]['entry_point']
        all_t = set(ksw.test_calls(tests, fn))
        failing = [t for t, _ in agents.feedback(c0, tests)[3]]
        gen = [c for c in row['calls'] if c not in all_t]
        extra = DISC.get(row['task'], []) if os.environ.get('DISC') else []
        _CALLS[row['task']] = list(dict.fromkeys(gen + ksw.test_calls(failing, fn) + extra))
    return _CALLS[row['task']]


def select(row, c0, tests, rule, t=3):
    labels = ['c0'] + ['r%d' % i for i in range(len(row['cands']))]
    code = dict(zip(labels, [c0] + row['cands']))
    gs, valid, beh = groups(list(code.items()), frozen_calls(row, c0, tests))
    if not valid or not gs:
        return c0, False, None
    g0 = next((g for g in gs if 'c0' in g), ['c0'])
    others = sorted([g for g in gs if 'c0' not in g], key=lambda g: (-len(g), labels.index(g[0])))
    if rule == 'plurality':
        top = max(len(g) for g in gs)
        best = [g for g in gs if len(g) == top]
        win = 'c0' if any('c0' in g for g in best) or len(best) > 1 else best[0][0]
    else:  # kos with threshold t
        big = [g for g in others if len(g) >= t]
        win = big[0][0] if len(g0) == 1 and len(big) == 1 else 'c0'   # ties keep c0
    fp = None
    if win != 'c0' and 'c0' in beh:
        fp = sum(beh['c0'][i] != beh[win][i] for i in valid) / len(valid)
    return code[win], win != 'c0', fp


CACHE_P = PILOT + '/ep_cache.json'
try: EP = json.load(open(CACHE_P))
except FileNotFoundError: EP = {}
def ep(task, code):
    k = hashlib.sha256((task + '\0' + (code or '')).encode()).hexdigest()
    if k not in EP: EP[k] = bool(code) and bool(data.passes_evalplus(B[task], code))
    return EP[k]


if __name__ == '__main__':
    pool = {}
    for r in jl_read(PILOT + '/pool.jsonl'): pool.setdefault(r['task'], r)
    rows = {}
    for r in jl_read(PILOT + '/ksw_rows.jsonl'): rows.setdefault(r['task'], r)
    rows = list(rows.values())
    P = [r for r in pool.values() if r.get('first')]
    n_alarm = sum(r.get('self_pass') is False for r in P)
    print('POOL: %d tasks scored; first answer passes EvalPlus %.1f%%; alarm (fails own test) %d (%.0f%%); silently wrong (no alarm, fails EvalPlus) %d'
          % (len(P), 100 * sum(bool(r['evalplus']) for r in P) / len(P), n_alarm, 100 * n_alarm / len(P),
             sum(r.get('self_pass') and not r['evalplus'] for r in P)))
    arms = {'keep-first': [], 'reflexion (<=8 calls)': [], 'blind resample (4)': [], 'plurality (5)': []}
    for t in (2, 3, 4): arms['KoS t=%d (5)' % t] = []
    ok0, fps = [], []
    for r in rows:
        p = pool[r['task']]; c0 = p['first']; o = ep(r['task'], c0); ok0.append(o)
        arms['keep-first'].append(o)
        arms['reflexion (<=8 calls)'].append(ep(r['task'], r['reflexion']))
        arms['blind resample (4)'].append(ep(r['task'], r['resample']))
        arms['plurality (5)'].append(ep(r['task'], select(r, c0, p['tests'], 'plurality')[0]))
        for t in (2, 3, 4):
            code, sw, fp = select(r, c0, p['tests'], 'kos', t)
            x = ep(r['task'], code); arms['KoS t=%d (5)' % t].append(x)
            if t == 3 and sw: fps.append((fp, o, x))
    json.dump(BCACHE, open(BCACHE_P, 'w')); json.dump(EP, open(CACHE_P, 'w'))
    n = len(rows)
    print('ALARM TASKS n=%d: first answer actually correct %d (false alarms), actually wrong %d (real alarms)' % (n, sum(ok0), n - sum(ok0)))
    print('%-24s %8s %7s %6s %6s' % ('arm', 'pass', '%', 'broke', 'fixed'))
    for a, v in arms.items():
        broke = sum(o and not x for o, x in zip(ok0, v)); fixed = sum((not o) and x for o, x in zip(ok0, v))
        print('%-24s %4d/%-3d %6.1f %6d %6d' % (a, sum(v), n, 100 * sum(v) / max(n, 1), broke, fixed))
    blocked = sum(1 for r, o, x in zip(rows, ok0, arms['KoS t=3 (5)']) if not o and not x and any(ep(r['task'], c) for c in r['cands'] if c))
    print('KoS t=3 blocked fixes (kept wrong first answer although some fresh solution passes EvalPlus): %d' % blocked)
    print('KoS t=3 switches: %d; footprint of switches (fp, first ok, final ok): %s' % (len(fps), [(round(f, 2), o, x) for f, o, x in fps]))
    # Reflexion: how often did it change behaviour at all (stuck) and its footprint by outcome
    same = sum(1 for r in rows if r['reflexion'] == pool[r['task']]['first'])
    print('Reflexion final code identical to first answer: %d/%d' % (same, n))
    fb = [(r.get('refl_footprint'), o, x) for r, o, x in zip(rows, ok0, arms['reflexion (<=8 calls)']) if r.get('refl_footprint') is not None]
    br = [f for f, o, x in fb if o and not x]; fx = [f for f, o, x in fb if not o and x]
    au = (sum((a > b) + .5 * (a == b) for a in br for b in fx) / (len(br) * len(fx))) if br and fx else None
    print('Reflexion footprint broke=%s fixed=%s AUROC=%s' % ([round(x, 2) for x in br], [round(x, 2) for x in fx], au))
