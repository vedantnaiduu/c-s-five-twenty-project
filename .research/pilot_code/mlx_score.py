import json, sys, math
import mlx.core as mx
from mlx_lm import load
model, tok = load('mlx-community/Qwen3.5-9B-4bit')
def lp(prefix, target):
    a = tok.encode(prefix); b = tok.encode(prefix + target)[len(a):]
    ids = mx.array([a + b])
    logits = model(ids[:, :-1]).astype(mx.float32)
    logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
    tgt = ids[0, 1:]
    tok_lp = mx.take_along_axis(logp[0], tgt[:, None], axis=-1)[:, 0]
    tl = tok_lp[len(a) - 1:]
    return float(tl.sum()), len(b)
D = json.load(open('mlx_in.json')); out = []
for d in D:
    r = {'task': d['task'], 'rev': {}, 'cod': {}}
    for l, code in d['progs'].items():
        if not code: continue
        s, n = lp(code + '\n\n# Write a docstring for the function above.\n"""\n', d['doc'] + '\n"""')
        r['rev'][l] = (s, n)
        s2, n2 = lp(d['prompt'], '\n' + code.split('\n', 1)[-1] if False else code)
        r['cod'][l] = (s2, n2)
    out.append(r); print(d['task'], {l: round(v[0] / v[1], 3) for l, v in r['rev'].items()}, flush=True)
json.dump(out, open('mlx_scores.json', 'w'))
