import json
import os
import time
from typing import Any, Protocol

import httpx


class QuotaExceeded(RuntimeError):
    """The AI provider refused the request: quota or rate limit reached."""


class LLMClient(Protocol):
    def chat(self, messages: list[dict], tools: list[dict]) -> dict[str, Any]: ...


class FakeLLM:
    """Returns scripted replies, for tests."""

    def __init__(self, replies: list[dict]) -> None:
        self.replies = list(replies)

    def chat(self, messages, tools):
        return self.replies.pop(0)


class OllamaClient:
    def __init__(self, model: str, url: str = "http://localhost:11434",
                 fmt: str | None = None) -> None:
        self.model, self.url, self.fmt = model, url, fmt

    def chat(self, messages, tools):
        payload = {"model": self.model, "messages": messages, "tools": tools,
                   "stream": False, "options": {"temperature": 0}}
        if self.fmt:
            payload["format"] = self.fmt
        response = httpx.post(f"{self.url}/api/chat", json=payload, timeout=600)
        response.raise_for_status()
        return response.json()["message"]


class GroqClient:
    URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, fmt: str | None = None) -> None:
        self.model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
        self.key, self.fmt = os.environ["GROQ_API_KEY"], fmt

    def chat(self, messages, tools):
        sent, pending = [], []
        for m in messages:
            if m.get("tool_calls"):
                calls = []
                for c in m["tool_calls"]:
                    pending.append(c["id"])
                    calls.append({"id": c["id"], "type": "function", "function": {
                        "name": c["function"]["name"],
                        "arguments": json.dumps(c["function"]["arguments"])}})
                sent.append({"role": "assistant", "content": "", "tool_calls": calls})
            elif m["role"] == "tool":
                sent.append({"role": "tool", "tool_call_id": pending.pop(0),
                             "content": m["content"]})
            else:
                sent.append({"role": m["role"], "content": m.get("content") or ""})

        payload = {"model": self.model, "messages": sent, "temperature": 0}
        if tools:
            payload["tools"] = tools
        if self.fmt:
            payload["response_format"] = {"type": "json_object"}

        # Two tries at most, short waits: a busy quota must fail fast.
        for _ in range(2):
            response = httpx.post(self.URL, json=payload, timeout=30,
                                  headers={"Authorization": f"Bearer {self.key}"})
            if response.status_code != 429:
                break
            time.sleep(min(float(response.headers.get("retry-after", 3)), 5))
        if response.status_code == 429:
            raise QuotaExceeded("AI quota reached")
        response.raise_for_status()

        message = response.json()["choices"][0]["message"]
        reply = {"role": "assistant", "content": message.get("content") or ""}
        if message.get("tool_calls"):
            reply["tool_calls"] = [{"id": c["id"], "function": {
                "name": c["function"]["name"],
                "arguments": json.loads(c["function"]["arguments"])}}
                for c in message["tool_calls"]]
        return reply


def make_llm(fmt: str | None = None):
    if os.getenv("GROQ_API_KEY"):
        return GroqClient(fmt)
    return OllamaClient("qwen2.5:3b", fmt=fmt)