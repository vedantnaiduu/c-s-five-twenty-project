"""Dec 11 experiments (pre-registered in .research/exploration_log.md before any judging run). Pilot only.

Question: Keep-or-Switch (KoS) judges with evidence that all comes from one model reading one prompt. Does evidence
from outside that loop help?  Arms on each alarm task (first answer c0 fails one of the model's own tests):

  keep  first answer
  refl  Reflexion's final code (when generated)
  kos   KoS as frozen Dec 9 (primary method; copied unchanged from exp3.py)
  m     kos + model-free checks (changes 2 and 3): docstring examples, return type against the declared signature,
        "dead" programs (every in-spec call raises). Hard evidence against c0 and a clean candidate -> switch.
        Hard evidence against the chosen candidate but not c0 -> keep.
  a     kos + alarm verification (change 1): each failing self-test's expected value is re-derived from the task text
        alone (3 votes). All failing tests refuted -> keep (false alarm). A failing test confirmed 3 of 3 -> switch to
        the most agreed-with candidate that passes the confirmed tests.
  p     kos, but the 4 candidates come from 4 different notes on the task instead of the same prompt (change 4)
  ma    m, then a, then kos  (same-prompt candidates)          <- primary new arm
  map   ma over the note-based candidates
Hidden tests are used only by S.label for scoring.
"""
import ast, hashlib, json, math, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
sys.argv = sys.argv[:1]
import selbench as S, analyze2 as A
from fuzz import fuzz
from fuzzeval import compiles
from common import jl_read, PILOT, data
from lab.sandbox import PRELUDE, run_python, exec_test

POOL = {r['task']: r for r in jl_read(PILOT + '/pool.jsonl')}
ROWS = {r['task']: r for r in jl_read(PILOT + '/rows4.jsonl')}
OUT = PILOT + '/' + os.environ.get('OUT', 'exp4_rows.jsonl')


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


# ---------- KoS, frozen Dec 9 (same logic as exp3.py: soft, vote_old, check_old) ----------
OLD_Q = ("Here is a Python function description:\n\n%s\n\nWithout writing code, work out step by step what `%s` should return "
         "according to the description. End with exactly one line: ANSWER: <the return value as a Python literal>")


def soft(code, t, order):
    fn = S.B[t['task']]['entry_point']; base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    calls = base + fuzz(base, fn, 150, seed=7)
    gs, valid, beh = A.groups(list(code.items()), calls)
    if not valid:
        return 'c0', {}
    ag = lambda p, q: sum(beh[p][i] == beh[q][i] != 'ERR' for i in valid) / len(valid)
    L = list(beh)
    s = {p: sum(ag(p, q) for q in L if q != p) for p in L}
    best = max(L, key=lambda l: (round(s[l], 9), -order.index(l)))
    if 'c0' not in s:
        return best, s
    return (best if s[best] > s['c0'] else 'c0'), s


# Opt-in switches (all off by default, so the default run is the frozen Dec 9 behaviour):
#   FAST=1    skip quiz calls that cannot change the outcome (same decisions, fewer recorded votes)
#   READER=1  when the function returns str, read an unquoted ANSWER as text (Dec 12 change B, passed its check)
FAST, READER = bool(os.environ.get('FAST')), bool(os.environ.get('READER'))


def preds3(t, call, seed, stop=None):
    """Up to 3 spec-only predictions. `stop(out)` may end the loop early; it is only consulted when FAST is set."""
    out = []
    for j in range(3):
        if FAST and stop and stop(out):
            break
        txt = S.chat([{"role": "user", "content": OLD_Q % (S.B[t['task']]['prompt'], call)}], seed + j, 700, 0.7)
        m = S.ANS.findall(txt) if '[CUT OFF]' not in txt else []
        p = m[-1] if m else None
        if READER and p and S.lit(p) is None and t.get('ann') == 'str':
            p = repr(p.strip())
        out.append(p)
    return out


def _vote_settled(out):
    """After 2 predictions the strict majority of 3 is already fixed if they agree, or if neither is readable."""
    if len(out) < 2:
        return False
    a, b = [S.lit(p) if p else None for p in out[:2]]
    return (a is None and b is None) or (a is not None and a == b)


def vote_old(t, call, seed):
    preds = [S.lit(p) if p else None for p in preds3(t, call, seed, _vote_settled)]
    c = [p for p in preds if p]
    if not c:
        return None
    v, k = max(((v, c.count(v)) for v in set(c)), key=lambda x: x[1])
    return v if k * 2 > 3 else None


