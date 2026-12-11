"""Pilot helpers: qwen3.5:9b (no thinking) for every role. Pilot only; never commit."""
import json, sys, time, urllib.request, urllib.error, threading
REPO = '/Users/vedant/Documents/Reflexion520'
sys.path.insert(0, REPO)
from lab import agents, data
from lab.model import ModelError
MODEL = 'qwen3.5:9b'
import os
CAP = int(os.environ.get('CAP', 4000))
# Raw pilot data lives outside git (see .git/info/exclude). Override with the PILOT environment variable.
PILOT = os.environ.get('PILOT', REPO + '/.pilot_data/kos4')
os.makedirs(PILOT, exist_ok=True)

class Qwen35:
    def __init__(self, model=MODEL):
        self.model, self.calls, self.lock = model, 0, threading.Lock()
    def chat(self, messages, seed, max_tokens=900, temperature=0.2):
        max_tokens = max(max_tokens, CAP)
        # Never return a cut-off reply: re-ask with a new seed (up to 2 times), then return the last reply marked cut off.
        for k in range(3):
            text, cut = self._chat(messages, seed + 7919 * k, max_tokens, temperature)
            if not cut:
                return text
            with self.lock:
                open(PILOT + '/truncations.log', 'a').write(json.dumps({"seed": seed + 7919 * k, "retry": k, "head": messages[-1]["content"][:80]}) + "\n")
        return text + "\n[CUT OFF]"

    def _chat(self, messages, seed, max_tokens, temperature):
        body = json.dumps({"model": self.model, "stream": False, "think": False, "messages": messages,
            "options": {"temperature": temperature, "seed": seed, "num_predict": max_tokens, "num_ctx": 16384}}).encode()
        for attempt in range(3):
            try:
                req = urllib.request.Request("http://localhost:11434/api/chat", body, {"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=600) as r:
                    d = json.load(r)
                with self.lock:
                    self.calls += 1
                return d["message"]["content"], d.get("done_reason") == "length"
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                err = e; time.sleep(5)
        raise ModelError(str(err))

def jl_read(path):
    try: return [json.loads(l) for l in open(path) if l.strip()]
    except FileNotFoundError: return []
