"""Variant test: one extra call writes inputs meant to make c0 and a fresh solution disagree (S*-style)."""
import ast, json
from concurrent.futures import ThreadPoolExecutor
from common import *
B = data.benchmarks(); m = Qwen35()
OUT = PILOT + '/disc_inputs.jsonl'
P = ("Two Python implementations of the same function are below. Write 6 different calls to `{fn}` that are valid "
     "according to the description and are most likely to make the two implementations return DIFFERENT results "
     "(edge cases, boundaries, unusual but allowed inputs). Output ONLY the calls, one per line, like `{fn}(...)`.\n\n"
     "[description]:\n{prompt}\n\n[implementation A]:\n```python\n{a}\n```\n\n[implementation B]:\n```python\n{b}\n```")
pool = {}
for r in jl_read(PILOT + '/pool.jsonl'): pool.setdefault(r['task'], r)
rows = {}
for r in jl_read(PILOT + '/ksw_rows.jsonl'): rows.setdefault(r['task'], r)
done = {r['task'] for r in jl_read(OUT)}
def one(r):
    t = B[r['task']]; fn = t['entry_point']; c0 = pool[r['task']]['first']
    b = next((c for c in r['cands'] if c and c.strip() != c0.strip()), r['cands'][0])
    text = m.chat([{"role": "user", "content": P.format(fn=fn, prompt=t['prompt'], a=c0, b=b)}], 11, 600, 0.2)
    calls = []
    for line in text.replace('```python', '').replace('```', '').splitlines():
        line = line.strip().rstrip(',;')
        if line.startswith(fn + '('):
            try:
                if isinstance(ast.parse(line, mode='eval').body, ast.Call): calls.append(line)
            except SyntaxError: pass
    return {'task': r['task'], 'disc': list(dict.fromkeys(calls))[:8]}
with open(OUT, 'a') as f, ThreadPoolExecutor(4) as ex:
    for row in ex.map(one, [r for r in rows.values() if r['task'] not in done]):
        f.write(json.dumps(row) + '\n'); f.flush()
print('done', m.calls)
