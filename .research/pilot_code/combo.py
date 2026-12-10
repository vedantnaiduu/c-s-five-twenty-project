import sys,json; sys.argv=sys.argv[:1]
import selbench as S
import softmbr  # runs its own printout once; fine
M={r['task']:r for r in json.load(open('mlx_scores.json'))}
ts=[t for t in S.load() if t['task'] in M]
cache={t['task']:softmbr.soft(t,150,0)[1] for t in ts}
def code_of(t,l): return dict(zip(['c0']+['r%d'%i for i in range(len(t['cands']))],[t['c0']]+t['cands']))[l]
for w in [0,0.5,1,2,4]:
  for margin in [0,0.25]:
    P=Bk=F=0; fx=[]; bk=[]
    for t in ts:
        m=M[t['task']]; s=cache[t['task']]; L=[l for l in m['rev'] if l in s] or ['c0']
        n=max(1,len(L)-1)
        lik={l:m['rev'][l][0]/m['rev'][l][1]+m['cod'][l][0]/m['cod'][l][1] for l in L}
        mu=sum(lik.values())/len(L)
        sc={l:s.get(l,0)/n + w*(lik[l]-mu) for l in L}
        best=max(L,key=lambda l:sc[l])
        ch = best if ('c0' not in sc or sc[best]>sc['c0']+margin) else 'c0'
        a=S.label(t['task'],t['c0']); b=S.label(t['task'],code_of(t,ch))
        P+=b; Bk+=a and not b; F+=(not a) and b
        if (not a) and b: fx.append(t['task'][-18:])
        if a and not b: bk.append(t['task'][-18:])
    print('w=%.1f m=%.2f pass %d/%d broke %d fixed %d %s broke:%s'%(w,margin,P,len(ts),Bk,F,fx,bk))