def check_old(t, prop_code, seed):
    fn = S.B[t['task']]['entry_point']; base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    calls = base + fuzz(base, fn, 150, seed=7)
    v0, v1 = S.run_values(t['c0'], calls), S.run_values(prop_code, calls)
    d = [i for i in range(len(calls)) if clean(v0[i]) and clean(v1[i]) and v0[i] != v1[i]]
    d.sort(key=lambda i: len(calls[i]))
    if not d:
        return False, 'no disagreement'
    votes = []
    for i in d[:2]:
        p = vote_old(t, calls[i], seed + i * 10 + 5)
        votes.append('prop' if p is not None and p == S.lit(v1[i]) else ('c0' if p is not None and p == S.lit(v0[i]) else None))
        if FAST and votes[-1] != 'prop':
            break  # a switch needs every asked input to back the challenger
    return all(v == 'prop' for v in votes), 'votes %s' % votes


def kos(t, code, ok, order, seed):
    """Returns (chosen label, agreement scores, log text)."""
    prop, sc = soft(ok, t, order)
    if prop == 'c0':
        return 'c0', sc, 'c0 most agreed'
    if not t['c0_ok']:
        return prop, sc, 'c0 broken'
    sw, txt = check_old(t, code[prop], seed)
    return (prop if sw else 'c0'), sc, txt


# ---------- changes 2 and 3: model-free checks ----------
def inspec_calls(t):
    base = A.frozen_calls(t['row'], t['c0'], t['tests'])
    return list(dict.fromkeys(base + [c for c, _ in t['ex']]))


def return_annotation(task):
    """Source text of the declared return type of the entry point, or None."""
    try:
        for node in ast.walk(ast.parse(S.B[task]['prompt'])):
            if isinstance(node, ast.FunctionDef) and node.name == S.B[task]['entry_point'] and node.returns is not None:
                return ast.unparse(node.returns)
    except SyntaxError:
        pass
    return None


TYPE_RUNNER = r'''
import json as _j, signal as _s, typing as _t
from typing import *
def _h(*a): raise TimeoutError()
_s.signal(_s.SIGALRM, _h)
def _conf(v, a, d=0):
    # Coarse on purpose: int/float/bool count as one kind, so a "violation" is a value that cannot equal a conforming one.
    if d > 4 or a is _t.Any: return True
    if a is None or a is type(None): return v is None
    o, g = _t.get_origin(a), _t.get_args(a)
    if o is _t.Union: return any(_conf(v, x, d) for x in g)
    if a in (int, float, bool, complex): return isinstance(v, (int, float, complex))
    if a is str: return isinstance(v, str)
    b = o or a
    if b is list: return isinstance(v, list) and (not g or all(_conf(x, g[0], d + 1) for x in v[:50]))
    if b is tuple:
        if not isinstance(v, tuple): return False
        if not g: return True
        if len(g) == 2 and g[1] is Ellipsis: return all(_conf(x, g[0], d + 1) for x in v[:50])
        return len(v) == len(g) and all(_conf(x, y, d + 1) for x, y in zip(v, g))
    if b is dict: return isinstance(v, dict)
    if b in (set, frozenset): return isinstance(v, (set, frozenset))
    return True
try:
    _ann = eval(%r)
except Exception:
    _ann = _t.Any
_res = []
for _c in %r:
    try:
        _s.alarm(2); _v = eval(_c); _s.alarm(0)
        _res.append('ok' if _conf(_v, _ann) else 'bad')
    except BaseException as _e:
        _s.alarm(0); _res.append('raise')
print('@@OUT' + _j.dumps(_res))
'''


def type_run(code, ann, calls):
    rc, out = run_python(PRELUDE + code + "\n" + TYPE_RUNNER % (ann or 'Any', calls), 60)
    i = out.rfind('@@OUT')
    return json.loads(out[i + 5:].strip().splitlines()[0]) if i >= 0 else ['raise'] * len(calls)


def hard_evidence(t, code):
    """Model-free evidence against a program. Returns a list of reasons (empty = clean)."""
    why = []
    nfail = sum(1 for c, e in t['ex'] if not S.passes_examples(code, [(c, e)]))
    if nfail:
        why.append('fails %d of %d docstring examples' % (nfail, len(t['ex'])))
    calls = t['inspec']
    if calls:
        r = type_run(code, t['ann'], calls)
        ran = [x for x in r if x != 'raise']
        if len(calls) >= 2 and not ran:
            why.append('every in-spec call raises')
        elif t['ann'] and len(ran) >= 2 and sum(x == 'bad' for x in ran) * 2 >= len(ran):
            why.append('returns the wrong type for `-> %s` on %d of %d calls' % (t['ann'], sum(x == 'bad' for x in ran), len(ran)))
    return why


