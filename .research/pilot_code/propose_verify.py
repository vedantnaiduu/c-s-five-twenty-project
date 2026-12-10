"""Agreement proposes, a spec-only multiple-choice check disposes."""
import sys,json,os,hashlib; K=int(sys.argv[1]) if len(sys.argv)>1 else 4; MODE=sys.argv[2] if len(sys.argv)>2 else 'mc'; sys.argv=sys.argv[:1]
import selbench as S, analyze2 as A, softmbr
from fuzz import fuzz
from fuzzeval import compiles
orig={r['task'] for r in json.load(open('selbench_offline.json'))}
rows=[]
for t in S.load():
    tt=dict(t); tt['cands']=t['cands'][:K]
    prop,s=softmbr.soft(tt,150,0)
    labels=['c0']+['r%d'%i for i in range(K)]; code=dict(zip(labels,[t['c0']]+tt['cands']))
    a=S.label(t['task'],t['c0']); final='c0'; why='no proposal'
    if prop!='c0':
        if not (t['c0'] and compiles(t['c0'])):
            final=prop; why='c0 broken'
        else:
            fn=S.B[t['task']]['entry_point']; base=A.frozen_calls(t['row'],t['c0'],t['tests'])
            calls=base+fuzz(base,fn,150,seed=7)
            v0=S.run_values(code['c0'],calls); v1=S.run_values(code[prop],calls)
            diff=[i for i in range(len(calls)) if v0[i]!=v1[i] and not v0[i].startswith('raises') and not v1[i].startswith('raises')]
            diff.sort(key=lambda i:len(calls[i]))
            seed=int(hashlib.sha256(t['task'].encode()).hexdigest()[:6],16)
            votes=[]
            for i in diff[:2]:
                if MODE=='reading':
                    v=S.reading_vote(t,calls[i],v0[i],v1[i],seed+i*3)
                    votes.append(None if v is None else ('prop' if v==v1[i] else 'c0'))
                elif MODE=='mc':
                    v=S.mc_vote(t,calls[i],[v0[i],v1[i]],seed+i)
                    votes.append(None if v is None else ('prop' if v==v1[i] else 'c0'))
                else:
                    p=S.predict_vote(t,calls[i],seed+i*10+5)
                    votes.append('prop' if p is not None and p==S.lit(v1[i]) else ('c0' if p is not None and p==S.lit(v0[i]) else None))
            if not diff: final='c0'; why='no clean disagreement'
            else:
                final=prop if votes and all(x=='prop' for x in votes) else 'c0'; why='votes %s'%votes
    b=S.label(t['task'],code[final])
    rows.append((t['task'],t['task'] in orig,a,b,prop,final,why))
for split in [True,False]:
    R=[r for r in rows if r[1]==split]
    open('pv_%s_summary.txt'%MODE,'a').write(str(rows)+'\n'); print('%s n=%d keep %d final %d broke %d fixed %d'%('orig' if split else 'new',len(R),sum(r[2] for r in R),sum(r[3] for r in R),sum(r[2] and not r[3] for r in R),sum((not r[2]) and r[3] for r in R)))
for r in rows:
    if r[4]!='c0': print(r)
json.dump(A.EP,open(A.CACHE_P,'w')); json.dump(A.BCACHE,open(A.BCACHE_P,'w'))
