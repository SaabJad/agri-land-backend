
from __future__ import annotations

import io
import logging
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.ai import router as ai_router
from app.core.config import settings
from app.core.database import get_db
from app.models import AssistantMessage, AssistantMessageRole, AssistantSession, Farm, Plot, User
from app.services.llm_prompt_builder import (
    build_conversation_history_messages,
    build_system_prompt,
    serialize_farm_context_for_llm,
)
from app.services.llm_provider import generate_farm_response
from app.services.tool_registry import get_tool_spec_for_llm


# ---------------------------------------------------------------------------
# Shared fake DB helpers
# ---------------------------------------------------------------------------

class FakeResult:
    def __init__(self, value=None, values=None):
        self.value = value
        self.values = values if values is not None else ([] if value is None else [value])

    def scalar_one_or_none(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return self.values


class FakeAsyncSession:
    def __init__(self, execute_handlers=None):
        self.execute_handlers = execute_handlers or []
        self.execute_count = 0
        self.added = []
        self.committed = False
        self._next_ids = {
            AssistantSession: 100,
            AssistantMessage: 200,
        }

    async def execute(self, statement):
        if self.execute_count < len(self.execute_handlers):
            handler = self.execute_handlers[self.execute_count]
            self.execute_count += 1
            return handler(self)
        # Default handler: empty list
        return FakeResult(values=[])

    def add(self, obj):
        self._assign_id(obj)
        self.added.append(obj)

    async def flush(self):
        for obj in self.added:
            self._assign_id(obj)

    async def commit(self):
        self.committed = True

    def _assign_id(self, obj):
        model = type(obj)
        if model in self._next_ids and getattr(obj, "id", None) is None:
            obj.id = self._next_ids[model]
            self._next_ids[model] += 1


def make_client(db):
    app = FastAPI()
    app.include_router(ai_router, prefix="/api/v1")

    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def make_user_with_farm() -> User:
    user = User(id=1, email="farmer@example.com", hashed_password="hashed", full_name="Farmer")
    farm = Farm(
        id=10,
        user_id=1,
        farm_identifier="F001",
        name="Test Farm",
        country="Lebanon",
        region="Bekaa",
        district="Zahle",
        default_soil={"type": "LOAMY", "state": "MOIST"},
    )
    plot = Plot(
        id=20,
        farm_id=10,
        external_plot_id="P01",
        plot_identifier="P01",
        status="active",
        soil_details={"useDefault": True},
        crop_details={
            "type": "maize",
            "variety": "Hybrid_A",
            "plantingDate": "2026-03-01",
            "irrigation": {"method": "drip", "lastIrrigationDate": "2026-04-10"},
            "fertilization": {"nitrogenLevel": "medium"},
        },
        plot_metadata={"ai": {"growth": {"stage": "V6"}}},
    )
    farm.plots = [plot]
    user.farms = [farm]
    return user


# ---------------------------------------------------------------------------
# Unit tests: Provider logic & fallbacks
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_deterministic_provider_returns_none():
    """If LLM_PROVIDER is deterministic, generate_farm_response should skip LLM and return None."""
    with patch.object(settings, "LLM_PROVIDER", "deterministic"):
        res = await generate_farm_response("system", [], "user", {})
        assert res is None


@pytest.mark.asyncio
async def test_mock_provider_returns_none():
    """If LLM_PROVIDER is mock (alias), it should also skip LLM and return None."""
    with patch.object(settings, "LLM_PROVIDER", "mock"):
        res = await generate_farm_response("system", [], "user", {})
        assert res is None


@pytest.mark.asyncio
async def test_unsupported_provider_falls_back():
    """If LLM_PROVIDER is set to an unsupported string, it should return None."""
    with patch.object(settings, "LLM_PROVIDER", "invalid_provider"):
        res = await generate_farm_response("system", [], "user", {})
        assert res is None


@pytest.mark.asyncio
async def test_gemini_provider_disabled_falls_back():
    """
    Gemini support is commented out in llm_provider.py (kept for later restoration).
    Selecting it via LLM_PROVIDER must still gracefully fall back to deterministic,
    never raise — there's no client left to mock, since none of the Gemini code runs.
    """
    with patch.object(settings, "LLM_PROVIDER", "gemini"):
        res = await generate_farm_response("system", [], "user", {})
        assert res is None


@pytest.mark.asyncio
async def test_missing_groq_key_falls_back():
    """If Groq is selected but the API key is missing, it should log a warning and return None (no crash)."""
    with patch.object(settings, "LLM_PROVIDER", "groq"), \
         patch.object(settings, "GROQ_API_KEY", None):
        res = await generate_farm_response("system", [], "user", {})
        assert res is None


@pytest.mark.asyncio
async def test_groq_api_call_failure_falls_back():
    """If the Groq API call fails or raises an exception, it should return None and not raise to the caller."""
    with patch.object(settings, "LLM_PROVIDER", "groq"), \
         patch.object(settings, "GROQ_API_KEY", "fake_key"):
        with patch("app.services.llm_provider.AsyncOpenAI") as mock_openai_cls:
            mock_client = AsyncMock()
            mock_client.chat.completions.create.side_effect = RuntimeError("API down")
            mock_openai_cls.return_value = mock_client
            res = await generate_farm_response("system", [], "user", {})
            assert res is None


@pytest.mark.asyncio
async def test_groq_success_returns_result_and_logs(caplog):
    """A successful Groq call returns an LLMProviderResult and logs the structured per-call line."""
    caplog.set_level(logging.INFO)
    with patch.object(settings, "LLM_PROVIDER", "groq"), \
         patch.object(settings, "GROQ_API_KEY", "fake_key"):
        with patch("app.services.llm_provider.AsyncOpenAI") as mock_openai_cls:
            mock_message = MagicMock()
            mock_message.content = "Real Groq answer"
            mock_choice = MagicMock()
            mock_choice.message = mock_message
            mock_response = MagicMock()
            mock_response.choices = [mock_choice]

            mock_client = AsyncMock()
            mock_client.chat.completions.create.return_value = mock_response
            mock_openai_cls.return_value = mock_client

            res = await generate_farm_response("system", [], "user", {}, intent="farm_status")

    assert res is not None
    assert res.answer == "Real Groq answer"
    assert res.provider == "groq"
    assert "Selected provider: groq" in caplog.text
    assert "Groq provider path reached" in caplog.text
    assert "status=success" in caplog.text
    assert "intent=farm_status" in caplog.text


# ---------------------------------------------------------------------------
# Unit tests: Grounding & tool registry
# ---------------------------------------------------------------------------

def test_tool_registry_exposes_image_diagnosis():
    """Verify tool registry exposes 'image_diagnosis' as available, and other tools as coming in Phase 4."""
    specs = get_tool_spec_for_llm()
    assert any(s["name"] == "image_diagnosis" and s["status"] == "available" for s in specs)
    assert any(s["name"] == "weather_lookup" and s["status"] == "coming in Phase 4" for s in specs)


def test_system_prompt_grounding_inclusion():
    """Verify build_system_prompt serializes and includes the farm context and tool specifications."""
    context = {
        "farms": [
            {
                "farm_identifier": "F001",
                "name": "Lebanon Hills",
                "location": {"country": "Lebanon"},
                "plots": [
                    {
                        "plot_identifier": "P01",
                        "crop_details": {"type": "maize"},
                    }
                ]
            }
        ]
    }
    prompt = build_system_prompt(context, get_tool_spec_for_llm(), language="ar")
    # Verify grounding instructions
    assert "STRICT GROUNDING RULES" in prompt
    # Verify crop/farm present in serialized JSON
    assert "Lebanon Hills" in prompt
    assert "maize" in prompt
    assert "image_diagnosis" in prompt
    assert "ar" in prompt


# ---------------------------------------------------------------------------
# Endpoint & History Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_assistant_chat_history_limit_and_order():
    """
    Ensure the chat endpoint fetches up to LLM_HISTORY_LIMIT messages from the DB
    and sorts them chronologically ascending for the LLM client call.
    """
    user = make_user_with_farm()
    
    # Create 12 historical messages
    history = []
    for i in range(12):
        role = AssistantMessageRole.USER if i % 2 == 0 else AssistantMessageRole.ASSISTANT
        msg = AssistantMessage(
            id=1000 + i,
            session_id=50,
            role=role,
            content=f"Message {i}",
        )
        history.append(msg)

    # Handlers for DB queries:
    # 1. Fetch user (scalar)
    # 2. Check existing sessions (scalar_one_or_none) - empty is fine
    # 3. Fetch session with ID 50 (scalar_one_or_none)
    # 4. Fetch history messages (ordered by ID desc, limit 10)
    existing_session = AssistantSession(id=50, user_id=1, title="Test Session")
    
    # Mocking the execution result for the history query
    # The history query selects messages order_by id DESC limit 10, so we return the last 10 elements in DESC order.
    last_10_desc = list(reversed(history[-10:]))
    
    db = FakeAsyncSession(
        execute_handlers=[
            lambda s: FakeResult(user),               # 1. build_farm_context -> User
            lambda s: FakeResult(values=[]),          # 2. build_farm_context -> diagnosis summaries
            lambda s: FakeResult(existing_session),   # 3. _get_or_create_session -> existing session
            lambda s: FakeResult(values=last_10_desc) # 4. handle_assistant_chat_request -> history messages
        ]
    )

    # We will mock generate_farm_response to inspect the conversation_history passed to it
    with patch("app.services.llm_provider.generate_farm_response") as mock_generate:
        mock_generate.return_value = None  # Fall back to deterministic
        
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat",
                json={"user_id": 1, "session_id": 50, "message": "Latest query"},
            )
            
        assert response.status_code == 200
        
        # Verify generate_farm_response was called with the last 10 messages, chronologically ascending
        mock_generate.assert_called_once()
        call_kwargs = mock_generate.call_args[1]
        history_passed = call_kwargs["conversation_history"]
        
        # Limit checked: 10 messages
        assert len(history_passed) == 10
        # Order checked: chronological ascending (Message 2 to Message 11)
        assert history_passed[0]["content"] == "Message 2"
        assert history_passed[-1]["content"] == "Message 11"