# ---------- change 1: alarm verification ----------
def parse_test(test, fn):
    """`assert f(x) == y` (either side) -> (call source, expected value). Other forms -> None."""
    try:
        node = ast.parse(test).body[0].test
    except Exception:
        return None
    if not (isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], (ast.Eq, ast.Is))):
        return None
    for a, b in ((node.left, node.comparators[0]), (node.comparators[0], node.left)):
        if isinstance(a, ast.Call) and getattr(a.func, 'id', None) == fn:
            try:
                return ast.unparse(a), ast.literal_eval(ast.unparse(b))
            except Exception:
                pass
            # Constant arithmetic such as `0 * 3` or `-(2 ** 3)`: no names, calls or attributes.
            if all(isinstance(x, (ast.Constant, ast.BinOp, ast.UnaryOp, ast.operator, ast.unaryop, ast.List, ast.Tuple,
                                  ast.Load)) for x in ast.walk(b)):
                try:
                    return ast.unparse(a), eval(compile(ast.Expression(b), '<test>', 'eval'), {'__builtins__': {}})
                except Exception:
                    return None
            return None
    return None


def verify_alarm(t, seed):
    """Re-derive the expected value of up to 3 failing self-tests from the task text alone.
    Returns (verdict, confirmed tests, detail). verdict: 'dismissed' | 'confirmed' | 'unclear'."""
    fn = S.B[t['task']]['entry_point']
    failing = [x for x, _ in t['failed']]
    parsed = [(x, parse_test(x, fn)) for x in failing]
    detail, conf, ref = [], [], 0
    if len(failing) > 3 or any(p is None for _, p in parsed):
        checkable = [(x, p) for x, p in parsed if p is not None][:3]
        can_dismiss = False
    else:
        checkable, can_dismiss = parsed, True
    for k, (test, (call, exp)) in enumerate(checkable):
        o0 = S.run_values(t['c0'], [call])[0]

        def settled(out, exp=exp, o0=o0):
            # After 2 predictions: stop unless 'confirmed' (all 3 equal the test) or 'refuted' (2 equal the code) is still open.
            if len(out) < 2:
                return False
            ps = [val(p) for p in out if p]
            n0 = sum(eq(p, val(o0)) for p in ps) if clean(o0) else 0
            if n0 >= 2:
                return True
            can_confirm = len(ps) == 2 and all(eq(p, exp) for p in ps)
            return not can_confirm and n0 == 0

        preds = [val(p) for p in preds3(t, call, seed + 70000 + k * 10, settled) if p]
        if len(preds) == 3 and all(eq(p, exp) for p in preds):
            v = 'confirmed'; conf.append(test)
        elif clean(o0) and sum(eq(p, val(o0)) for p in preds) >= 2:
            v = 'refuted'; ref += 1
        else:
            v = 'unknown'
        detail.append((call, v))
    if conf and ref == 0:
        verdict = 'confirmed'
    elif can_dismiss and checkable and ref == len(checkable):
        verdict = 'dismissed'
    else:
        verdict = 'unclear'
    return verdict, conf, detail


def passes_tests(code, tests):
    return all(exec_test(code, x)[0] for x in tests)


# ---------- one task ----------
def decide(t, code, order, seed, alarm, log, tag):
    """Returns the chosen label for arms kos, m, a, ma over one candidate pool."""
    ok = {k: c for k, c in code.items() if c and compiles(c)}
    k_lab, sc, k_txt = kos(t, code, ok, order, seed)
    log[tag + 'kos'] = k_txt
    out = {'kos': k_lab}
    if not t['c0_ok']:
        return {a: k_lab for a in ('kos', 'm', 'a', 'ma')}
    rank = lambda L: max(L, key=lambda l: (round(sc.get(l, 0), 9), -order.index(l)))
    hard = {l: hard_evidence(t, c) for l, c in ok.items()}
    log[tag + 'hard'] = {l: w for l, w in hard.items() if w}
    cleanc = [l for l in ok if l != 'c0' and not hard[l]]
    verdict, conf, _ = alarm

    def m_rule(base):
        if hard['c0'] and cleanc:
            return rank(cleanc)
        if base != 'c0' and hard[base] and not hard['c0']:
            return 'c0'
        return base

    def a_rule(pool):
        if verdict == 'dismissed':
            return 'c0'
        if verdict == 'confirmed':
            P = [l for l in pool if passes_tests(ok[l], conf)]
            if k_lab in P:
                return k_lab
            if P:
                return rank(P)
        return None

    out['m'] = m_rule(k_lab)
    a = a_rule([l for l in ok if l != 'c0'])
    out['a'] = k_lab if a is None else a
    if hard['c0'] and cleanc:
        out['ma'] = rank(cleanc)
    else:
        a2 = a_rule(cleanc)
        out['ma'] = m_rule(k_lab) if a2 is None else a2
    return out


