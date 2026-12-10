"""Dec 10 experiments (pre-registered in .research/exploration_log.md before running). Pilot only; never commit.

Arms on each EvalPlus-covered alarm task (first answer fails its own test):
  keep    first answer c0
  refl    Reflexion's final code
  kos     KoS v2 as frozen Dec 9 (agreement proposes; spec-only prediction check, strict text compare,
          questions may use fuzzed inputs) - but no reply is ever cut off (model wrapper re-asks)
  e1      KoS v2 with the check fixed: questions only on in-spec inputs (model-written calls, failing self-test
          inputs, docstring example calls), value comparison tolerant to int/float, short-answer prompt,
          a sample with no answer is dropped and redrawn (3 valid votes wanted, at most 6 draws)
  e2      e1 + docstring-example gate (HumanEval prompts only; MBPP prompts here have no examples)
  e3      answer-key selection: the model predicts outputs for up to 4 in-spec inputs where candidates disagree;
          docstring examples are added as given keys; pool = c0, 4 fresh, Reflexion's code; switch to the best
          scorer only if it beats c0 by >= 2 keys and passes every docstring example c0 passes
Hidden tests are used only by S.label for scoring.
"""
import sys, json, os, hashlib, ast, math, re
sys.argv = sys.argv[:1]
import selbench as S, analyze2 as A
from fuzz import fuzz
from fuzzeval import compiles
from common import jl_read, PILOT, data

ORIG = {r['task'] for r in json.load(open(PILOT + '/selbench_offline.json'))}
POOL = {r['task']: r for r in jl_read(PILOT + '/pool.jsonl')}
ROWS = {r['task']: r for r in jl_read(PILOT + '/rows3k.jsonl')}
OUT = PILOT + '/exp3_rows.jsonl'
DONE = {r['task'] for r in jl_read(OUT)}
ORDER = ['c0'] + ['r%d' % i for i in range(4)] + ['refl']


# ---------- values ----------
def val(s):
    try:
        return ast.literal_eval(s.strip())
    except Exception:
        return ('__raw__', s.strip())


def eq(a, b):
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if num(a) and num(b):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    if type(a) != type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(eq(a[k], b[k]) for k in a)
    return a == b


def clean(v):
    return v is not None and not v.startswith('raises')


# ---------- proposal (same as Dec 9 soft agreement) ----------
def soft(code, t):
    fn = S.B[t['task']]['entry_point']; base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    calls = base + fuzz(base, fn, 150, seed=7)
    gs, valid, beh = A.groups(list(code.items()), calls)
    if not valid:
        return 'c0', {}
    ag = lambda p, q: sum(beh[p][i] == beh[q][i] != 'ERR' for i in valid) / len(valid)
    L = list(beh)
    s = {p: sum(ag(p, q) for q in L if q != p) for p in L}
    best = max(L, key=lambda l: (round(s[l], 9), -ORDER.index(l)))
    if 'c0' not in s:
        return best, s
    return (best if s[best] > s['c0'] else 'c0'), s


# ---------- votes ----------
OLD_Q = ("Here is a Python function description:\n\n%s\n\nWithout writing code, work out step by step what `%s` should return "
         "according to the description. End with exactly one line: ANSWER: <the return value as a Python literal>")
NEW_Q = ("Here is a Python function description:\n\n%s\n\nWhat should `%s` return according to the description? "
         "Reason briefly, in a few short lines. Then end with exactly one line: ANSWER: <the return value as a Python literal>")


def vote_old(t, call, seed):
    """Dec 9 rule: 3 samples, strict majority of the literal text."""
    preds = []
    for j in range(3):
        txt = S.chat([{"role": "user", "content": OLD_Q % (S.B[t['task']]['prompt'], call)}], seed + j, 700, 0.7)
        m = S.ANS.findall(txt) if '[CUT OFF]' not in txt else []
        preds.append(S.lit(m[-1]) if m else None)
    c = [p for p in preds if p]
    if not c:
        return None
    v, k = max(((v, c.count(v)) for v in set(c)), key=lambda x: x[1])
    return v if k * 2 > 3 else None


