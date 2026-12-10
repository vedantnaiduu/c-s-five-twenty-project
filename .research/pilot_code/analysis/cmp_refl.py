import sys, json, ast
sys.argv=['x']
import analyze2 as A
orig=[r['task'] for r in json.load(open('selbench_offline.json'))]
lab={r['task']:r['labels_ok'] for r in json.load(open('selbench_offline.json'))}
rows={r['task']:r for r in A.jl_read(A.PILOT+'/ksw_rows.jsonl')}
pv={}
for line in open('pv_pred_all.log'):
    if line.startswith("('"):
        t=ast.literal_eval(line.strip()); pv[t[0]]=t
for t in orig:
    c0=lab[t]['c0']; rf=A.ep(t, rows[t]['reflexion'])
    p=pv.get(t); kos = p[3] if p else c0
    if c0!=rf or c0!=kos or (p and not c0):
        print(t, 'c0',c0,'refl',rf,'kos',kos, 'prop_ok', lab[t].get(p[4]) if p else None, p[6] if p else '-')
