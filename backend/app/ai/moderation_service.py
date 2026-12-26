"""Chat moderation service with AI check and conservative local safety fallback."""

import json
import logging
import re
from dataclasses import dataclass

from app.ai.provider import AIProviderError, get_ai_provider

logger = logging.getLogger(__name__)

# Local safety net used when provider is unavailable/mocked/rate-limited.
# Keeps normal cricket banter ("crush them", "destroy the bowling", "six!") allowed.
_BLOCKED_PATTERNS = [
    re.compile(r"\b(idiot|moron|stupid\s+fan|trash\s+human|loser)\b", re.IGNORECASE),
    re.compile(r"\b(kill\s+(yourself|him|her|you)|die\s+you|go\s+die)\b", re.IGNORECASE),
    re.compile(r"\b(f+u+c+k+|s+h+i+t+|b+i+t+c+h+|a+s+s+h+o+l+e+|b+a+s+t+a+r+d+)\b", re.IGNORECASE),
    re.compile(r"\b(scam\s+link|buy\s+crypto|free\s+money\s+click)\b", re.IGNORECASE),
    re.compile(r"\b(slur|racial\s+slur|terrorist)\b", re.IGNORECASE),
]

MODERATION_SYSTEM_PROMPT = (
    "You are a sports fan-chat safety moderator for a cricket match. "
    "Respond ONLY with JSON: {\"allowed\": true|false, \"reason\": \"short reason\"}. "
    "Allow passionate cricket banter, cheers, frustration with shots, and friendly rivalry. "
    "Block hate speech, slurs, harassment, threats, explicit profanity, and spam."
)


@dataclass(frozen=True)
class ModerationResult:
    allowed: bool
    reason: str
    source: str  # ai | local_fallback


def _local_moderate(text: str) -> ModerationResult:
    for pattern in _BLOCKED_PATTERNS:
        if pattern.search(text):
            return ModerationResult(
                allowed=False,
                reason="Message contains abusive or unsafe language.",
                source="local_fallback",
            )
    return ModerationResult(allowed=True, reason="Approved", source="local_fallback")


async def moderate_chat_message(text: str) -> ModerationResult:
    """Moderate a chat message BEFORE persisting or broadcasting."""
    cleaned = text.strip()
    if not cleaned:
        return ModerationResult(allowed=False, reason="Message cannot be empty.", source="local_fallback")

    provider = get_ai_provider()
    if provider.name == "mock":
        return _local_moderate(cleaned)

    try:
        raw = await provider.generate(
            prompt=f"Moderate this cricket fan chat message:\n\"\"\"{cleaned}\"\"\"",
            system_prompt=MODERATION_SYSTEM_PROMPT,
            max_tokens=200,
            temperature=0.0,
        )
        # Extract JSON block even if model wraps it in markdown fences
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise ValueError("No JSON object returned")
        parsed = json.loads(match.group(0))
        raw_allowed = parsed.get("allowed", True)
        if isinstance(raw_allowed, bool):
            allowed = raw_allowed
        elif isinstance(raw_allowed, str):
            allowed = raw_allowed.strip().lower() not in ("false", "0", "no")
        else:
            allowed = bool(raw_allowed)
        reason = str(parsed.get("reason", "Moderation check completed."))[:160]
        return ModerationResult(allowed=allowed, reason=reason, source="ai")
    except (AIProviderError, ValueError, json.JSONDecodeError) as exc:
        logger.warning("AI moderation fallback triggered (%s)", exc)
        return _local_moderate(cleaned)
