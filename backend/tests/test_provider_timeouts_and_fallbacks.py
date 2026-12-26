"""Tests for httpx timeout/transport error wrapping, secret redaction, and AI fallbacks."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.ai.commentary_service import CommentaryService
from app.ai.moderation_service import moderate_chat_message
from app.ai.provider import AIProviderError, GeminiProvider, GroqProvider
from app.database.session import AsyncSessionLocal
from app.services.ball_service import record_next_simulated_ball


@pytest.mark.asyncio
async def test_gemini_timeout_and_request_error_wrap_and_redact_key():
    secret = "AIzaSyFakeTestSecretKey1234567890"
    provider = GeminiProvider(api_key=secret, model="gemini-3.8-flash", timeout=1.0)
    req = httpx.Request(
        "POST",
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent?key={secret}",
    )

    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=httpx.ReadTimeout("timed out", request=req))):
        with pytest.raises(AIProviderError) as exc_info:
            await provider.generate("hello")
        assert secret not in str(exc_info.value)
        assert "timed out" in str(exc_info.value).lower()

    with patch("httpx.AsyncClient.post", new=AsyncMock(side_effect=httpx.ConnectError("dns fail", request=req))):
        with pytest.raises(AIProviderError) as exc_info2:
            await provider.generate("hello")
        assert secret not in str(exc_info2.value)


@pytest.mark.asyncio
async def test_groq_timeout_and_request_error_wrap_and_redact_key():
    secret = "gsk_FakeTestSecretKey1234567890abcdef"
    provider = GroqProvider(api_key=secret, model="openai/gpt-oss-20b", timeout=1.0)
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")

    with patch(
        "httpx.AsyncClient.post",
        new=AsyncMock(side_effect=httpx.ReadTimeout(f"Bearer {secret} timed out", request=req)),
    ):
        with pytest.raises(AIProviderError) as exc_info:
            await provider.generate("hello")
        assert secret not in str(exc_info.value)
        assert "timed out" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_ask_the_match_falls_back_to_secondary_provider_on_primary_timeout(db_session):
    from app.ai.ask_service import ask_the_match

    await record_next_simulated_ball(db_session, "demo", forced_outcome="six")

    primary = GeminiProvider(api_key="AIzaDummy1234567890", model="gemini-3.8-flash", timeout=1.0)
    secondary = GroqProvider(api_key="gsk_Dummy1234567890abcd", model="openai/gpt-oss-20b", timeout=1.0)

    req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent")

    async def _post_side_effect(self, url, **_kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            raise httpx.ReadTimeout("Gemini timed out", request=req)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "R. Sharma is the top scorer with 6 runs."}}]},
            request=httpx.Request("POST", str(url)),
        )

    with patch("app.ai.ask_service.get_ai_provider", return_value=primary), patch(
        "app.ai.ask_service.get_fallback_ai_provider", return_value=secondary
    ), patch("httpx.AsyncClient.post", new=_post_side_effect):
        answer = await ask_the_match(db_session, "demo", "Who is the top scorer?")

    assert "R. Sharma" in answer
    assert "6" in answer


@pytest.mark.asyncio
async def test_commentary_and_moderation_survive_provider_timeout(client, db_session):
    await record_next_simulated_ball(db_session, "demo", forced_outcome="four")
    groq = GroqProvider(api_key="gsk_Dummy1234567890abcd", model="openai/gpt-oss-20b", timeout=1.0)
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")

    svc = CommentaryService()
    with patch("app.ai.commentary_service.get_ai_provider", return_value=groq), patch(
        "httpx.AsyncClient.post", new=AsyncMock(side_effect=httpx.ReadTimeout("timed out", request=req))
    ):
        await svc._process_batch(AsyncSessionLocal, [("demo", 1)])
        banter = await moderate_chat_message("What a brilliant cover drive!")
        abuse = await moderate_chat_message("You are a complete idiot and moron")

    # Commentary stays pending with failure counted, ball feed unaffected
    assert svc.failed_count == 1
    balls = (await client.get("/api/matches/demo/balls?since=0")).json()["balls"]
    assert len(balls) == 1
    assert balls[0]["commentary_status"] == "pending"

    # Local moderation fallback approves normal cricket banter and blocks abuse
    assert banter.allowed is True
    assert banter.source == "local_fallback"
    assert abuse.allowed is False
    assert abuse.source == "local_fallback"


@pytest.mark.asyncio
async def test_gemini_uses_header_not_url_query_and_never_logs_key(caplog):
    import logging

    secret = "AIzaSyHeaderOnlyTestKey9876543210"
    provider = GeminiProvider(api_key=secret, model="gemini-3.5-flash-lite", timeout=5.0)
    captured = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "Krikbuzz AI ready"}]}}]},
            request=request,
        )

    transport = httpx.MockTransport(_handler)
    original_async_client = httpx.AsyncClient

    def _mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return original_async_client(*args, **kwargs)

    with caplog.at_level(logging.INFO):
        with patch("app.ai.provider.httpx.AsyncClient", side_effect=_mock_client):
            reply = await provider.generate("Reply with exactly: Krikbuzz AI ready")

    assert reply == "Krikbuzz AI ready"
    assert "?key=" not in captured["url"]
    assert secret not in captured["url"]
    assert captured["headers"].get("x-goog-api-key") == secret
    assert captured["headers"].get("content-type") == "application/json"

    all_logs = "\n".join(r.getMessage() for r in caplog.records)
    assert secret not in all_logs
    assert "?key=" not in all_logs


@pytest.mark.asyncio
async def test_gemini_error_logs_never_expose_api_key(caplog):
    import logging

    secret = "AIzaSyErrorLogSecret9876543210"
    provider = GeminiProvider(api_key=secret, model="gemini-3.5-flash-lite", timeout=5.0)

    def _error_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            text=f"API key {secret} invalid",
            request=request,
        )

    transport = httpx.MockTransport(_error_handler)
    original_async_client = httpx.AsyncClient

    def _mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return original_async_client(*args, **kwargs)

    with caplog.at_level(logging.DEBUG):
        with patch("app.ai.provider.httpx.AsyncClient", side_effect=_mock_client):
            with pytest.raises(AIProviderError) as exc_info:
                await provider.generate("hello")

    assert secret not in str(exc_info.value)
    all_logs = "\n".join(r.getMessage() for r in caplog.records)
    assert secret not in all_logs
