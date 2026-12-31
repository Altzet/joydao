"""Запрос к Anthropic Messages API (ключ — ANTHROPIC_API_KEY)."""
from __future__ import annotations

import aiohttp

from . import config

API_URL = "https://api.anthropic.com/v1/messages"


async def ask(system: str, prompt: str, max_tokens: int = 1024) -> str:
    """Один запрос: системный текст и сообщение → ответ модели."""
    headers = {
        "x-api-key": config.ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": config.ANTHROPIC_MODEL,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }
    async with aiohttp.ClientSession() as s:
        async with s.post(API_URL, json=payload, headers=headers,
                          timeout=aiohttp.ClientTimeout(total=60)) as r:
            data = await r.json()
            if r.status != 200:
                raise RuntimeError(f"Anthropic API {r.status}: {data}")
            return data["content"][0]["text"].strip()
