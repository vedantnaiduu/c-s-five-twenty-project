"""Selection-method bench on dev alarm tasks. EvalPlus labels are used ONLY to score methods, never to select.

Every model call is cached in selcache.jsonl so methods can be re-scored for free.
"""
import ast, hashlib, json, os, random, re, sys, threading
from concurrent.futures import ThreadPoolExecutor
import os
from common import *
import analyze2 as A

B = data.benchmarks()
M = Qwen35()
CACHE_P = PILOT + '/selcache.jsonl'
_lock = threading.Lock()
CACHE = {}
for r in jl_read(CACHE_P):
    CACHE[r['k']] = r['v']


def chat(messages, seed, max_tokens=600, temperature=0.2):
    key = [messages, seed, max_tokens, temperature]
    if (BUDGET or LASTCHANCE) and 'ANSWER:' in messages[-1]["content"]:
        key.append({'budget': BUDGET, 'lastchance': LASTCHANCE})  # these replies never share a cache entry with full-length ones
    k = hashlib.sha256(json.dumps(key).encode()).hexdigest()
    if k in CACHE:
        return CACHE[k]
    v = M.chat(messages, seed, max_tokens, temperature)
    with _lock:
        CACHE[k] = v
        with open(CACHE_P, 'a') as f:
            f.write(json.dumps({'k': k, 'v': v}) + '\n')
    return v


# ---------- data ----------
def load():
    pool = {}
    for r in jl_read(PILOT + '/pool.jsonl'):
        pool.setdefault(r['task'], r)
    rows = {}
    for r in jl_read(PILOT + '/ksw_rows.jsonl'):
        rows.setdefault(r['task'], r)
    out = []
    for name, r in rows.items():
        if data.plus_record(name) is None:
            continue
        p = pool[name]
        out.append({'task': name, 'c0': p['first'], 'tests': p['tests'], 'cands': [c for c in r['cands']],
                    'row': r, 'refl': r.get('reflexion')})
    return sorted(out, key=lambda x: x['task'])


def label(t, code):
    return A.ep(t, code)


# ---------- helpers ----------
def run_values(code, calls):
    """Raw repr outputs (not hashed) for display to the model."""
    if not code:
        return None
    runner = r'''
import json as _j, signal as _s
def _h(*a): raise TimeoutError()
_s.signal(_s.SIGALRM, _h)
_res = []
for _c in %r:
    try:
        _s.alarm(2); _v = eval(_c); _s.alarm(0); _r = repr(_v)[:300]
    except BaseException as _e:
        _s.alarm(0); _r = 'raises ' + type(_e).__name__
    _res.append(_r)
print('@@OUT' + _j.dumps(_res))
'''
    from lab.sandbox import PRELUDE, run_python
    rc, out = run_python(PRELUDE + code + "\n" + runner % (calls,), 60)
    i = out.rfind('@@OUT')
    return json.loads(out[i + 5:].strip().splitlines()[0]) if i >= 0 else ['raises Crash'] * len(calls)


def structure(t):
    """Groups of programs on the frozen inputs; returns dict with labels, code, groups, valid inputs, behaviours."""
    labels = ['c0'] + ['r%d' % i for i in range(len(t['cands']))]
    code = dict(zip(labels, [t['c0']] + t['cands']))
    from fuzzeval import compiles
    from fuzz import fuzz
    code = {l: (c if c and compiles(c) else None) for l, c in code.items()}
    calls = A.frozen_calls(t['row'], t['c0'], t['tests'])
    calls = calls + fuzz(calls, B[t['task']]['entry_point'], int(os.environ.get('NFUZZ', 150)), seed=7)
    gs, valid, beh = A.groups([(l, c) for l, c in code.items() if c], calls)
    return {'labels': labels, 'code': code, 'groups': gs, 'valid': valid, 'beh': beh, 'calls': calls}


def doc_examples(t):
    """(call, expected-literal) pairs from >>> lines in the task prompt (HumanEval only)."""
    lines = t['prompt'].splitlines() if 'prompt' in t else B[t['task']]['prompt'].splitlines()
    out = []
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith('>>>') and i + 1 < len(lines):
            call, exp = s[3:].strip(), lines[i + 1].strip()
            if exp and not exp.startswith('>>>'):
                try:
                    ast.parse(call, mode='eval'); ast.literal_eval(exp)
                    out.append((call, exp))
                except Exception:
                    pass
    return out


def passes_examples(code, ex):
    if not code:
        return False
    for call, exp in ex:
        ok, _ = agents.exec_test(code, 'assert %s == %s' % (call, exp)) if hasattr(agents, 'exec_test') else (None, None)
        if not ok:
            return False
    return True


from lab.sandbox import exec_test