def run(task):
    p, row = POOL[task], ROWS[task]
    c0 = p['first']
    t = {'task': task, 'c0': c0, 'tests': p['tests'], 'row': row, 'c0_ok': bool(c0) and compiles(c0)}
    t['ex'] = S.doc_examples({'prompt': S.B[task]['prompt']})
    t['ann'] = return_annotation(task)
    t['inspec'] = inspec_calls(t)
    t['failed'] = agents_feedback(c0, p['tests'])
    seed = int(hashlib.sha256(task.encode()).hexdigest()[:6], 16)
    log = {}
    alarm = verify_alarm(t, seed) if t['c0_ok'] else ('unclear', [], [])
    log['alarm'] = [alarm[0], alarm[2]]
    same = {'c0': c0, **{'r%d' % i: c for i, c in enumerate(row['cands'][:4])}}
    para = {'c0': c0, **{'p%d' % i: c for i, c in enumerate(row['pcands'][:4])}}
    d1 = decide(t, same, list(same), seed, alarm, log, '')
    d2 = decide(t, para, list(para), seed, alarm, log, 'p:')
    final = {'keep': c0, 'kos': same[d1['kos']], 'm': same[d1['m']], 'a': same[d1['a']], 'ma': same[d1['ma']],
             'p': para[d2['kos']], 'map': para[d2['ma']]}
    if row.get('reflexion'):
        final['refl'] = row['reflexion']
    lab = {k: S.label(task, v) for k, v in final.items()}
    cover = {'same': any(S.label(task, c) for c in row['cands'][:4] if c), 'para': any(S.label(task, c) for c in row['pcands'][:4] if c)}
    return dict(task=task, n_ex=len(t['ex']), ann=t['ann'], pick={**d1, 'p': d2['kos'], 'map': d2['ma']}, cover=cover, **lab, log=log)


def agents_feedback(c0, tests):
    from lab import agents
    return agents.feedback(c0, tests)[3] if c0 else []


ARMS = ['keep', 'refl', 'kos', 'm', 'a', 'p', 'ma', 'map']


def summary(R):
    print('\nn=%d alarm tasks; first answer correct (false alarm) %d' % (len(R), sum(r['keep'] for r in R)))
    for arm in ARMS:
        X = [r for r in R if arm in r]
        if X:
            print('  %-5s pass %2d/%d broke %d fixed %d' % (arm, sum(r[arm] for r in X), len(X),
                  sum(r['keep'] and not r[arm] for r in X), sum((not r['keep']) and r[arm] for r in X)))
    print('alarm verdict vs truth (c0 correct / c0 wrong):')
    for v in ('dismissed', 'confirmed', 'unclear'):
        X = [r for r in R if r['log']['alarm'][0] == v]
        print('  %-9s %2d / %2d' % (v, sum(r['keep'] for r in X), sum(not r['keep'] for r in X)))
    H = [r for r in R if r['log'].get('hard', {}).get('c0')]
    print('hard evidence against c0: %d tasks (c0 correct %d, wrong %d)' % (len(H), sum(r['keep'] for r in H), sum(not r['keep'] for r in H)))
    W = [r for r in R if not r['keep']]
    print('wrong first answers with a correct candidate: same-prompt %d/%d, note-based %d/%d'
          % (sum(r['cover']['same'] for r in W), len(W), sum(r['cover']['para'] for r in W), len(W)))


if __name__ == '__main__':
    done = {r['task'] for r in jl_read(OUT)}
    tasks = [n for n in sorted(ROWS) if n in POOL and data.plus_record(n) is not None and n not in done]
    lock = threading.Lock()

    def work(n):
        try:
            r = run(n)
        except Exception as e:
            import traceback; traceback.print_exc()
            print('ERR', n, repr(e)[:200], flush=True); return
        with lock:
            open(OUT, 'a').write(json.dumps(r) + '\n')
            print(json.dumps(r), flush=True)
            json.dump(A.EP, open(A.CACHE_P, 'w')); json.dump(A.BCACHE, open(A.BCACHE_P, 'w'))

    with ThreadPoolExecutor(int(os.environ.get('THREADS', 2))) as ex:
        list(ex.map(work, tasks))
    summary(jl_read(OUT))
    print('FINISHED')
