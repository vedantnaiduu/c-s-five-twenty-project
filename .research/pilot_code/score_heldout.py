"""Scores the one-pass held-out run against the Dec 12 pre-registered marks. Usage: PILOT=<dir> python score_heldout.py"""
import json, os
from math import comb

D = os.environ['PILOT']
jl = lambda f: [json.loads(l) for l in open(os.path.join(D, f))]
R, POOL, GEN = jl('exp4_rows.jsonl'), jl('pool.jsonl'), jl('rows4.jsonl')
ARMS = ['keep', 'refl', 'kos', 'm', 'a', 'ma', 'p', 'map']


def mcnemar(x, y):
    """Exact two-sided McNemar: (x-only correct, y-only correct, p)."""
    b, c = sum(r[x] and not r[y] for r in R), sum(r[y] and not r[x] for r in R)
    n = b + c
    return b, c, min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n)


n, names = len(R), [r['task'] for r in R]
print('rows %d, duplicates %d, generated %d, missing %s' % (n, n - len(set(names)), len(GEN), sorted({g['task'] for g in GEN} - set(names))))
print('rows with a missing label:', [(r['task'], a) for r in R for a in ARMS if r.get(a) is None])
ok = [r for r in R if r['keep']]
print('alarm tasks %d, first answer correct %d' % (n, len(ok)))
score = {a: sum(r[a] for r in R) for a in ARMS}
broke = {a: sum(not r[a] for r in ok) for a in ARMS}
scorable = [p for p in POOL if p['evalplus'] is not None]
alarm = set(names)
silent_ok = sum(bool(p['evalplus']) for p in scorable if p['task'] not in alarm)
for a in ARMS:
    print('%-5s correct %3d/%d  broke %2d  fixed %2d  whole benchmark %d/%d = %.1f%%' % (
        a, score[a], n, broke[a], score[a] - len(ok) + broke[a], score[a] + silent_ok, len(scorable), 100 * (score[a] + silent_ok) / len(scorable)))
b, c, p = mcnemar('kos', 'refl')
print('P1 kos-only %d refl-only %d p=%.4g -> %s' % (b, c, p, score['kos'] > score['refl'] and p < .05))
print('P2 broke %d/%d = %.2f%%, refl broke %d -> %s' % (broke['kos'], len(ok), 100 * broke['kos'] / len(ok), broke['refl'], broke['kos'] <= .02 * len(ok) and broke['kos'] < broke['refl']))
print('P3 kos %d keep %d -> %s' % (score['kos'], score['keep'], score['kos'] >= score['keep']))
dis = [r for r in R if r['log']['alarm'][0] == 'dismissed']
true = sum(r['keep'] for r in dis)
W = [r for r in R if not r['keep']]
same, para = (sum(r['cover'][k] for r in W) for k in ('same', 'para'))
gain = {a: score[a] - score['kos'] for a in ARMS}
print('ma gain %+d -> %s' % (gain['ma'], gain['ma'] >= 2 and not broke['ma']))
print('m  gain %+d -> %s' % (gain['m'], gain['m'] >= 1 and not broke['m']))
print('a  gain %+d, dismissed alarms with a correct first answer %d/%d -> %s' % (gain['a'], true, len(dis), gain['a'] >= 1 and not broke['a'] and true >= .8 * len(dis)))
print('p  gain %+d, coverage note-based %d vs same-prompt %d of %d -> %s' % (gain['p'], para, same, len(W), gain['p'] >= 0 and not broke['p'] and para > same))
print('Descriptive: kos vs keep', mcnemar('kos', 'keep'), ' refl vs keep', mcnemar('refl', 'keep'))
print('Broken by kos:', [r['task'] for r in ok if not r['kos']])
