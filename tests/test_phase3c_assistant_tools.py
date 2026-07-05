"""
tests/test_phase3c_assistant_tools.py

Phase 3C tests — assistant tool orchestration for image diagnosis.

All tests are fully offline (FakeAsyncSession, patched ML) and do NOT
require a running database or ML model.

Coverage:
  1. Plant problem without image → requires_image=True, no tool call
  2. Multipart image chat → diagnosis tool is invoked (mocked ML)
  3. tool_calls_json stores label + confidence from diagnosis result
  4. Assistant reply text references prediction and confidence
  5. POST /api/v1/ai/chat/image endpoint returns 200
  6. POST /plots/{id}/diagnosis (existing) still works — smoke test
  7. POST /api/v1/ai/farm-chat still works — smoke test
"""
from __future__ import annotations

import io
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.ai import router as ai_router
from app.core.database import get_db
from app.models import AssistantMessage, AssistantSession, Farm, Plot, User
from app.services.assistant_tools import ToolResult, run_image_diagnosis_tool


# ---------------------------------------------------------------------------
# Shared fake DB helpers (same pattern as test_assistant_chat.py)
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


def empty_diagnosis_result(session):
    return FakeResult(values=[])


# ---------------------------------------------------------------------------
# Deterministic fake ML result (returned when ML is "mocked")
# ---------------------------------------------------------------------------

FAKE_ML_OUTPUT = {
    "status": "success",
    "label": "Northern_Leaf_Blight",
    "confidence": 0.87,
    "type": "symptom",
    "top3": [],
    "detection": {},
    "message": "[MOCK - ML unavailable]",
    "mocked": True,
}


def _fake_try_run_diagnosis(image_bytes, filename, diagnosis_type, plot_id):
    return FAKE_ML_OUTPUT


# ---------------------------------------------------------------------------
# Test 1 — plant problem without image → requires_image=True
# ---------------------------------------------------------------------------

def test_plant_problem_no_image_requires_image():
    """
    When a farmer describes a plant problem in text only, the assistant should
    set requires_image=True and suggest uploading an image.
    No diagnosis tool should run.
    """
    user = make_user_with_farm()
    db = FakeAsyncSession(
        execute_handlers=[lambda s: FakeResult(user), empty_diagnosis_result]
    )

    with make_client(db) as client:
        response = client.post(
            "/api/v1/ai/chat",
            json={"user_id": 1, "message": "My maize leaves have yellow spots and disease"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["requires_image"] is True
    assert "upload_diagnosis_image" in payload["suggested_actions"]
    assert payload["intent"] == "plant_problem"

    # No tool calls should be stored (no image provided)
    assistant_msgs = [
        obj for obj in db.added
        if isinstance(obj, AssistantMessage) and obj.role.value == "assistant"
    ]
    assert len(assistant_msgs) == 1
    assert assistant_msgs[0].tool_calls_json == []


# ---------------------------------------------------------------------------
# Test 2 — multipart image chat invokes the diagnosis tool
# ---------------------------------------------------------------------------

def test_plant_problem_with_image_calls_diagnosis_tool():
    """
    POST /api/v1/ai/chat/image with a plant-problem message and a fake image
    should invoke the diagnosis tool and return requires_image=False.
    """
    user = make_user_with_farm()
    db = FakeAsyncSession(
        execute_handlers=[lambda s: FakeResult(user), empty_diagnosis_result]
    )

    fake_image = io.BytesIO(b"fakeimagebytes")
    fake_image.name = "leaf.jpg"

    with patch(
        "app.services.assistant_tools.try_run_diagnosis",
        side_effect=_fake_try_run_diagnosis,
    ):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/image",
                data={
                    "user_id": "1",
                    "message": "My maize has yellow spots and disease on the leaves",
                    "diagnosis_type": "symptom",
                },
                files={"image": ("leaf.jpg", fake_image, "image/jpeg")},
            )

    assert response.status_code == 200
    payload = response.json()
    # Tool ran → no longer waiting for image
    assert payload["requires_image"] is False
    assert payload["intent"] in {"plant_problem", "image_diagnosis_request"}


# ---------------------------------------------------------------------------
# Test 3 — tool_calls_json stores the diagnosis label and confidence
# ---------------------------------------------------------------------------

def test_diagnosis_result_saved_in_tool_calls_json():
    """
    The AssistantMessage persisted for the assistant's reply must have
    tool_calls_json populated with the diagnosis tool output.
    """
    user = make_user_with_farm()
    db = FakeAsyncSession(
        execute_handlers=[lambda s: FakeResult(user), empty_diagnosis_result]
    )

    fake_image = io.BytesIO(b"fakeimagebytes")

    with patch(
        "app.services.assistant_tools.try_run_diagnosis",
        side_effect=_fake_try_run_diagnosis,
    ):
        with make_client(db) as client:
            client.post(
                "/api/v1/ai/chat/image",
                data={
                    "user_id": "1",
                    "message": "My maize leaves have disease and yellow spots",
                    "diagnosis_type": "symptom",
                },
                files={"image": ("leaf.jpg", fake_image, "image/jpeg")},
            )

    assistant_msgs = [
        obj for obj in db.added
        if isinstance(obj, AssistantMessage) and obj.role.value == "assistant"
    ]
    assert len(assistant_msgs) == 1
    tool_calls = assistant_msgs[0].tool_calls_json
    assert isinstance(tool_calls, list)
    assert len(tool_calls) == 1

    tool_call = tool_calls[0]
    assert tool_call["tool_name"] == "image_diagnosis"
    assert tool_call["success"] is True
    assert tool_call["output"]["label"] == "Northern_Leaf_Blight"
    assert tool_call["output"]["confidence"] == 0.87


# ---------------------------------------------------------------------------
# Test 4 — assistant reply mentions the prediction and confidence
# ---------------------------------------------------------------------------

def test_assistant_answer_references_prediction_and_confidence():
    """
    The assistant's natural-language reply must mention the detected label and
    a confidence percentage drawn from the real tool output.
    """
    user = make_user_with_farm()
    db = FakeAsyncSession(
        execute_handlers=[lambda s: FakeResult(user), empty_diagnosis_result]
    )

    fake_image = io.BytesIO(b"fakeimagebytes")

    with patch(
        "app.services.assistant_tools.try_run_diagnosis",
        side_effect=_fake_try_run_diagnosis,
    ):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/image",
                data={
                    "user_id": "1",
                    "message": "My leaves have disease spots problem",
                    "diagnosis_type": "symptom",
                },
                files={"image": ("leaf.jpg", fake_image, "image/jpeg")},
            )

    payload = response.json()
    answer = payload["answer"]
    # label humanization converts Northern_Leaf_Blight → Northern Leaf Blight
    assert "Northern Leaf Blight" in answer
    # 87% confidence should appear in some form
    assert "87%" in answer


