"""Fresh solutions that each first restate the task and hand-work examples (to break shared misreadings)."""
import sys, json
from concurrent.futures import ThreadPoolExecutor
import selbench as S
from lab import agents
P = ("{prompt}\n\nBefore writing code: (1) restate precisely what the function must return, in your own words; "
     "(2) list every way the description could be read differently, and pick the reading most consistent with the name, "
     "signature and any examples; (3) work out the result for two small inputs by hand. "
     "Then write the complete function in one ```python code block.")
def gen(t):
    out = []
    for i in range(4):
        txt = S.chat([{"role": "user", "content": P.format(prompt=S.B[t['task']]['prompt'])}], 300 + i, 1400, 0.8)
        out.append(agents.parse_code(txt))
    return {'task': t['task'], 'div': out}
if __name__ == "__main__":
  ts = S.load()[:int(sys.argv[1])]
  with ThreadPoolExecutor(2) as ex:
      res = list(ex.map(gen, ts))
  json.dump(res, open('diverse.json', 'w')); print('done', len(res))
