"""Thin LLM wrapper (Groq via its OpenAI-compatible API) with retry + model fallback."""
from __future__ import annotations

import os
import re
import time

from openai import OpenAI

PRIMARY_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL", "openai/gpt-oss-20b")

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY"),
            base_url=os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
        )
    return _client


def chat(system: str, user: str, temperature: float = 0.3) -> str:
    """Single-turn completion. We deliberately avoid tool-calling: the agent's
    'tools' (recall/retain) are orchestrated in Python, which removes a whole
    class of malformed-function-call failures from smaller models."""
    last_err: Exception | None = None
    for model in (PRIMARY_MODEL, FALLBACK_MODEL):
        for attempt in range(2):
            try:
                resp = _get_client().chat.completions.create(
                    model=model,
                    temperature=temperature,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": user}],
                )
                text = resp.choices[0].message.content or ""
                # qwen3 may emit <think>...</think> reasoning blocks
                return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
            except Exception as exc:  # rate limit / transient
                last_err = exc
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"LLM call failed on all models: {last_err}")