def vote_new(t, call, seed, want=3, max_draws=6):
    """Short prompt; samples without an answer are redrawn; accept a value held by >=2 of 3 valid samples."""
    preds, draws = [], 0
    while len(preds) < want and draws < max_draws:
        txt = S.chat([{"role": "user", "content": NEW_Q % (S.B[t['task']]['prompt'], call)}], seed + draws, 700, 0.7)
        draws += 1
        m = S.ANS.findall(txt) if '[CUT OFF]' not in txt else []
        if m:
            preds.append(val(m[-1]))
    if len(preds) < 2:
        return None, draws
    for p in preds:
        if sum(eq(p, q) for q in preds) * 2 > len(preds):
            return p, draws
    return None, draws


# ---------- checks ----------
def disagreements(c0, prop, calls, tolerant):
    v0, v1 = S.run_values(c0, calls), S.run_values(prop, calls)
    d = [i for i in range(len(calls)) if clean(v0[i]) and clean(v1[i]) and
         (not eq(val(v0[i]), val(v1[i])) if tolerant else v0[i] != v1[i])]
    d.sort(key=lambda i: len(calls[i]))
    return d, v0, v1


def check_old(t, prop_code, seed):
    fn = S.B[t['task']]['entry_point']; base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    calls = base + fuzz(base, fn, 150, seed=7)
    d, v0, v1 = disagreements(t['c0'], prop_code, calls, False)
    if not d:
        return False, 'no disagreement'
    votes = []
    for i in d[:2]:
        p = vote_old(t, calls[i], seed + i * 10 + 5)
        votes.append('prop' if p is not None and p == S.lit(v1[i]) else ('c0' if p is not None and p == S.lit(v0[i]) else None))
    return all(v == 'prop' for v in votes), 'votes %s' % votes


def inspec_calls(t):
    base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    return list(dict.fromkeys(base + [c for c, _ in S.doc_examples({'prompt': S.B[t['task']]['prompt']})]))


def check_new(t, prop_code, seed, log):
    calls = inspec_calls(t)
    d, v0, v1 = disagreements(t['c0'], prop_code, calls, True)
    if not d:
        return False, 'no in-spec disagreement'
    votes = []
    for i in d[:2]:
        p, n = vote_new(t, calls[i], seed + i * 10 + 5)
        log['draws'] = log.get('draws', 0) + n
        votes.append('prop' if p is not None and eq(p, val(v1[i])) else ('c0' if p is not None and eq(p, val(v0[i])) else None))
    return all(v == 'prop' for v in votes), 'votes %s' % votes


def ex_fails(code, ex):
    return sum(1 for c, e in ex if not S.passes_examples(code, [(c, e)]))


