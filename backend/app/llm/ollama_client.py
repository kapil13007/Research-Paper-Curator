"""LLM client — uses Groq API with rate limit retry."""
import asyncio
import json
import os
from typing import AsyncGenerator

import httpx

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
MAX_RETRIES = 3


def _headers():
    return {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }


async def chat(system: str, user: str) -> str:
    for attempt in range(MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    GROQ_API_URL,
                    headers=_headers(),
                    json={
                        "model": GROQ_MODEL,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 1024,
                    },
                )
                if resp.status_code == 429:
                    wait = 2 ** attempt * 5
                    print(f"[groq] Rate limited, waiting {wait}s...")
                    await asyncio.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]
        except httpx.HTTPStatusError:
            if attempt == MAX_RETRIES - 1:
                raise
            await asyncio.sleep(5)
    return ""


async def chat_stream(system: str, user: str) -> AsyncGenerator[str, None]:
    for attempt in range(MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream(
                    "POST",
                    GROQ_API_URL,
                    headers=_headers(),
                    json={
                        "model": GROQ_MODEL,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 1024,
                        "stream": True,
                    },
                ) as resp:
                    if resp.status_code == 429:
                        wait = 2 ** attempt * 5
                        print(f"[groq] Rate limited, waiting {wait}s...")
                        await asyncio.sleep(wait)
                        continue
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data = line[6:]
                        if data.strip() == "[DONE]":
                            return
                        try:
                            chunk = json.loads(data)
                            token = chunk["choices"][0]["delta"].get("content", "")
                            if token:
                                yield token
                        except Exception:
                            continue
                    return
        except httpx.HTTPStatusError:
            if attempt == MAX_RETRIES - 1:
                raise
            await asyncio.sleep(5)