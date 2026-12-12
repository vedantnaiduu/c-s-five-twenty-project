"""Dec 12 replay check for the quiz reply budget (change A) and the unquoted-text reader (change B).
Pass marks are pre-registered in .research/exploration_log.md ("Dec 12 pre-registration"). Pilot only.

Replays cached full-length quiz replies: a reply longer than the budget is cut there and the model is asked once for
its final line. Budgets are in tokens; the cut is made at 3.1 characters per token, the low end of what the capped
replies show (3.1 to 4.0), so the replayed prefix is no longer than the real one would be.
The reference solution's output is used only to score answers.
"""
import hashlib, json, sys, threading, urllib.request
import exp4 as X
from common import jl_read, PILOT, data, WRAP_UP
S = X.S
CPT = 3.1
FC_P = PILOT + '/budget_cache.jsonl'
FC = {r['k']: r['v'] for r in jl_read(FC_P)}
MODE = {'budget': None, 'reader': False}
SEEN = {}          # key -> (task, call)
_orig_chat, _orig_preds3 = S.chat, X.preds3
_lock = threading.Lock()


def key(messages, seed, max_tokens, temperature):
    return hashlib.sha256(json.dumps([messages, seed, max_tokens, temperature]).encode()).hexdigest()


def forced(messages, prefix, k, tag):
    fk = k + ':' + tag
    if fk not in FC:
        body = json.dumps({"model": "qwen3.5:9b", "stream": False, "think": False,
            "messages": messages + [{"role": "assistant", "content": prefix}, {"role": "user", "content": WRAP_UP}],
            "options": {"temperature": 0, "seed": 1, "num_predict": 80, "num_ctx": 16384}}).encode()
        req = urllib.request.Request("http://localhost:11434/api/chat", body, {"Content-Type": "application/json"})
        v = json.load(urllib.request.urlopen(req, timeout=900))["message"]["content"]
        with _lock:
            FC[fk] = v; open(FC_P, 'a').write(json.dumps({'k': fk, 'v': v}) + '\n')
    return FC[fk]


