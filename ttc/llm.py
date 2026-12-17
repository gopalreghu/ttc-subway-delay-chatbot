"""Small client for an OpenAI-compatible chat endpoint (Ollama by default)."""

import os

import requests

PRESETS = {
    "ollama": ("http://localhost:11434/v1", "qwen2.5-coder:7b"),
    "lmstudio": ("http://localhost:1234/v1", "local-model"),
}


class ChatLLM:
    def __init__(self, provider=None, model=None, temperature=0.0,
                 timeout_s=180.0):
        provider = provider or os.getenv("LLM_PROVIDER", "ollama")
        if provider not in PRESETS:
            raise ValueError(f"unknown provider {provider!r}; choose one of {sorted(PRESETS)}")
        base, default_model = PRESETS[provider]
        self.base_url = os.getenv("LLM_BASE_URL", base).rstrip("/")
        self.model = model or os.getenv("LLM_MODEL", default_model)
        self.temperature = temperature
        self.timeout_s = timeout_s

    @property
    def name(self):
        return self.model

    def chat(self, messages):
        body = {"model": self.model, "messages": messages, "temperature": self.temperature}
        r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=self.timeout_s)
        if r.status_code >= 400:
            raise RuntimeError(f"LLM endpoint returned {r.status_code}: {r.text[:300]}")
        return r.json()["choices"][0]["message"]["content"] or ""


class ReplayLLM:
    """For tests: returns canned replies in order."""

    name = "replay"

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls: list[list[dict]] = []

    def chat(self, messages):
        self.calls.append(messages)
        if not self.replies:
            raise RuntimeError("ReplayLLM ran out of replies")
        return self.replies.pop(0)