def test_ai_chat_endpoint_with_active_llm():
    """
    Verify /api/v1/ai/chat works with an active Groq provider.
    The response should return the LLM answer and persist both messages.
    """
    user = make_user_with_farm()
    db = FakeAsyncSession(
        execute_handlers=[
            lambda s: FakeResult(user),
            lambda s: FakeResult(values=[]),
            lambda s: FakeResult(values=[]),
        ]
    )

    mock_message = MagicMock()
    mock_message.content = "Hello farmer! I see you have maize in plot P01."
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    # Use patched settings
    with patch.object(settings, "LLM_PROVIDER", "groq"), \
         patch.object(settings, "GROQ_API_KEY", "test-api-key"), \
         patch("app.services.llm_provider.AsyncOpenAI") as mock_openai_cls:

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_cls.return_value = mock_client

        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat",
                json={"user_id": 1, "message": "Give me a quick greeting about my farm.", "language": "en"},
            )
            
        assert response.status_code == 200
        payload = response.json()
        assert "Hello farmer!" in payload["answer"]
        assert payload["requires_image"] is False
        assert payload["suggested_actions"] == ["ask_advisor"]

        # Ensure user and assistant messages were added to DB
        assistant_msgs = [obj for obj in db.added if isinstance(obj, AssistantMessage)]
        assert len(assistant_msgs) == 2
        user_msg = next(m for m in assistant_msgs if m.role == AssistantMessageRole.USER)
        reply_msg = next(m for m in assistant_msgs if m.role == AssistantMessageRole.ASSISTANT)
        assert user_msg.content == "Give me a quick greeting about my farm."
        assert reply_msg.content == "Hello farmer! I see you have maize in plot P01."


