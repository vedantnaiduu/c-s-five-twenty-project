"""Diagnostic only (hidden tests used to pick inputs, never for selection):
does the model's input-level reading beat its program? For each wrong first answer, take the median-length
hidden test it fails, ask the model (task text only) to predict the output 3x, compare to expected and to c0's output."""
import sys, json, re, ast
sys.argv = sys.argv[:1]
import selbench as S
from lab import data
from lab.sandbox import exec_test
tax = {o['task']: o for o in json.load(open('/private/tmp/claude-501/s/154716225595/scratchpad/taxonomy.json'))}
def norm(s):
    try: v = ast.literal_eval(s.strip())
    except Exception: return None
    if isinstance(v, (list, tuple)): v = [norm(repr(x)) if not isinstance(x, (int, float, str, bool)) else x for x in v]
    if isinstance(v, float) and v == int(v): v = int(v)
    return repr(v)
rows = []
for t in S.load():
    if t['task'] not in tax: continue
    A = [a for a in data.evalplus_asserts(S.B[t['task']], 400) if not exec_test(t['c0'], a)[0]]
    A = [a for a in A if re.match(r'assert (.*) == (.*)$', a, re.S)]
    if not A: continue
    A.sort(key=len); a = A[len(A) // 2]
    call, exp = re.match(r'assert (.*) == (.*)$', a, re.S).groups()
    got = (S.run_values(t['c0'], [call]) or ['?'])[0]
    preds = []
    for j in range(3):
        body = ("Here is a Python function description:\n\n%s\n\nWithout writing code, work out step by step what `%s` should return "
                "according to the description. End with exactly one line: ANSWER: <the return value as a Python literal>") % (S.B[t['task']]['prompt'], call)
        txt = S.chat([{"role": "user", "content": body}], 900 + j, 700, 0.7)
        m = S.ANS.findall(txt); preds.append(norm(m[-1]) if m else None)
    e, g = norm(exp), norm(got)
    r = dict(task=t['task'], cover=tax[t['task']]['cover'], call=call[:80], exp=e, c0=g, preds=preds,
             right=sum(p == e for p in preds), like_c0=sum(p == g for p in preds), none=sum(p is None for p in preds))
    rows.append(r); print(r, flush=True)
json.dump(rows, open('probe.json', 'w'), indent=1)
maj = lambda r, k: r[k] >= 2
for grp in [True, False]:
    R = [r for r in rows if r['cover'] == grp]
    print('%s n=%d  majority right %d  majority = c0 %d  no majority %d' % ('COVER' if grp else 'NONE', len(R), sum(maj(r,'right') for r in R), sum(maj(r,'like_c0') for r in R), sum(not maj(r,'right') and not maj(r,'like_c0') for r in R)))
print('FINISHED')
