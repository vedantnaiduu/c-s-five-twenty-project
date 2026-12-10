import sys,json; sys.argv=sys.argv[:1]
import selbench as S, analyze2 as A, softmbr
ts=S.load(); ORIG=set(json.load(open('selbench_offline.json')) and [r['task'] for r in json.load(open('selbench_offline.json'))])
new=[t for t in ts if t['task'] not in ORIG]
print('new alarm tasks (EvalPlus-covered):',len(new))
for k in [4,8]:
  for name,margin in [('soft-MBR',0)]:
    P=Bk=F=0; A0=0; ceil=0; fx=[]
    for t in new:
        tt=dict(t); tt['cands']=t['cands'][:k]
        ch,_=softmbr.soft(tt,150,margin)
        code=dict(zip(['c0']+['r%d'%i for i in range(k)],[t['c0']]+tt['cands']))
        a=S.label(t['task'],t['c0']); b=S.label(t['task'],code[ch])
        A0+=a; P+=b; Bk+=a and not b; F+=(not a) and b; ceil+=any(S.label(t['task'],c) for c in code.values() if c)
        if (not a) and b: fx.append(t['task'])
    print('k=%d keep-first %d  %s pass %d broke %d fixed %d  ceiling %d  %s'%(k,A0,name,P,Bk,F,ceil,fx))
json.dump(A.EP,open(A.CACHE_P,'w')); json.dump(A.BCACHE,open(A.BCACHE_P,'w'))
