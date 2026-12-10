import json,sys,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
from common import *
B=data.benchmarks(); names=sorted(B)[20:28]
P=agents._prompts()
def one(i, model):
    t=B[names[i]]
    body={"model":model,"stream":False,"think":False,"messages":[{"role":"system","content":P["PY_TEST_GENERATION_CHAT_INSTRUCTION"]},{"role":"user","content":P["PY_TEST_GENERATION_FEW_SHOT"]+"\n\n[func signature]:\n"+t['prompt']+"\n\n[unit tests]:"}],"options":{"temperature":0.2,"seed":5,"num_predict":700,"num_ctx":8192}}
    d=json.load(urllib.request.urlopen(urllib.request.Request("http://localhost:11434/api/chat",json.dumps(body).encode(),{"Content-Type":"application/json"}),timeout=900))
    return d['eval_count']
for model in sys.argv[1:]:
    one(0, model)  # warm
    for par in (1,4):
        t=time.time()
        with ThreadPoolExecutor(par) as ex: toks=list(ex.map(lambda i: one(i, model), range(4)))
        dt=time.time()-t; print(model,'par',par,'%.0fs'%dt,'tokens',sum(toks),'agg tok/s %.1f'%(sum(toks)/dt), flush=True)
