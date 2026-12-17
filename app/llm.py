from typing import Any, Protocol

import httpx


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