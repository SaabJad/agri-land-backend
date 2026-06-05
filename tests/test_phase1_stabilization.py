from __future__ import annotations

import pytest
from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient
from datetime import datetime, timezone

from app.api.v1 import farms as farms_router
from app.api.v1 import unity_farms, users
from app.core.config import Settings
from app.core.database import get_db
from app.models import Farm, Plot, User
from app.schemas import FarmCreate
from app.schemas.unity import FarmCreateRequest
from app.services.farm_identifier_service import ensure_farm_identifier, generated_farm_identifier


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def mark_persisted(obj):
    if obj is None:
        return obj
    if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
        obj.created_at = NOW
    if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
        obj.updated_at = None
    for relation_name in ("farms", "plots"):
        relation = getattr(obj, relation_name, None)
        if relation:
            for child in relation:
                mark_persisted(child)
    return obj


class FakeResult:
    def __init__(self, value=None, values=None):
        self.value = mark_persisted(value)
        raw_values = values if values is not None else ([] if value is None else [value])
        self.values = [mark_persisted(item) for item in raw_values]

    def scalar_one_or_none(self):
        return self.value

    def scalar_one(self):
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
        self._next_ids = {
            User: 1,
            Farm: 10,
            Plot: 20,
        }

    async def execute(self, statement):
        handler = self.execute_handlers[self.execute_count]
        self.execute_count += 1
        return handler(self)

    def add(self, obj):
        self._assign_id(obj)
        self.added.append(obj)

    async def flush(self):
        for obj in self.added:
            self._assign_id(obj)

    async def commit(self):
        return None

    async def refresh(self, obj):
        return None

    def _assign_id(self, obj):
        model = type(obj)
        if model in self._next_ids and getattr(obj, "id", None) is None:
            obj.id = self._next_ids[model]
            self._next_ids[model] += 1


def make_test_client(router, db):
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_debug_parsing_accepts_legacy_release_value():
    settings = Settings(
        DEBUG="release",
        POSTGRES_USER="test",
        POSTGRES_PASSWORD="test",
        POSTGRES_DB="test",
        SECRET_KEY="test",
    )

    assert settings.DEBUG is False


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("true", True),
        ("false", False),
        ("1", True),
        ("0", False),
        ("yes", True),
        ("no", False),
        ("debug", True),
        ("release", False),
    ],
)
def test_debug_parsing_supported_values(raw_value, expected):
    settings = Settings(
        DEBUG=raw_value,
        POSTGRES_USER="test",
        POSTGRES_PASSWORD="test",
        POSTGRES_DB="test",
        SECRET_KEY="test",
    )

    assert settings.DEBUG is expected


def test_generated_farm_identifier_uses_stable_id_format():
    assert generated_farm_identifier(42) == "FARM-42"


def test_ensure_farm_identifier_preserves_client_value():
    farm = Farm(id=1, farm_identifier=" F001 ", user_id=1, name="Demo")

    ensure_farm_identifier(farm)

    assert farm.farm_identifier == "F001"


@pytest.mark.asyncio
async def test_generic_farm_creation_generates_identifier_when_missing():
    user = User(id=1, email="farmer@example.com", hashed_password="hashed")
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(user),
            lambda session: FakeResult(session.added[-1]),
        ]
    )

    response = await farms_router.create_farm(
        farm_data=FarmCreate(user_id=1, name="Generic Farm"),
        db=db,
    )

    assert response.farm_identifier == "FARM-10"
    assert response.id == 10


def test_user_creation_response_validation():
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(None),
            lambda session: FakeResult(session.added[-1]),
        ]
    )

    with make_test_client(users.router, db) as client:
        response = client.post(
            "/api/v1/users/",
            json={
                "email": "new@example.com",
                "password": "password123",
                "full_name": "New Farmer",
            },
        )

    assert response.status_code == 201
    payload = response.json()
    assert payload["email"] == "new@example.com"
    assert "hashed_password" not in payload


def test_user_retrieval_with_farm_identifier_response_validation():
    farm = Farm(
        id=10,
        user_id=1,
        farm_identifier="FARM-10",
        name="Demo Farm",
    )
    user = User(
        id=1,
        email="farmer@example.com",
        hashed_password="hashed",
        full_name="Farmer",
        is_active=True,
        is_superuser=False,
        accessibility_settings={},
    )
    user.farms = [farm]
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user)])

    with make_test_client(users.router, db) as client:
        response = client.get("/api/v1/users/1")

    assert response.status_code == 200
    assert response.json()["farms"][0]["farmId"] == "FARM-10"


def test_user_farm_listing_tolerates_old_null_identifier_rows():
    old_farm = Farm(
        id=10,
        user_id=1,
        farm_identifier=None,
        name="Old Farm",
    )
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(values=[old_farm])])

    with make_test_client(farms_router.router, db) as client:
        response = client.get("/api/v1/farms/")

    assert response.status_code == 200
    assert response.json()[0]["farmId"] is None


def test_farm_retrieval_with_identifier_response_validation():
    farm = Farm(
        id=10,
        user_id=1,
        farm_identifier="FARM-10",
        name="Demo Farm",
    )
    farm.plots = []
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(farm)])

    with make_test_client(farms_router.router, db) as client:
        response = client.get("/api/v1/farms/10")

    assert response.status_code == 200
    assert response.json()["farmId"] == "FARM-10"


@pytest.mark.asyncio
async def test_unity_farm_creation_preserves_client_farm_identifier():
    user = User(id=1, email="farmer@example.com", hashed_password="hashed")
    request_data = FarmCreateRequest.model_validate(
        {
            "farm": {
                "farmId": "F001",
                "name": "Unity Farm",
                "dimensions": {"width": 300, "length": 220, "unit": "meters"},
                "defaultSoil": {"type": "LOAMY", "state": "MOIST"},
            },
            "plots": [
                {
                    "plotId": "P01",
                    "position": {"x": 20, "y": 0, "z": 20},
                    "dimensions": {"width": 90, "length": 70, "unit": "meters"},
                    "soil": {"useDefault": True},
                    "status": "active",
                    "crop": {
                        "type": "maize",
                        "variety": "Hybrid_A",
                        "plantingDate": "2026-03-01",
                    },
                }
            ],
        }
    )
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user)])

    response = await unity_farms.create_unity_farm(
        request_data=request_data,
        user_id=1,
        background_tasks=BackgroundTasks(),
        db=db,
    )

    created_farm = next(obj for obj in db.added if isinstance(obj, Farm))
    assert created_farm.farm_identifier == "F001"
    assert response["farm_identifier"] == "F001"
    assert response["plots"][0]["plot_identifier"] == "P01"
