"""Minimal OpenAI-compatible chat client (standard library only).

Works with any endpoint that speaks ``POST /chat/completions`` --
OpenAI, Vercel AI Gateway, a local server, etc. Configure via
``LLM_API_KEY``, ``LLM_BASE_URL`` and ``LLM_MODEL``.
"""

from __future__ import annotations

import json
import os
import urllib.request


class LLM:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ):
        self.api_key = api_key or os.environ.get("LLM_API_KEY", "")
        self.base_url = (
            base_url or os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
        ).rstrip("/")
        self.model = model or os.environ.get("LLM_MODEL", "gpt-4o-mini")
        if not self.api_key:
            raise RuntimeError("LLM_API_KEY is not set")

    def chat(self, system: str, user: str, max_tokens: int = 4000) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
        }
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode(),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
        return data["choices"][0]["message"]["content"].strip()