def passes_examples(code, ex):  # noqa: F811
    return bool(code) and all(exec_test(code, 'assert %s == %s' % (c, e))[0] for c, e in ex)


def disagreement_inputs(S, maxn=3):
    """Valid inputs where at least two non-crashing programs give different outputs, shortest first."""
    out = []
    for i in S['valid']:
        vals = {S['beh'][l][i] for l in S['beh'] if S['beh'][l][i] != 'ERR'}
        if len(vals) >= 2:
            out.append(i)
    out.sort(key=lambda i: len(S['calls'][i]))
    return out[:maxn]


def lit(s):
    try:
        return repr(ast.literal_eval(s.strip()))
    except Exception:
        return None


ANS = re.compile(r'ANSWER:\s*(.+)')


def mc_vote(t, call, options, seed):
    """Ask which option is the correct return value; two orders to cancel position bias. Returns chosen option or None."""
    letters = 'ABCDEF'
    votes = []
    for order in range(2):
        opts = list(options)
        random.Random(seed + order).shuffle(opts)
        body = ("Here is a Python function description:\n\n%s\n\nFor the call `%s`, several implementations return different values. "
                "Using ONLY the description (and its examples, if any), work out step by step what the correct return value is, "
                "then pick the matching option.\n\n%s\n\nEnd with exactly one line: ANSWER: <letter>") % (
            B[t['task']]['prompt'], call, '\n'.join('%s) %s' % (letters[i], o) for i, o in enumerate(opts)))
        text = chat([{"role": "user", "content": body}], seed + order, 700, 0.2)
        m = re.findall(r'ANSWER:\s*\**\s*([A-F])', text)
        votes.append(opts[letters.index(m[-1])] if m and letters.index(m[-1]) < len(opts) else None)
    return votes[0] if votes[0] is not None and votes[0] == votes[1] else None


def predict_vote(t, call, seed, n=3):
    """Open output prediction, n samples at T=0.7; a value is accepted if a strict majority agree."""
    preds = []
    for j in range(n):
        body = ("Here is a Python function description:\n\n%s\n\nWithout writing code, work out step by step what `%s` should return "
                "according to the description. End with exactly one line: ANSWER: <the return value as a Python literal>") % (
            B[t['task']]['prompt'], call)
        text = chat([{"role": "user", "content": body}], seed + j, 700, 0.7)
        m = ANS.findall(text)
        preds.append(lit(m[-1]) if m else None)
    c = [p for p in preds if p]
    if not c:
        return None
    v, k = max(((v, c.count(v)) for v in set(c)), key=lambda x: x[1])
    return v if k * 2 > n else None


def score_by_oracle(S, oracle):
    """oracle: {input index: accepted output repr}. Returns per-label match counts on those inputs."""
    raw = S['raw']
    return {l: sum(1 for i, v in oracle.items() if raw.get(l) is not None and lit(raw[l][i]) == v) for l in S['labels'] if raw.get(l) is not None}


def pick(S, score):
    """Switch only if some program strictly beats c0; choose highest score, then largest group, then draw order."""
    gsize = {l: len(g) for g in S['groups'] for l in g}
    best = max(score, key=lambda l: (score[l], gsize.get(l, 0), -S['labels'].index(l)))
    return best if score.get(best, 0) > score.get('c0', 0) else 'c0'


BRUTE = ("Write a reference implementation of the function below that is SLOW but OBVIOUSLY CORRECT. "
         "Follow the description literally, clause by clause; prefer brute force (enumerate all possibilities, simulate step by step) "
         "over clever algorithms. It only needs to work on small inputs. Keep the exact same function name and signature. "
         "Output only a python code block.\n\n%s")


def brute_oracle(t, S, idx, seed):
    """Two independent brute-force references; an input's expected value is accepted only where both agree and neither crashes."""
    refs = [agents.parse_code(chat([{"role": "user", "content": BRUTE % B[t['task']]['prompt']}], seed + j, 900, [0.2, 0.7][j]))
            for j in range(2)]
    if not all(refs):
        return {}
    calls = [S['calls'][i] for i in idx]
    vals = [run_values(r, calls) for r in refs]
    out = {}
    for k, i in enumerate(idx):
        a, b = vals[0][k], vals[1][k]
        if a == b and not a.startswith('raises') and lit(a):
            out[i] = lit(a)
    return out


