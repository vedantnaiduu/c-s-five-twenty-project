"""Model-free type-aware input mutation (differential fuzzing among candidates), seeded from the frozen inputs."""
import ast, random


def _mut_val(v, rng, depth=0):
    if isinstance(v, bool):
        return not v
    if isinstance(v, int):
        return rng.choice([v + 1, v - 1, 0, 1, -v, v * 2, v // 2, rng.randint(-10, 10), rng.randint(0, 100)])
    if isinstance(v, float):
        return rng.choice([v + 0.5, -v, 0.0, v * 2, round(v, 1), 1e-9, float(int(v))])
    if isinstance(v, str):
        ops = [lambda s: s + rng.choice(' ,.!?-_'), lambda s: rng.choice(' ,.!') + s, lambda s: s.upper(),
               lambda s: s.lower(), lambda s: s[::-1], lambda s: s[:max(0, len(s) - 1)], lambda s: '',
               lambda s: s.replace(' ', '  '), lambda s: s + ' ' + s, lambda s: s.capitalize(),
               lambda s: s + rng.choice('aeiouAEIOU0123456789'), lambda s: (s[:len(s) // 2] + rng.choice('.,; ') + s[len(s) // 2:])]
        return rng.choice(ops)(v)
    if isinstance(v, (list, tuple)):
        l = list(v)
        op = rng.randrange(7)
        if op == 0 and l:
            i = rng.randrange(len(l)); l[i] = _mut_val(l[i], rng, depth + 1)
        elif op == 1 and l:
            l.append(rng.choice(l))
        elif op == 2 and l:
            l.pop(rng.randrange(len(l)))
        elif op == 3:
            rng.shuffle(l)
        elif op == 4:
            l = []
        elif op == 5 and l:
            l = l[:1]
        elif l:
            l = l + [_mut_val(rng.choice(l), rng, depth + 1)]
        return tuple(l) if isinstance(v, tuple) else l
    if isinstance(v, dict) and v:
        d = dict(v); k = rng.choice(list(d)); d[k] = _mut_val(d[k], rng, depth + 1); return d
    if isinstance(v, set):
        return set(_mut_val(list(v), rng, depth + 1)) if all(not isinstance(x, (list, dict, set)) for x in v) else v
    return v


def parse_call(call, fn):
    try:
        node = ast.parse(call, mode='eval').body
        if not (isinstance(node, ast.Call) and getattr(node.func, 'id', None) == fn) or node.keywords:
            return None
        return [ast.literal_eval(a) for a in node.args]
    except Exception:
        return None


def fuzz(calls, fn, n=150, seed=0, max_len=200):
    rng = random.Random(seed)
    seeds = [a for a in (parse_call(c, fn) for c in calls) if a is not None]
    out, seen = [], set(calls)
    tries = 0
    while seeds and len(out) < n and tries < n * 20:
        tries += 1
        args = list(rng.choice(seeds))
        for _ in range(rng.choice([1, 1, 2, 3])):
            i = rng.randrange(len(args)) if args else 0
            if args:
                args[i] = _mut_val(args[i], rng)
        c = '%s(%s)' % (fn, ', '.join(repr(a) for a in args))
        if c not in seen and len(c) <= max_len:
            seen.add(c); out.append(c)
    out.sort(key=len)
    return out
