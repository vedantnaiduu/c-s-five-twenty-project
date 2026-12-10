import sys, json, hashlib, re
sys.argv=sys.argv[:1]
import selbench as S, analyze2 as A, softmbr
from fuzz import fuzz
from fuzzeval import compiles
want={'HumanEval_118_get_closest_vowel','mbpp_772_remove_length','mbpp_626_triangle_area','mbpp_16_text_lowercase_underscore'}
for t in S.load():
    if t['task'] not in want: continue
    tt=dict(t); tt['cands']=t['cands'][:4]
    code=dict(zip(['c0','r0','r1','r2','r3'],[t['c0']]+tt['cands']))
    prop,_=softmbr.soft(tt,150,0)
    pc = code[prop] if prop!='c0' else t['refl']
    if t['task'] in ('mbpp_626_triangle_area','mbpp_16_text_lowercase_underscore'):
        pc = json.load(open('refl_cache.jsonl')) if False else None
        for l in open('refl_cache.jsonl'):
            r=json.loads(l)
            if r['task']==t['task']: pc=r['code']
    fn=S.B[t['task']]['entry_point']; base=A.frozen_calls(t['row'],t['c0'],t['tests'])
    calls=base+fuzz(base,fn,150,seed=7)
    v0=S.run_values(t['c0'],calls); v1=S.run_values(pc,calls)
    diff=[i for i in range(len(calls)) if v0[i]!=v1[i] and not v0[i].startswith('raises') and not v1[i].startswith('raises')]
    diff.sort(key=lambda i:len(calls[i]))
    seed=int(hashlib.sha256(t['task'].encode()).hexdigest()[:6],16)
    print('=====',t['task'],'c0 ok',S.label(t['task'],t['c0']),'prop ok',S.label(t['task'],pc), 'n diff',len(diff))
    for i in diff[:2]:
        print('--- call',calls[i],'| c0 ->',v0[i],'| prop ->',v1[i], '| in base' if i<len(base) else '| FUZZ')
        for j in range(3):
            body = ("Here is a Python function description:\n\n%s\n\nWithout writing code, work out step by step what `%s` should return "
                "according to the description. End with exactly one line: ANSWER: <the return value as a Python literal>") % (S.B[t['task']]['prompt'], calls[i])
            msgs=[{"role": "user", "content": body}]
            k=hashlib.sha256(json.dumps([msgs, seed+i*10+5+j, 700, 0.7]).encode()).hexdigest()
            txt=S.CACHE.get(k)
            if txt is None: print('   [not cached]'); continue
            m=S.ANS.findall(txt)
            print('   pred %d: ANSWER=%r  len=%d  tail=%r'%(j, m[-1] if m else None, len(txt), txt[-160:].replace('\n',' ')))
