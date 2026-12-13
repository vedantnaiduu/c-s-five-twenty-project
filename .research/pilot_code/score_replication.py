"""Scores the Qwen replication: first answer vs Reflexion. Usage: python score_replication.py <replication.jsonl>"""
import json, sys
from math import comb

R = [json.loads(l) for l in open(sys.argv[1])]
print('tasks %d, duplicates %d, alarms %d' % (len(R), len(R) - len({r['task'] for r in R}), sum(r['alarm'] for r in R)))
for k, name in (('hidden', 'original tests (as in the paper)'), ('plus', 'EvalPlus strict tests')):
    print('\n' + name)
    for b in ('HumanEval', 'mbpp', ''):
        X = [r for r in R if r['task'].startswith(b) and r['first_' + k] is not None]
        f, g = sum(r['first_' + k] for r in X), sum(r['final_' + k] for r in X)
        broke = sum(r['first_' + k] and not r['final_' + k] for r in X)
        fixed = g - f + broke
        n, A = broke + fixed, [r for r in X if r['alarm']]
        p = min(1, 2 * sum(comb(n, i) for i in range(min(broke, fixed) + 1)) / 2 ** n)
        print('%-9s n=%d first %d (%.1f%%) reflexion %d (%.1f%%) broke %d fixed %d p=%.4f | alarms %d, first answer right on %d' % (
            b or 'both', len(X), f, 100 * f / len(X), g, 100 * g / len(X), broke, fixed, p, len(A), sum(r['first_' + k] for r in A)))
