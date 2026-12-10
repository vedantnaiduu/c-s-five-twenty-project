import sys, json
sys.argv=sys.argv[:1]
import selbench as S
from lab import data
from lab.sandbox import PRELUDE, run_python
R=r'''
import signal as _s, json as _j
def _h(*a): raise TimeoutError()
_s.signal(_s.SIGALRM,_h)
_f=[]
for _i,_a in enumerate(%r):
    try:
        _s.alarm(2); exec(_a, globals()); _s.alarm(0)
    except BaseException:
        _s.alarm(0); _f.append(_i)
print('@@'+_j.dumps(_f))
'''
def fails(code, asserts):
    if not code: return list(range(len(asserts)))
    rc,out=run_python(PRELUDE+code+'\n'+R%(asserts,),300)
    i=out.rfind('@@')
    return json.loads(out[i+2:].splitlines()[0]) if i>=0 else list(range(len(asserts)))
tax={o['task']:o for o in json.load(open('/private/tmp/claude-501/s/154716225595/scratchpad/taxonomy.json'))}
for t in S.load():
    if t['task'] not in tax: continue
    A=data.evalplus_asserts(S.B[t['task']],400)
    if not A: print(t['task'],'no literal asserts'); continue
    f0=fails(t['c0'],A); fc=[fails(c,A) for c in t['cands'][:4]]
    best=min(len(x) for x in fc)
    print('%-5s %-40s n=%3d  c0 fails %3d (%4.1f%%)  best cand fails %3d  | c0 fail ex: %s' % ('COVER' if tax[t['task']]['cover'] else 'NONE', t['task'], len(A), len(f0), 100*len(f0)/len(A), best, A[f0[0]][:90] if f0 else '-'))