# ---------- one task ----------
def run(task):
    p, row = POOL[task], ROWS[task]
    c0 = p['first']
    t = {'task': task, 'c0': c0, 'tests': p['tests'], 'row': row}
    code = {'c0': c0}
    for i, c in enumerate(row['cands'][:4]):
        code['r%d' % i] = c
    refl = row['reflexion']
    seed = int(hashlib.sha256(task.encode()).hexdigest()[:6], 16)
    ok = {k: c for k, c in code.items() if c and compiles(c)}
    c0_ok = c0 and compiles(c0)
    ex = S.doc_examples({'prompt': S.B[task]['prompt']})
    log = {}
    final = {'keep': c0, 'refl': refl}

    prop, sc = soft(ok, t)
    # kos (Dec 9 rule)
    final['kos'] = c0
    if prop != 'c0':
        if not c0_ok:
            final['kos'] = code[prop]; log['kos'] = 'c0 broken'
        else:
            sw, log['kos'] = check_old(t, code[prop], seed)
            if sw: final['kos'] = code[prop]
    # e1
    final['e1'] = c0
    if prop != 'c0':
        if not c0_ok:
            final['e1'] = code[prop]; log['e1'] = 'c0 broken'
        else:
            sw, log['e1'] = check_new(t, code[prop], seed, log)
            if sw: final['e1'] = code[prop]
    # e2 = e1 + docstring gate
    final['e2'] = final['e1']; log['e2'] = 'as e1'
    if ex and c0_ok:
        f0 = ex_fails(c0, ex)
        if f0 > 0:
            P = [l for l in ok if l != 'c0' and ex_fails(code[l], ex) == 0]
            if P:
                best = max(P, key=lambda l: (round(sc.get(l, 0), 9), -ORDER.index(l)))
                final['e2'] = code[best]; log['e2'] = 'c0 fails %d examples; %s passes all' % (f0, best)
        elif final['e1'] != c0 and ex_fails(final['e1'], ex) > 0:
            final['e2'] = c0; log['e2'] = 'veto: proposal fails an example c0 passes'
    # e3 answer key
    pool = dict(ok)
    if refl and compiles(refl) and refl != c0:
        pool['refl'] = refl
    final['e3'] = c0; log['e3'] = 'no switch'
    if not c0_ok:
        final['e3'] = final['e1']; log['e3'] = 'c0 broken: as e1'
    elif len(pool) > 1:
        calls = inspec_calls(t)
        outs = {l: S.run_values(c, calls) for l, c in pool.items()}
        keyidx = [i for i in sorted(range(len(calls)), key=lambda i: len(calls[i]))
                  if len({repr(val(o[i])) for o in outs.values() if clean(o[i])}) >= 2
                  and calls[i] not in {c for c, _ in ex}][:4]
        key = {}
        for i in keyidx:
            v, n = vote_new(t, calls[i], seed + 50000 + i * 10)
            log['draws'] = log.get('draws', 0) + n
            if v is not None:
                key[i] = v
        score = {l: sum(1 for i, v in key.items() if clean(outs[l][i]) and eq(val(outs[l][i]), v)) for l in pool}
        exf = {l: ex_fails(c, ex) for l, c in pool.items()} if ex else {l: 0 for l in pool}
        for l in pool:
            score[l] += len(ex) - exf[l]
        allowed = [l for l in pool if l != 'c0' and all(S.passes_examples(pool[l], [e]) for e in ex if S.passes_examples(c0, [e]))]
        if allowed:
            best = max(allowed, key=lambda l: (score[l], round(sc.get(l, 0), 9), -ORDER.index(l)))
            log['e3'] = 'key %d inputs; scores %s' % (len(key), score)
            if score[best] >= score['c0'] + 2:
                final['e3'] = pool[best]; log['e3'] += ' -> %s' % best
    lab = {k: S.label(task, v) for k, v in final.items()}
    return dict(task=task, orig=task in ORIG, prop=prop, n_ex=len(ex), **lab, log=log)


if __name__ == '__main__':
    tasks = [n for n in sorted(ROWS) if n in POOL and data.plus_record(n) is not None and n not in DONE]
    with open(OUT, 'a') as f:
        for n in tasks:
            r = run(n)
            f.write(json.dumps(r) + '\n'); f.flush()
            print(r, flush=True)
            json.dump(A.EP, open(A.CACHE_P, 'w')); json.dump(A.BCACHE, open(A.BCACHE_P, 'w'))
    R = jl_read(OUT)
    for split, name in [(True, 'FIRST-40 SET (dev)'), (False, 'REST (test)'), (None, 'ALL')]:
        X = [r for r in R if split is None or r['orig'] == split]
        print('\n%s n=%d' % (name, len(X)))
        for arm in ['keep', 'refl', 'kos', 'e1', 'e2', 'e3']:
            print('  %-5s pass %2d broke %d fixed %d' % (arm, sum(r[arm] for r in X), sum(r['keep'] and not r[arm] for r in X),
                                                       sum((not r['keep']) and r[arm] for r in X)))
    print('FINISHED')
