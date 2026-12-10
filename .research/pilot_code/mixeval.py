import sys,json,hashlib; sys.argv=sys.argv[:1]
import selbench as S, analyze2 as A, softmbr
from fuzz import fuzz
from fuzzeval import compiles
D={r['task']:r['div'] for r in json.load(open(sys.argv[1] if len(sys.argv)>1 else 'diverse3k.json'))}
def decide(t,cands):
    tt=dict(t); tt['cands']=cands; K=len(cands)
    prop,_=softmbr.soft(tt,150,0); code=dict(zip(['c0']+['r%d'%i for i in range(K)],[t['c0']]+cands))
    if prop=='c0': return code['c0']
    if not (t['c0'] and compiles(t['c0'])): return code[prop]
    fn=S.B[t['task']]['entry_point']; base=A.frozen_calls(t['row'],t['c0'],t['tests']); calls=base+fuzz(base,fn,150,seed=7)
    v0=S.run_values(code['c0'],calls); v1=S.run_values(code[prop],calls)
    diff=sorted([i for i in range(len(calls)) if v0[i]!=v1[i] and not v0[i].startswith('raises') and not v1[i].startswith('raises')],key=lambda i:len(calls[i]))
    seed=int(hashlib.sha256(t['task'].encode()).hexdigest()[:6],16); votes=[]
    for i in diff[:2]:
        p=S.predict_vote(t,calls[i],seed+i*10+5)
        votes.append('prop' if p is not None and p==S.lit(v1[i]) else ('c0' if p is not None and p==S.lit(v0[i]) else None))
    return code[prop] if diff and all(v=='prop' for v in votes) else code['c0']
ts={t['task']:t for t in S.load()}
res={k:[0,0,0,0] for k in ['plain4','mix2+2','restate4']}
for n,div in D.items():
    t=ts[n]; a=S.label(n,t['c0'])
    for k,c in [('plain4',t['cands'][:4]),('mix2+2',t['cands'][:2]+div[:2]),('restate4',div)]:
        c=[x if x else '' for x in c]
        b=S.label(n,decide(t,c)); ceil=any(S.label(n,x) for x in c if x)
        r=res[k]; r[0]+=b; r[1]+=a and not b; r[2]+=(not a) and b; r[3]+=(not a) and ceil
print('n',len(D),'keep',sum(S.label(n,ts[n]['c0']) for n in D))
for k,r in res.items(): print('%-9s pass %d broke %d fixed %d ceiling(wrong-first w/ correct cand) %d'%(k,*r))
json.dump(A.EP,open(A.CACHE_P,'w')); json.dump(A.BCACHE,open(A.BCACHE_P,'w'))
