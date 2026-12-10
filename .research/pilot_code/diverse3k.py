import json
from concurrent.futures import ThreadPoolExecutor
import selbench as S
from lab import agents
from diverse import P
D=json.load(open('diverse.json'))
jobs=[(r,i) for r in D for i,c in enumerate(r['div']) if not c]
def go(j):
    r,i=j
    txt=S.chat([{"role":"user","content":P.format(prompt=S.B[r['task']]['prompt'])}],300+i,3000,0.8)
    r['div'][i]=agents.parse_code(txt)
with ThreadPoolExecutor(2) as ex: list(ex.map(go,jobs))
json.dump(D,open('diverse3k.json','w')); print('done',len(jobs))
