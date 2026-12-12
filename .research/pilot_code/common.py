"""Pilot helpers: qwen3.5:9b (no thinking) for every role. Pilot only; never commit."""
import json, sys, time, urllib.request, urllib.error, threading
REPO = '/Users/vedant/Documents/Reflexion520'
sys.path.insert(0, REPO)
from lab import agents, data
from lab.model import ModelError
MODEL = 'qwen3.5:9b'
import os
# Where the model server is. Default: Ollama on this machine. Set OLLAMA_URL to use a tunnel to a rented GPU.
OLLAMA_URL = os.environ.get('OLLAMA_URL', 'http://localhost:11434')
CAP = int(os.environ.get('CAP', 4000))
# Optional reply budget for quiz prompts (those that ask for an "ANSWER:" line). 0 = off (the frozen behaviour).
# When set, a quiz reply that reaches BUDGET tokens without finishing is stopped and the model is asked once for its
# final line, instead of running to CAP and being re-asked up to 3 times. Not part of the Dec 9 rule: opt-in only.
BUDGET = int(os.environ.get('BUDGET', 0))
# LASTCHANCE=1: a quiz reply that hits CAP is not re-asked; the model is asked once for its final line (Dec 12 fallback).
LASTCHANCE = bool(os.environ.get('LASTCHANCE'))
WRAP_UP = ("Time is up. Do not reason any further. Reply with exactly one line and nothing else: "
           "ANSWER: <the return value as a Python literal>")
# Raw pilot data lives outside git (see .git/info/exclude). Override with the PILOT environment variable.
PILOT = os.environ.get('PILOT', REPO + '/.pilot_data/kos4')
os.makedirs(PILOT, exist_ok=True)

class Qwen35:
    def __init__(self, model=MODEL):
        self.model, self.calls, self.lock = model, 0, threading.Lock()
    def chat(self, messages, seed, max_tokens=900, temperature=0.2):
        if BUDGET and 'ANSWER:' in messages[-1]["content"]:
            text, cut = self._chat(messages, seed, BUDGET, temperature)
            if not cut:
                return text
            last, _ = self._chat(messages + [{"role": "assistant", "content": text}, {"role": "user", "content": WRAP_UP}],
                                 seed, 80, 0)
            with self.lock:
                open(PILOT + '/forced.log', 'a').write(json.dumps({"seed": seed, "head": messages[-1]["content"][:80], "last": last[:120]}) + "\n")
            return text + "\n[TIME UP]\n" + last
        max_tokens = max(max_tokens, CAP)
        if LASTCHANCE and 'ANSWER:' in messages[-1]["content"]:
            text, cut = self._chat(messages, seed, max_tokens, temperature)
            if not cut:
                return text
            last, _ = self._chat(messages + [{"role": "assistant", "content": text}, {"role": "user", "content": WRAP_UP}],
                                 seed, 80, 0)
            with self.lock:
                open(PILOT + '/forced.log', 'a').write(json.dumps({"seed": seed, "cap": True, "head": messages[-1]["content"][:80], "last": last[:120]}) + "\n")
            return text + "\n[TIME UP]\n" + last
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
                req = urllib.request.Request(OLLAMA_URL + "/api/chat", body, {"Content-Type": "application/json"})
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
