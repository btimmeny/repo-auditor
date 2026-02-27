"""Multi-provider LLM client — OpenAI, Anthropic, Google.

Each provider is called through a unified interface so the adversarial
runner can treat them interchangeably.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Optional

from config import Config

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Unified response from any LLM provider."""
    content: str
    model: str
    provider: str
    duration_sec: float
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Provider implementations
# ---------------------------------------------------------------------------

async def _call_openai(
    system: str, user: str, model: str, temperature: float, max_tokens: int
) -> LLMResponse:
    """Call OpenAI chat completions API."""
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=Config.OPENAI_API_KEY)
    start = time.monotonic()
    try:
        resp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        content = resp.choices[0].message.content or ""
        return LLMResponse(
            content=content,
            model=model,
            provider="openai",
            duration_sec=time.monotonic() - start,
        )
    except Exception as e:
        logger.error("OpenAI call failed (%s): %s", model, e)
        return LLMResponse(
            content="",
            model=model,
            provider="openai",
            duration_sec=time.monotonic() - start,
            error=str(e),
        )


async def _call_anthropic(
    system: str, user: str, model: str, temperature: float, max_tokens: int
) -> LLMResponse:
    """Call Anthropic messages API."""
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=Config.ANTHROPIC_API_KEY)
    start = time.monotonic()
    try:
        resp = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            temperature=temperature,
        )
        content = resp.content[0].text if resp.content else ""
        return LLMResponse(
            content=content,
            model=model,
            provider="anthropic",
            duration_sec=time.monotonic() - start,
        )
    except Exception as e:
        logger.error("Anthropic call failed (%s): %s", model, e)
        return LLMResponse(
            content="",
            model=model,
            provider="anthropic",
            duration_sec=time.monotonic() - start,
            error=str(e),
        )


async def _call_google(
    system: str, user: str, model: str, temperature: float, max_tokens: int
) -> LLMResponse:
    """Call Google GenAI API."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=Config.GOOGLE_API_KEY)
    start = time.monotonic()
    try:
        resp = await asyncio.to_thread(
            client.models.generate_content,
            model=model,
            contents=f"{system}\n\n{user}",
            config=types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
            ),
        )
        content = resp.text or ""
        return LLMResponse(
            content=content,
            model=model,
            provider="google",
            duration_sec=time.monotonic() - start,
        )
    except Exception as e:
        logger.error("Google call failed (%s): %s", model, e)
        return LLMResponse(
            content="",
            model=model,
            provider="google",
            duration_sec=time.monotonic() - start,
            error=str(e),
        )


# ---------------------------------------------------------------------------
# Unified dispatcher
# ---------------------------------------------------------------------------

# Map provider name → (call function, default model)
PROVIDERS: dict[str, tuple] = {
    "openai": (_call_openai, Config.OPENAI_MODEL),
    "anthropic": (_call_anthropic, Config.ANTHROPIC_MODEL),
    "google": (_call_google, Config.GOOGLE_MODEL),
}


def get_available_models() -> list[dict[str, str]]:
    """Return list of configured models with provider info."""
    models = []
    if Config.OPENAI_API_KEY:
        models.append({"provider": "openai", "model": Config.OPENAI_MODEL})
    if Config.ANTHROPIC_API_KEY:
        models.append({"provider": "anthropic", "model": Config.ANTHROPIC_MODEL})
    if Config.GOOGLE_API_KEY:
        models.append({"provider": "google", "model": Config.GOOGLE_MODEL})
    return models


async def call_llm(
    provider: str,
    system: str,
    user: str,
    model: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> LLMResponse:
    """Call a specific LLM provider.

    Args:
        provider: One of 'openai', 'anthropic', 'google'.
        system: System prompt.
        user: User prompt.
        model: Override default model for provider.
        temperature: Sampling temperature.
        max_tokens: Maximum output tokens.
    """
    if provider not in PROVIDERS:
        return LLMResponse(
            content="", model=model or "unknown", provider=provider,
            duration_sec=0.0, error=f"Unknown provider: {provider}",
        )

    call_fn, default_model = PROVIDERS[provider]
    chosen_model = model or default_model

    # Retry with exponential backoff (rate limits)
    max_retries = 3
    for attempt in range(max_retries):
        resp = await call_fn(system, user, chosen_model, temperature, max_tokens)
        if resp.error and ("rate" in resp.error.lower() or "429" in resp.error):
            wait = (2 ** attempt) * 5
            logger.warning(
                "Rate limited by %s, retrying in %ds (attempt %d/%d)",
                provider, wait, attempt + 1, max_retries,
            )
            await asyncio.sleep(wait)
            continue
        return resp

    return resp  # type: ignore[possibly-undefined]


async def call_all_models(
    system: str,
    user: str,
    temperature: float = 0.2,
    max_tokens: int = 4096,
    models: Optional[list[dict[str, str]]] = None,
) -> list[LLMResponse]:
    """Call all configured models in parallel and return results."""
    targets = models or get_available_models()
    if not targets:
        raise RuntimeError("No LLM providers configured. Set API keys in .env")

    tasks = [
        call_llm(
            provider=t["provider"],
            system=system,
            user=user,
            model=t.get("model"),
            temperature=temperature,
            max_tokens=max_tokens,
        )
        for t in targets
    ]
    return await asyncio.gather(*tasks)
