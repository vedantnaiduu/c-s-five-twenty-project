import sys, json, re
sys.argv=sys.argv[:1]
import selbench as S
from lab import data
from lab.sandbox import exec_test
out=[]
for t in S.load():
    lab={l:S.label(t['task'],c) for l,c in zip(['c0','r0','r1','r2','r3'],[t['c0']]+t['cands'][:4])}
    if lab['c0']: continue
    task=S.B[t['task']]
    ex=S.doc_examples(t)
    asserts=data.evalplus_asserts(task, 400)
    fail=None
    for a in asserts:
        if not exec_test(t['c0'], a)[0]: fail=a; break
    call=None; got=None; others=None
    if fail:
        mm=re.match(r'assert (.*) == (.*)$', fail, re.S)
        if mm:
            call=mm.group(1); exp=mm.group(2)[:120]
            vals=S.run_values(t['c0'],[call]); got=vals[0] if vals else None
            others=[(S.run_values(c,[call]) or ['-'])[0][:60] for c in t['cands'][:4]]
    out.append(dict(task=t['task'], cover=any(lab[l] for l in lab if l!='c0'), n_ex=len(ex), c0_ex=S.passes_examples(t['c0'],ex) if ex else None,
                    call=(call or '')[:120], exp=(fail or '')[-120:], got=(got or '')[:80], cands=others))
json.dump(out, open('/private/tmp/claude-501/s/154716225595/scratchpad/taxonomy.json','w'), indent=1)
print(len(out), 'wrong c0;', sum(o['cover'] for o in out), 'with a correct cand')
for o in out:
    print(('COVER ' if o['cover'] else 'NONE  ')+o['task'], '| ex', o['n_ex'], o['c0_ex'], '|', o['call'], '| exp', o['exp'][-60:], '| c0', o['got'], '| cands', o['cands'])
