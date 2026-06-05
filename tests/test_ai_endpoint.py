from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.ai import router as ai_router
from app.core.database import get_db


def test_farm_chat_endpoint_returns_payload(monkeypatch):
    app = FastAPI()
    app.include_router(ai_router, prefix="/api/v1")

    async def override_get_db():
        yield object()

    async def fake_handle_farm_chat_request(db, request):
        return {
            "answer": "Mock grounded answer",
            "used_context_scope": {
                "user_id": request.user_id,
                "farm_id": request.farm_id,
                "plot_id": request.plot_id,
                "diagnosis_session_id": request.diagnosis_session_id,
                "route": "farm",
            },
            "missing_fields": [],
            "sources": ["farms[0].plots[0].plot_metadata.ai.weather.humidity"],
            "available_fields": ["farms[0].plots[0].plot_metadata.ai.weather.humidity"],
            "general_advice": False,
            "assistant_mode": "farm",
            "conversation_id": request.conversation_id,
            "metadata": {"mocked": True},
        }

    monkeypatch.setattr("app.api.v1.ai.handle_farm_chat_request", fake_handle_farm_chat_request)
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/ai/farm-chat",
            json={
                "user_id": 1,
                "farm_id": 10,
                "plot_id": 20,
                "message": "What is the humidity for this plot?",
                "language": "en",
                "conversation_id": "conv-1",
            },
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "Mock grounded answer"
    assert payload["used_context_scope"]["route"] == "farm"
    assert payload["conversation_id"] == "conv-1"
