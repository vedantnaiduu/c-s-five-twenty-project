"""Offline: does model-free input fuzzing separate correct from wrong candidates? No model calls."""
import ast, json, sys
from collections import Counter
sys.argv = sys.argv[:1] + sys.argv[1:]
import selbench as S, analyze2 as A
from fuzz import fuzz


def compiles(c):
    try:
        ast.parse(c); return True
    except Exception:
        return False


def analyse(t, nfuzz=150, drop_noncompiling=True):
    labels = ['c0'] + ['r%d' % i for i in range(len(t['cands']))]
    code = dict(zip(labels, [t['c0']] + t['cands']))
    if drop_noncompiling:
        code = {l: c for l, c in code.items() if c and compiles(c)}
    fn = S.B[t['task']]['entry_point']
    base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    calls = base + fuzz(base, fn, nfuzz, seed=7)
    gs, valid, beh = A.groups(list(code.items()), calls)
    ok = {l: S.label(t['task'], c) for l, c in code.items()}
    return {'task': t['task'], 'groups': gs, 'ok': ok, 'okall': {l: S.label(t['task'], c) for l, c in zip(labels, [t['c0']] + t['cands'])},
            'nvalid': len(valid), 'present': list(code)}


def decide(r, rule, t=2):
    gs = r['groups']; present = r['present']
    order = {l: i for i, l in enumerate(['c0'] + ['r%d' % i for i in range(16)])}
    fresh = [[l for l in g if l != 'c0'] for g in gs]
    fresh = sorted([g for g in fresh if g], key=lambda g: (-len(g), order[g[0]]))
    c0g = next((g for g in gs if 'c0' in g), None)
    if rule == 'plurality':
        if not gs: return 'c0'
        best = sorted(gs, key=lambda g: (-len(g), min(order[l] for l in g)))[0]
        return 'c0' if 'c0' in best else min(best, key=order.get)
    if rule == 'kos':
        if c0g is None:  # first answer does not even compile
            return fresh[0][0] if fresh and len(fresh[0]) >= t and (len(fresh) == 1 or len(fresh[1]) < len(fresh[0])) else 'c0'
        if len(c0g) > 1: return 'c0'
        big = [g for g in fresh if len(g) >= t]
        return min(big[0], key=order.get) if len(big) == 1 else 'c0'
    raise ValueError(rule)


if __name__ == '__main__':
    nf = int(sys.argv[1]) if len(sys.argv) > 1 else 150
    res = [analyse(t, nf) for t in S.load()]
    json.dump(A.EP, open(A.CACHE_P, 'w')); json.dump(A.BCACHE, open(A.BCACHE_P, 'w'))
    mixed = sum(1 for r in res for g in r['groups'] if len({r['ok'][l] for l in g}) > 1)
    print('nfuzz', nf, 'mixed groups (correct+wrong together):', mixed, 'of', sum(len(r['groups']) for r in res))
    for rule, t in [('kos', 2), ('kos', 3), ('plurality', 0)]:
        P = Bk = F = 0
        for r in res:
            ch = decide(r, rule, t); a = r['okall']['c0']; b = r['okall'][ch]
            P += b; Bk += a and not b; F += (not a) and b
        print('%-10s t=%d pass %d broke %d fixed %d' % (rule, t, P, Bk, F))
    for r in res:
        if not r['okall']['c0'] and any(r['okall'].values()):
            print(r['task'], [[(l, int(r['ok'][l])) for l in g] for g in r['groups']], 'kos2->', decide(r, 'kos', 2), 'plur->', decide(r, 'plurality'))