def budgeted(messages, full, k, budget):
    """budget: tokens, or 'cap' (ask for the final line only when the full-length reply was cut at the cap)."""
    cut = '[CUT OFF]' in full
    body = full.replace('\n[CUT OFF]', '')
    if budget == 'cap':
        return body + '\n[TIME UP]\n' + forced(messages, body, k, 'cap') if cut else full
    n = int(budget * CPT)
    if len(body) <= n:
        return full
    prefix = body[:n]
    if '\n' in prefix[n // 2:]:
        prefix = prefix[:prefix.rfind('\n')]
    return prefix + '\n[TIME UP]\n' + forced(messages, prefix, k, str(budget))


def chat(messages, seed, max_tokens=600, temperature=0.2):
    full = _orig_chat(messages, seed, max_tokens, temperature)
    if MODE['budget'] is None or 'ANSWER:' not in messages[-1]["content"]:
        return full
    return budgeted(messages, full, key(messages, seed, max_tokens, temperature), MODE['budget'])


def preds3(t, call, seed):
    msg = [{"role": "user", "content": X.OLD_Q % (S.B[t['task']]['prompt'], call)}]
    for j in range(3):
        SEEN[key(msg, seed + j, 700, 0.7)] = (t['task'], call, msg, t.get('ann'))
    out = _orig_preds3(t, call, seed)
    if MODE['reader'] and t.get('ann') == 'str':
        out = [repr(p.strip()) if p and S.lit(p) is None else p for p in out]
    return out


S.chat, X.preds3 = chat, preds3
ARMS = ('keep', 'kos', 'm', 'a', 'ma', 'p', 'map')


def rescore(budget, reader):
    MODE['budget'], MODE['reader'] = budget, reader
    return {n: X.run(n) for n in sorted(X.ROWS) if n in X.POOL and data.plus_record(n) is not None}


def answer(text, ann, reader):
    if '[CUT OFF]' in text:
        return None
    m = S.ANS.findall(text)
    if not m:
        return None
    if S.lit(m[-1]) is not None:
        return S.lit(m[-1])
    return repr(m[-1].strip()) if reader and ann == 'str' else None


if __name__ == '__main__':
    base = rescore(None, False)
    n_tasks = len(base)
    ref = {}
    for k, (task, call, msg, ann) in SEEN.items():
        if (task, call) not in ref:
            r = data.plus_record(task)
            ref[(task, call)] = S.run_values(r.get('code') or r['prompt'] + r['canonical_solution'], [call])[0]
    right = lambda a, task, call: a is not None and X.clean(ref[(task, call)]) and X.eq(X.val(a), X.val(ref[(task, call)]))
    full = {k: S.CACHE[k] for k in SEEN if k in S.CACHE}
    print('tasks %d, quiz replies %d, cut at the cap %d' % (n_tasks, len(full), sum('[CUT OFF]' in v for v in full.values())))
    b_ok = lambda R: sum(R[n]['kos'] for n in R)
    broke = lambda R, arm: sum(base[n]['keep'] and not R[n][arm] for n in R)
    line = lambda R: ' '.join('%s %d(broke %d)' % (a, sum(R[n][a] for n in R), broke(R, a)) for a in ARMS)
    print('FULL-LENGTH  ', line(base), flush=True)

    for budget in (1500, 2000, 2500, 'cap'):
        over = same = both = 0; fr = br = 0; tasks = set(); newans = 0
        for k, v in full.items():
            task, call, msg, ann = SEEN[k]
            bv = budgeted(msg, v, k, budget)
            a0, a1 = answer(v, ann, False), answer(bv, ann, False)
            fr += right(a0, task, call); br += right(a1, task, call)
            if bv is not v:
                over += 1; tasks.add(task)
                if a0 is not None and a1 is not None:
                    both += 1; same += a0 == a1
                if a0 is None and a1 is not None:
                    newans += 1
        R = rescore(budget, False)
        m1 = both > 0 and same / both >= 0.9
        m2 = br >= fr - 1
        m3 = broke(R, 'kos') == 0 and b_ok(R) >= b_ok(base)
        enough = budget == 'cap' or (over >= 40 and len(tasks) >= 6)
        flips = [n for n in R if R[n]['pick']['kos'] != base[n]['pick']['kos']]
        print('BUDGET %s: stopped replies %d from %d tasks | same answer %d of %d | correct quiz answers full %d, budgeted %d | '
              'answers where there was none %d' % (budget, over, len(tasks), same, both, fr, br, newans))
        print('   ', line(R), '| kos choice changed on', flips)
        print('    marks: same>=90%% %s, correct %s, rescoring %s -> %s' % (m1, m2, m3,
              'NOT ENOUGH DATA' if not enough else ('PASS' if m1 and m2 and m3 else 'FAIL')), flush=True)

    # Change B: reader for unquoted text answers
    rec = good = changed = 0
    for k, v in full.items():
        task, call, msg, ann = SEEN[k]
        a0, a1 = answer(v, ann, False), answer(v, ann, True)
        if a0 is not None and a0 != a1:
            changed += 1
        if a0 is None and a1 is not None:
            rec += 1; good += right(a1, task, call)
    R = rescore(None, True)
    okB = changed == 0 and good >= rec - good and all(broke(R, a) == 0 for a in ARMS)
    print('READER B: readable today and changed %d | recovered answers %d, correct %d' % (changed, rec, good))
    print('   ', line(R), '| kos choice changed on', [n for n in R if R[n]['pick']['kos'] != base[n]['pick']['kos']])
    print('    ->', 'PASS' if okB else 'FAIL', flush=True)
    R = rescore(2000, True)
    print('A(2000)+B    ', line(R))
    print('FINISHED')
