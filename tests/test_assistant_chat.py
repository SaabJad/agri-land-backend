from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.ai import router as ai_router
from app.core.database import get_db
from app.models import AssistantMessage, AssistantSession, Farm, Plot, User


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
        name="Farah Farm",
        country="Lebanon",
        region="Bekaa",
        district="Zahle",
        default_soil={"type": "LOAMY", "state": "MOIST"},
    )
    plot_one = Plot(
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
    plot_two = Plot(
        id=21,
        farm_id=10,
        external_plot_id="P02",
        plot_identifier="P02",
        status="active",
        soil_details={"useDefault": False, "type": "CLAY", "state": "DRY"},
        crop_details={"type": "tomato", "plantingDate": "2026-03-05"},
        plot_metadata={},
    )
    farm.plots = [plot_one, plot_two]
    user.farms = [farm]
    return user


def make_user_without_farms() -> User:
    user = User(id=1, email="farmer@example.com", hashed_password="hashed")
    user.farms = []
    return user


def empty_diagnosis_result(session):
    return FakeResult(values=[])


def test_ai_chat_creates_new_assistant_session_and_persists_messages():
    user = make_user_with_farm()
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user), empty_diagnosis_result])

    with make_client(db) as client:
        response = client.post(
            "/api/v1/ai/chat",
            json={"user_id": 1, "message": "What crops do I have?", "language": "en"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["session_id"] == 100
    assert payload["message_id"] == 201
    assert payload["context_used"]["farms_count"] == 1
    assert "maize in plot P01" in payload["answer"]
    assert "tomato in plot P02" in payload["answer"]
    assert len([obj for obj in db.added if isinstance(obj, AssistantMessage)]) == 2
    user_message = next(obj for obj in db.added if isinstance(obj, AssistantMessage) and obj.content == "What crops do I have?")
    assert user_message.context_snapshot_json["summary"]["plots_count"] == 2
    assert db.committed is True


def test_ai_chat_continues_existing_session():
    user = make_user_with_farm()
    existing_session = AssistantSession(id=50, user_id=1, title="Existing")
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(user),
            empty_diagnosis_result,
            lambda session: FakeResult(existing_session),
        ]
    )

    with make_client(db) as client:
        response = client.post(
            "/api/v1/ai/chat",
            json={"user_id": 1, "session_id": 50, "message": "Tell me about P01", "language": "en"},
        )

    assert response.status_code == 200
    assert response.json()["session_id"] == 50
    assert not any(isinstance(obj, AssistantSession) for obj in db.added)
    assert len([obj for obj in db.added if isinstance(obj, AssistantMessage)]) == 2


def test_ai_chat_user_with_no_farms_guides_creation():
    user = make_user_without_farms()
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user)])

    with make_client(db) as client:
        response = client.post("/api/v1/ai/chat", json={"user_id": 1, "message": "How is my farm?"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["context_used"]["farms_count"] == 0
    assert "Create a farm" in payload["answer"]
    assert payload["suggested_actions"] == ["create_farm", "create_plot"]


def test_ai_chat_answers_about_specific_plot_from_context():
    user = make_user_with_farm()
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user), empty_diagnosis_result])

    with make_client(db) as client:
        response = client.post("/api/v1/ai/chat", json={"user_id": 1, "message": "What is happening in P01?"})

    assert response.status_code == 200
    payload = response.json()
    assert "Plot P01" in payload["answer"]
    assert "Crop: maize" in payload["answer"]
    assert "V6" in payload["answer"]


def test_ai_chat_plant_problem_requires_image():
    user = make_user_with_farm()
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user), empty_diagnosis_result])

    with make_client(db) as client:
        response = client.post(
            "/api/v1/ai/chat",
            json={"user_id": 1, "message": "My maize leaves have yellow spots"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["intent"] == "plant_problem"
    assert payload["requires_image"] is True
    assert payload["suggested_actions"] == ["upload_diagnosis_image"]


def test_ai_chat_unavailable_data_admits_missing_metadata():
    user = make_user_with_farm()
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user), empty_diagnosis_result])

    with make_client(db) as client:
        response = client.post("/api/v1/ai/chat", json={"user_id": 1, "message": "What is soil pH of P01?"})

    assert response.status_code == 200
    assert "I don't have soil pH data" in response.json()["answer"]


def test_ai_chat_context_snapshot_stored_on_assistant_message():
    user = make_user_with_farm()
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user), empty_diagnosis_result])

    with make_client(db) as client:
        response = client.post("/api/v1/ai/chat", json={"user_id": 1, "message": "Should I irrigate?"})

    assert response.status_code == 200
    assistant_message = [
        obj for obj in db.added if isinstance(obj, AssistantMessage) and obj.role.value == "assistant"
    ][0]
    assert assistant_message.context_snapshot_json["farms"][0]["plots"][0]["crop_details"]["irrigation"]["method"] == "drip"
    assert assistant_message.intent == "irrigation_advice"
