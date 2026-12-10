import sys, json
import selbench as S, analyze2 as A
from fuzz import fuzz
from fuzzeval import compiles
ORDER=['c0']+['r%d'%i for i in range(16)]
def soft(t, nf, margin):
    labels=['c0']+['r%d'%i for i in range(len(t['cands']))]
    code={l:c for l,c in zip(labels,[t['c0']]+t['cands']) if c and compiles(c)}
    fn=S.B[t['task']]['entry_point']; base=A.frozen_calls(t['row'],t['c0'],t['tests'])
    calls=base+fuzz(base,fn,nf,seed=7)
    gs,valid,beh=A.groups(list(code.items()),calls)
    if not valid: return 'c0', {}
    def ag(p,q): return sum(beh[p][i]==beh[q][i]!='ERR' for i in valid)/len(valid)
    L=[l for l in beh]
    s={p:sum(ag(p,q) for q in L if q!=p) for p in L}
    best=max(L,key=lambda l:(round(s[l],9),-ORDER.index(l)))
    if 'c0' not in s: return best, s
    return (best if s[best]>s['c0']+margin else 'c0'), s
for nf in [0,150]:
  for margin in [0,0.5,1.0]:
    P=Bk=F=0; fixed=[]
    for t in S.load():
        ch,_=soft(t,nf,margin); a=S.label(t['task'],t['c0']); code=dict(zip(['c0']+['r%d'%i for i in range(len(t['cands']))],[t['c0']]+t['cands'])); b=S.label(t['task'],code[ch])
        P+=b; Bk+=a and not b; F+=(not a) and b
        if (not a) and b: fixed.append(t['task'].split('_',2)[-1])
    print('soft-MBR nf=%d margin=%.1f pass %d broke %d fixed %d %s'%(nf,margin,P,Bk,F,fixed))
json.dump(A.BCACHE,open(A.BCACHE_P,'w'))