# ---------------------------------------------------------------------------
# Test 5 — POST /chat/image returns 200 end-to-end smoke test
# ---------------------------------------------------------------------------

def test_image_endpoint_returns_200():
    """
    End-to-end smoke: the /chat/image endpoint should return HTTP 200 with a
    valid AssistantChatResponse schema.
    """
    user = make_user_with_farm()
    db = FakeAsyncSession(
        execute_handlers=[lambda s: FakeResult(user), empty_diagnosis_result]
    )

    fake_image = io.BytesIO(b"fakeimagebytes")

    with patch(
        "app.services.assistant_tools.try_run_diagnosis",
        side_effect=_fake_try_run_diagnosis,
    ):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/image",
                data={
                    "user_id": "1",
                    "message": "Is there disease on my plant leaves?",
                },
                files={"image": ("plant.jpg", fake_image, "image/jpeg")},
            )

    assert response.status_code == 200
    payload = response.json()
    # Validate required response keys
    assert "session_id" in payload
    assert "message_id" in payload
    assert "answer" in payload
    assert "intent" in payload
    assert "context_used" in payload
    assert isinstance(payload["requires_image"], bool)


# ---------------------------------------------------------------------------
# Test 6 — old diagnosis endpoints still work (smoke)
# ---------------------------------------------------------------------------

def test_old_diagnosis_endpoint_still_imports():
    """
    Verify the diagnosis router can still be imported and its routes are
    accessible — guards against regressions from the _try_run_diagnosis
    refactor.
    """
    from app.api.v1.diagnosis import router as diagnosis_router

    route_paths = [r.path for r in diagnosis_router.routes]
    assert any("diagnosis" in p for p in route_paths), (
        f"Expected at least one diagnosis route, got: {route_paths}"
    )


# ---------------------------------------------------------------------------
# Test 7 — /ai/farm-chat still works (smoke)
# ---------------------------------------------------------------------------

def test_farm_chat_still_accessible():
    """
    Verify the /farm-chat route is still registered on the AI router — guards
    against accidental removal.
    """
    from app.api.v1.ai import router

    route_paths = [r.path for r in router.routes]
    assert "/ai/farm-chat" in route_paths, (
        f"Expected /ai/farm-chat in router routes, got: {route_paths}"
    )
    assert "/ai/chat" in route_paths
    assert "/ai/chat/image" in route_paths


# ---------------------------------------------------------------------------
# Unit tests for ToolResult dataclass
# ---------------------------------------------------------------------------

def test_tool_result_to_dict():
    result = ToolResult(
        tool_name="image_diagnosis",
        success=True,
        output={"label": "Common_Rust", "confidence": 0.92},
        error=None,
    )
    d = result.to_dict()
    assert d["tool_name"] == "image_diagnosis"
    assert d["success"] is True
    assert d["output"]["label"] == "Common_Rust"
    assert d["error"] is None


def test_run_image_diagnosis_tool_with_mock_ml():
    """
    run_image_diagnosis_tool should succeed even when the real ML pipeline is
    absent (falls back to mock).
    """
    with patch(
        "app.services.assistant_tools.try_run_diagnosis",
        side_effect=_fake_try_run_diagnosis,
    ):
        result = run_image_diagnosis_tool(
            image_bytes=b"fakebytes",
            filename="test.jpg",
            diagnosis_type="symptom",
            plot_id="P01",
        )

    assert isinstance(result, ToolResult)
    assert result.tool_name == "image_diagnosis"
    assert result.success is True
    assert result.output["label"] == "Northern_Leaf_Blight"
    assert result.output["confidence"] == 0.87
    assert result.error is None