def test_ai_chat_image_endpoint_with_active_llm():
    """
    Verify /api/v1/ai/chat/image runs the diagnosis tool, then passes the tool
    results to Groq and returns Groq's natural response.
    """
    user = make_user_with_farm()
    db = FakeAsyncSession(
        execute_handlers=[
            lambda s: FakeResult(user),
            lambda s: FakeResult(values=[]),
            lambda s: FakeResult(values=[]),
        ]
    )

    fake_image = io.BytesIO(b"fake_image_content")

    mock_message = MagicMock()
    mock_message.content = "It looks like your maize has Northern Leaf Blight (87% confidence)."
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    # Patch diagnosis result
    mock_diagnosis = {
        "status": "success",
        "label": "Northern_Leaf_Blight",
        "confidence": 0.87,
        "type": "symptom",
        "mocked": True,
    }

    with patch.object(settings, "LLM_PROVIDER", "groq"), \
         patch.object(settings, "GROQ_API_KEY", "test-api-key"), \
         patch("app.services.assistant_tools.try_run_diagnosis", return_value=mock_diagnosis), \
         patch("app.services.llm_provider.AsyncOpenAI") as mock_openai_cls:

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_cls.return_value = mock_client

        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/image",
                data={
                    "user_id": "1",
                    "message": "Check my plant leaf image please.",
                    "diagnosis_type": "symptom",
                },
                files={"image": ("leaf.jpg", fake_image, "image/jpeg")},
            )

        assert response.status_code == 200
        payload = response.json()
        assert "Northern Leaf Blight" in payload["answer"]
        assert payload["requires_image"] is False
        assert "view_plot_records" in payload["suggested_actions"]

        # Ensure the assistant reply persisted stores tool_calls_json
        assistant_msgs = [obj for obj in db.added if isinstance(obj, AssistantMessage)]
        reply_msg = next(m for m in assistant_msgs if m.role == AssistantMessageRole.ASSISTANT)
        assert len(reply_msg.tool_calls_json) == 1
        assert reply_msg.tool_calls_json[0]["tool_name"] == "image_diagnosis"
        assert reply_msg.tool_calls_json[0]["output"]["label"] == "Northern_Leaf_Blight"



def test_old_farm_chat_endpoint_still_works():
    """Verify POST /api/v1/ai/farm-chat endpoint route is still valid and not removed."""
    from app.api.v1.ai import router
    route_paths = [r.path for r in router.routes]
    assert "/ai/farm-chat" in route_paths