def run_task(t, methods):
    S = structure(t)
    S['raw'] = {l: run_values(S['code'][l], S['calls']) if S['code'][l] else None for l in S['labels']}
    dis = disagreement_inputs(S, int(os.environ.get('MAXDIS', 1)))
    out = {'task': t['task'], 'n_dis': len(dis)}
    seed = int(hashlib.sha256(t['task'].encode()).hexdigest()[:6], 16)
    if 'mc' in methods:
        oracle = {}
        for i in dis:
            opts = sorted({S['raw'][l][i] for l in S['labels'] if S['raw'][l] and not S['raw'][l][i].startswith('raises')})[:5]
            if len(opts) >= 2:
                v = mc_vote(t, S['calls'][i], opts, seed + i * 10)
                if v is not None and lit(v):
                    oracle[i] = lit(v)
        out['mc'] = pick(S, score_by_oracle(S, oracle)) if oracle else 'c0'
        out['mc_oracle'] = {S['calls'][i]: v for i, v in oracle.items()}
    if 'pred' in methods:
        oracle = {}
        for i in dis:
            v = predict_vote(t, S['calls'][i], seed + i * 10 + 5)
            if v is not None:
                oracle[i] = v
        out['pred'] = pick(S, score_by_oracle(S, oracle)) if oracle else 'c0'
        out['pred_oracle'] = {S['calls'][i]: v for i, v in oracle.items()}
    if 'brute' in methods:
        oracle = brute_oracle(t, S, dis or S['valid'][:3], seed + 77)
        out['brute'] = pick(S, score_by_oracle(S, oracle)) if oracle else 'c0'
        out['brute_n'] = len(oracle)
        out['brute_oracle'] = {S['calls'][i]: v for i, v in oracle.items()}
    ex = doc_examples({'task': t['task'], 'prompt': B[t['task']]['prompt']})
    if ex:
        okx = {l: passes_examples(S['code'][l], ex) for l in S['labels']}
        gsize = {l: len(g) for g in S['groups'] for l in g}
        if okx['c0'] or not any(okx.values()):
            out['examples'] = 'c0'
        else:
            out['examples'] = max((l for l in S['labels'] if okx[l]), key=lambda l: (gsize.get(l, 0), -S['labels'].index(l)))
    else:
        out['examples'] = 'c0'
    orig = dict(zip(S['labels'], [t['c0']] + t['cands']))
    out['labels_ok'] = {l: label(t['task'], orig[l]) for l in S['labels']}
    out['dis_calls'] = [S['calls'][i] for i in dis]
    out['dis_raw'] = {l: [S['raw'][l][i] for i in dis] for l in S['labels'] if S['raw'].get(l)}
    out['groups'] = S['groups']
    return out


if __name__ == '__main__':
    methods = sys.argv[1].split(',')
    tasks = load()
    if len(sys.argv) > 2:
        tasks = tasks[:int(sys.argv[2])]
    with ThreadPoolExecutor(3) as ex:
        res = list(ex.map(lambda t: run_task(t, methods), tasks))
    json.dump(A.EP, open(A.CACHE_P, 'w'))
    json.dump(res, open(PILOT + '/selbench_%s.json' % '_'.join(methods), 'w'))
    n = len(res)
    ok0 = [r['labels_ok']['c0'] for r in res]
    print('n=%d first correct=%d ceiling(any correct)=%d' % (n, sum(ok0), sum(any(r['labels_ok'].values()) for r in res)))
    for m in ['examples'] + methods:
        fin = [r['labels_ok'][r.get(m, 'c0')] for r in res]
        print('%-10s pass %d  broke %d  fixed %d  switches %d' % (m, sum(fin), sum(a and not b for a, b in zip(ok0, fin)),
              sum((not a) and b for a, b in zip(ok0, fin)), sum(r.get(m, 'c0') != 'c0' for r in res)))


def reading_vote(t, call, oa, ob, seed):
    """Interpretation-level check: name the reading of the spec behind each output, then choose the reading. Both orders must agree."""
    votes = []
    for order in range(2):
        A, Bv = (oa, ob) if order == 0 else (ob, oa)
        body = ("Task description:\n\n%s\n\nTwo implementations disagree on `%s`:\n  Output X: %s\n  Output Y: %s\n\n"
                "Step 1: in one sentence each, state which interpretation of the description would produce Output X, and which would produce Output Y. "
                "Step 2: decide which interpretation the description (its wording, function name, signature and any examples) actually intends. "
                "If both readings are equally defensible, say NEITHER.\nEnd with exactly one line: ANSWER: X, ANSWER: Y, or ANSWER: NEITHER") % (
            B[t['task']]['prompt'], call, A, Bv)
        text = chat([{"role": "user", "content": body}], seed + order, 900, 0.2)
        m = re.findall(r'ANSWER:\s*\**\s*(X|Y|NEITHER)', text)
        v = m[-1] if m else None
        votes.append(None if v in (None, 'NEITHER') else (A if v == 'X' else Bv))
    return votes[0] if votes[0] is not None and votes[0] == votes[1] else None
