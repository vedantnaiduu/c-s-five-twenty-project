# Rules learned from failures

One line per fix. Applied to every later unit.

- Never name a project file after a stdlib module: `select.py` broke `subprocess`.
- Run generated code through `exec(compile(open(path, encoding='utf-8').read()))`: Python 3.9 misreads long non-ASCII lines when given a file path.
- Separate model calls from scoring, so a slow test can't hold the model and scoring can rerun for free.
- Only one writer per results file: overlapping batches made duplicate rows. The engine holds a lock.
- Keep single-task Ollama 500 errors as logged rows, and trip the breaker only on consecutive failures.
- Test both alarm types on the same tasks: unmatched arms made the checker look far better than it was.
- A pass needs a run-to-the-end token: `sys.exit(0)` inside an answer scored as passing.
- Never cache a failed model call as a result: it turns an outage into permanent empty data.
- A done check must verify current inputs, not that a file exists.
- Pick loop tasks without using alarm labels: selecting on known wrong tests favors the checker.
