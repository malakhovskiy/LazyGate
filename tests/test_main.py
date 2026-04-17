import pytest
import httpx
from unittest.mock import patch, MagicMock

from httpx import ASGITransport
from config import config
from main import app, monitor

@pytest.mark.asyncio
async def test_normal_profile_no_mutation():
    # Force GPU load to Normal state
    monitor._current_load = 0.0

    payload = {
        "model": "llama-3",
        "messages": [{"role": "user", "content": "Help me"}],
        "max_tokens": 1000
    }

    mock_response = httpx.Response(200, json={"id": "test_id", "choices": []})

    with patch("main.http_client.post", return_value=mock_response) as mock_post:
        transport = ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/v1/chat/completions", json=payload)
            
            assert response.status_code == 200
            mock_post.assert_called_once()
            
            # Assert payload was passed without modification
            called_kwargs = mock_post.call_args.kwargs
            sent_json = called_kwargs.get("json")
            assert sent_json["max_tokens"] == 1000
            assert len(sent_json["messages"]) == 1
            assert sent_json["messages"][0]["role"] == "user"

@pytest.mark.asyncio
async def test_tired_profile_mutation():
    # Force GPU load to trigger the 'tired' profile (75%)
    monitor._current_load = 80.0

    payload = {
        "model": "llama-3",
        "messages": [{"role": "user", "content": "Help me"}],
        "max_tokens": 1000
    }

    mock_response = httpx.Response(200, json={"id": "test_id", "choices": []})

    with patch("main.http_client.post", return_value=mock_response) as mock_post:
        transport = ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/v1/chat/completions", json=payload)
            
            assert response.status_code == 200
            
            called_kwargs = mock_post.call_args.kwargs
            sent_json = called_kwargs.get("json")
            
            # Tired profile enforces 70% max_tokens modifiers
            assert sent_json["max_tokens"] == 700
            
            # Messages should be prepended with the system instruction
            assert len(sent_json["messages"]) == 2
            assert sent_json["messages"][0]["role"] == "system"
            assert "concise" in sent_json["messages"][0]["content"].lower()


@pytest.mark.asyncio
async def test_extremely_lazy_profile_mutation():
    # Force GPU load to trigger the 'extremely_lazy' profile
    monitor._current_load = 95.0  # Slightly above threshold

    payload = {
        "model": "llama-3",
        "messages": [{"role": "user", "content": "Test prompt"}],
        "max_tokens": 1000
    }

    mock_response = httpx.Response(200, json={"id": "test_id", "choices": []})

    with patch("main.http_client.post", return_value=mock_response) as mock_post:
        transport = ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/v1/chat/completions", json=payload)
            
            assert response.status_code == 200
            
            called_kwargs = mock_post.call_args.kwargs
            sent_json = called_kwargs.get("json")
            
            # Expected modified tokens
            assert sent_json["max_tokens"] == int(1000 * 0.3)
            assert len(sent_json["messages"]) > 1
