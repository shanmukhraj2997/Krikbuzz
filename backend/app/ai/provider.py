"""AI Provider Adapter supporting Google Gemini, Groq, and deterministic Mock mode."""

import logging
import re
from abc import ABC, abstractmethod
from typing import Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _sanitize_provider_error(text: object) -> str:
    """Redact API keys, Bearer tokens, and query/header credentials from error strings."""
    msg = str(text)
    msg = re.sub(r"([?&]key=)[^&\s'\"]+", r"\1<redacted>", msg)
    msg = re.sub(r"(x-goog-api-key['\"]?\s*[:=]\s*['\"]?)[^\s,'\"\}]+", r"\1<redacted>", msg, flags=re.IGNORECASE)
    msg = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1<redacted>", msg, flags=re.IGNORECASE)
    msg = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "<redacted>", msg)
    msg = re.sub(r"gsk_[0-9A-Za-z]{10,}", "<redacted>", msg)
    return msg


class AIProviderError(Exception):
    """Raised when an AI provider call fails."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class BaseAIProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        max_tokens: int = 256,
        temperature: float = 0.2,
    ) -> str:
        """Send a prompt and return generated text."""


class GeminiProvider(BaseAIProvider):
    """Google Gemini REST adapter (configurable model name, no hardcoded keys)."""

    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float = 12.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        max_tokens: int = 256,
        temperature: float = 0.2,
    ) -> str:
        if not self.api_key:
            raise AIProviderError("GEMINI_API_KEY is not configured.")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        body: dict = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=body, headers=headers)
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                f"Gemini request timed out: {_sanitize_provider_error(exc)}"
            ) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                f"Gemini transport error: {_sanitize_provider_error(exc)}"
            ) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"Gemini API error ({resp.status_code}): {_sanitize_provider_error(resp.text[:200])}",
                status_code=resp.status_code,
            )
        data = resp.json()
        try:
            candidates = data.get("candidates") or []
            parts = candidates[0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts).strip()
        except (IndexError, KeyError, TypeError) as exc:
            raise AIProviderError(f"Unexpected Gemini response shape: {exc}")


class GroqProvider(BaseAIProvider):
    """Groq OpenAI-compatible Chat Completions REST adapter."""

    name = "groq"

    def __init__(self, api_key: str, model: str, timeout: float = 12.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        max_tokens: int = 256,
        temperature: float = 0.2,
    ) -> str:
        if not self.api_key:
            raise AIProviderError("GROQ_API_KEY is not configured.")
        url = "https://api.groq.com/openai/v1/chat/completions"
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=body, headers=headers)
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                f"Groq request timed out: {_sanitize_provider_error(exc)}"
            ) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                f"Groq transport error: {_sanitize_provider_error(exc)}"
            ) from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                f"Groq API error ({resp.status_code}): {_sanitize_provider_error(resp.text[:200])}",
                status_code=resp.status_code,
            )
        data = resp.json()
        try:
            return str(data["choices"][0]["message"]["content"]).strip()
        except (IndexError, KeyError, TypeError) as exc:
            raise AIProviderError(f"Unexpected Groq response shape: {exc}")


class MockAIProvider(BaseAIProvider):
    """
    Deterministic development/test provider used when AI_PROVIDER=mock
    so automated tests and offline demos work without external API keys.
    """

    name = "mock"

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        max_tokens: int = 256,
        temperature: float = 0.2,
    ) -> str:
        raise AIProviderError("MockAIProvider delegates to structured task fallbacks.")


def get_ai_provider() -> BaseAIProvider:
    """Resolve the active AI provider solely from environment configuration."""
    provider = settings.AI_PROVIDER.strip().lower()
    if provider == "gemini":
        return GeminiProvider(
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_MODEL or "gemini-2.0-flash",
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
    if provider == "groq":
        return GroqProvider(
            api_key=settings.GROQ_API_KEY,
            model=settings.GROQ_MODEL or "openai/gpt-oss-20b",
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
    return MockAIProvider()


def get_fallback_ai_provider() -> Optional[BaseAIProvider]:
    """
    Return the secondary configured provider if its API key is present.
    Never makes the app depend on both providers being configured.
    """
    primary = settings.AI_PROVIDER.strip().lower()
    if primary == "groq" and settings.GEMINI_API_KEY.strip():
        return GeminiProvider(
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_MODEL or "gemini-2.0-flash",
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
    if primary == "gemini" and settings.GROQ_API_KEY.strip():
        return GroqProvider(
            api_key=settings.GROQ_API_KEY,
            model=settings.GROQ_MODEL or "openai/gpt-oss-20b",
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
    return None
