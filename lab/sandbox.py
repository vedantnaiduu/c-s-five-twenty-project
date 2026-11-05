"""Runs generated code in a macOS sandbox: no network, writes only to temp dirs."""
import os
import resource
import secrets
import signal
import subprocess
import sys
import tempfile

PROFILE = (
    '(version 1)(allow default)(deny network*)(deny file-write*)'
    '(allow file-write* (subpath "/private/tmp")(subpath "/private/var/folders")'
    '(literal "/dev/null"))'
)
PRELUDE = "from typing import *\nimport math, re, collections, itertools, functools, heapq, bisect\n"
TIMEOUT_RC = -9


MAX_OUTPUT = 1_000_000


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
    resource.setrlimit(resource.RLIMIT_FSIZE, (50_000_000, 50_000_000))
    os.setsid()


def run_python(source, timeout):
    """Returns (returncode, stdout tail). Timed-out runs return TIMEOUT_RC."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(source)
        path = f.name
    # exec/compile avoids Python 3.9's tokenizer failure on long non-ASCII lines.
    boot = "exec(compile(open(%r,encoding='utf-8').read(),'c','exec'))" % path
    with tempfile.TemporaryFile() as output:
        proc = subprocess.Popen(
            ["sandbox-exec", "-p", PROFILE, sys.executable, "-I", "-c", boot],
            stdout=output, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            cwd="/tmp", preexec_fn=_limits,
        )
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            code = TIMEOUT_RC
        finally:
            os.unlink(path)
        if code == TIMEOUT_RC:
            return code, ""
        size = output.seek(0, os.SEEK_END)
        output.seek(max(0, size - MAX_OUTPUT))
        return code, output.read().decode("utf-8", "replace")


_TEST_TEMPLATE = """
import ast as _a
_t = %r
try:
    exec(_t)
    print('@@PASS')
except BaseException as _e:
    try:
        _n = _a.parse(_t).body[0].test
        _c = _n.left if isinstance(_n, _a.Compare) else _n
        print('@@FAIL' + repr(eval(compile(_a.Expression(_c), 'x', 'eval')))[:300])
    except BaseException as _e2:
        print('@@FAIL' + str(_e2)[:300])
"""


def exec_test(code, test, timeout=6):
    """Runs one assert against code. Returns (passed, observed_output)."""
    rc, out = run_python(PRELUDE + code + "\n" + _TEST_TEMPLATE % test, timeout)
    if rc == TIMEOUT_RC:
        return False, "TIMEOUT"
    i = out.rfind("@@")
    if i < 0:
        return False, "ERROR"
    if out[i:].startswith("@@PASS"):
        return True, ""
    return False, out[i + 6:].strip()


def passes(source, timeout):
    """True only if every line ran: an early sys.exit(0) must not count as passing."""
    token = "@@DONE" + secrets.token_hex(8)
    rc, out = run_python(source + "\nprint(%r)\n" % token, timeout)
    return rc == 0 and token in out
