"""Ollama client with error handling. Any object with .chat() can replace it in tests."""
import json
import urllib.error
import urllib.request

MODEL = "qwen2.5-coder:7b"
DIGEST = "dae161e27b0e"
URL = "http://localhost:11434"


class ModelError(RuntimeError):
    pass


class Ollama:
    def __init__(self, model=MODEL, url=URL):
        self.model, self.url, self.calls = model, url, 0

    def verify(self):
        with urllib.request.urlopen(self.url + "/api/tags", timeout=20) as r:
            tags = json.load(r)["models"]
        match = [m for m in tags if m["name"] == self.model]
        if not match or not match[0]["digest"].startswith(DIGEST):
            raise ModelError("model %s with digest %s is not installed" % (self.model, DIGEST))

    def chat(self, messages, seed, max_tokens=900, temperature=0.2):
        body = json.dumps({
            "model": self.model, "stream": False, "messages": messages,
            "options": {"temperature": temperature, "seed": seed, "num_predict": max_tokens, "num_ctx": 8192},
        }).encode()
        req = urllib.request.Request(self.url + "/api/chat", body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.load(r)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ModelError(str(e)) from e
        self.calls += 1
        return data["message"]["content"]
