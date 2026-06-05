from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import unity_farms
from app.core.database import get_db
from app.models import Farm, Plot, User


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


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
        self._next_ids = {
            Farm: 10,
            Plot: 20,
        }

    async def execute(self, statement):
        handler = self.execute_handlers[self.execute_count]
        self.execute_count += 1
        return handler(self)

    def add(self, obj):
        self._assign_id(obj)
        obj.created_at = NOW
        self.added.append(obj)

    async def flush(self):
        for obj in self.added:
            self._assign_id(obj)
            obj.created_at = obj.created_at or NOW

    async def commit(self):
        return None

    def _assign_id(self, obj):
        model = type(obj)
        if model in self._next_ids and getattr(obj, "id", None) is None:
            obj.id = self._next_ids[model]
            self._next_ids[model] += 1


def make_client(db):
    app = FastAPI()
    app.include_router(unity_farms.router, prefix="/api/v1")

    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def make_plot(
    *,
    plot_id: str,
    soil: dict,
    unit: str | None = "meters",
    metadata: dict | None = None,
) -> Plot:
    return Plot(
        id=int(plot_id.removeprefix("P") or "1"),
        farm_id=10,
        plot_identifier=plot_id,
        external_plot_id=plot_id,
        position_x=20,
        position_y=0,
        position_z=30,
        width=90,
        length=70,
        dimension_unit=unit,
        soil_details=soil,
        status="active",
        crop_details={
            "type": "maize",
            "variety": "Hybrid_A",
            "plantingDate": "2026-03-01",
            "spacing": {"rowSpacingCm": 75, "plantSpacingCm": 20},
            "irrigation": {"method": "drip", "lastIrrigationDate": "2026-04-10"},
            "fertilization": {"nitrogenLevel": "medium"},
        },
        plot_metadata=metadata or {},
    )


def make_farm(plots=None) -> Farm:
    farm = Farm(
        id=10,
        user_id=1,
        farm_identifier="F001",
        name="Farah Farm",
        country="Lebanon",
        region="Bekaa",
        district="Zahle",
        location_lat=33.85,
        location_lng=35.9,
        width=500,
        length=300,
        dimension_unit="meters",
        default_soil={"type": "LOAMY", "state": "MOIST"},
        raw_input_json={"farm": {"farmId": "F001"}},
    )
    farm.plots = plots or []
    return farm


def test_unity_get_layout_payload_one_plot_default_soil():
    farm = make_farm([make_plot(plot_id="P01", soil={"useDefault": True})])
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(farm)])

    with make_client(db) as client:
        response = client.get("/api/v1/unity/farms/10")

    assert response.status_code == 200
    payload = response.json()
    assert payload["farm"]["farmId"] == "F001"
    assert payload["farm"]["location"]["country"] == "Lebanon"
    assert payload["farm"]["dimensions"] == {"width": 500, "length": 300, "unit": "meters"}
    assert payload["farm"]["defaultSoil"] == {"type": "LOAMY", "state": "MOIST"}
    assert payload["plots"][0]["plotId"] == "P01"
    assert payload["plots"][0]["soil"] == {"useDefault": True}
    assert "computed" not in payload


def test_unity_get_layout_payload_multi_plot_soil_override():
    farm = make_farm(
        [
            make_plot(plot_id="P01", soil={"useDefault": True}),
            make_plot(plot_id="P02", soil={"useDefault": False, "type": "CLAY", "state": "DRY"}),
        ]
    )
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(farm)])

    with make_client(db) as client:
        response = client.get("/api/v1/unity/farms/10")

    assert response.status_code == 200
    plots = response.json()["plots"]
    assert [plot["plotId"] for plot in plots] == ["P01", "P02"]
    assert plots[1]["soil"] == {"useDefault": False, "type": "CLAY", "state": "DRY"}


def test_unity_get_layout_uses_plot_dimension_unit_fallback():
    farm = make_farm([make_plot(plot_id="P01", soil={"useDefault": True}, unit=None)])
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(farm)])

    with make_client(db) as client:
        response = client.get("/api/v1/unity/farms/10")

    assert response.status_code == 200
    assert response.json()["plots"][0]["dimensions"]["unit"] == "meters"


def test_unity_get_layout_missing_farm_returns_404():
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(None)])

    with make_client(db) as client:
        response = client.get("/api/v1/unity/farms/999")

    assert response.status_code == 404


def test_unity_get_layout_empty_plots_array():
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(make_farm())])

    with make_client(db) as client:
        response = client.get("/api/v1/unity/farms/10")

    assert response.status_code == 200
    assert response.json()["plots"] == []


def test_unity_get_computed_endpoint_shape_with_real_and_empty_data():
    farm = make_farm(
        [
            make_plot(
                plot_id="P01",
                soil={"useDefault": True},
                metadata={
                    "ai": {
                        "growth": {"stage": "V6", "confidence": 0.84},
                        "weather": {"humidity": 63},
                        "agronomy": {"gdd": 12.5},
                    }
                },
            ),
            make_plot(plot_id="P02", soil={"useDefault": False, "type": "CLAY", "state": "DRY"}),
        ]
    )
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(farm)])

    with make_client(db) as client:
        response = client.get("/api/v1/unity/farms/10/computed")

    assert response.status_code == 200
    plots = response.json()["computed"]["plots"]
    assert plots[0] == {
        "plotId": "P01",
        "growth": {"stage": "V6", "confidence": 0.84},
        "weather": {"humidity": 63},
        "agronomy": {"gdd": 12.5},
    }
    assert plots[1] == {"plotId": "P02", "growth": {}, "weather": {}, "agronomy": {}}


def test_unity_get_full_endpoint_keeps_layout_and_computed_separate():
    farm = make_farm(
        [
            make_plot(
                plot_id="P01",
                soil={"useDefault": True},
                metadata={"ai": {"growth": {"stage": "V6"}}},
            )
        ]
    )
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(farm)])

    with make_client(db) as client:
        response = client.get("/api/v1/unity/farms/10/full")

    assert response.status_code == 200
    payload = response.json()
    assert payload["farm"]["farmId"] == "F001"
    assert payload["plots"][0]["plotId"] == "P01"
    assert payload["computed"]["plots"][0]["growth"] == {"stage": "V6"}


@pytest.mark.asyncio
async def test_existing_unity_post_still_preserves_raw_input(monkeypatch):
    async def fake_compute_plot_ai_data(plot_id: int):
        return None

    monkeypatch.setattr(unity_farms, "compute_plot_ai_data", fake_compute_plot_ai_data)
    user = User(id=1, email="farmer@example.com", hashed_password="hashed")
    db = FakeAsyncSession(execute_handlers=[lambda session: FakeResult(user)])

    with make_client(db) as client:
        response = client.post(
            "/api/v1/unity/farms/?user_id=1",
            json={
                "farm": {
                    "farmId": "F001",
                    "name": "Farah Farm",
                    "location": {
                        "country": "Lebanon",
                        "region": "Bekaa",
                        "district": "Zahle",
                        "latitude": 33.85,
                        "longitude": 35.9,
                    },
                    "dimensions": {"width": 500, "length": 300, "unit": "meters"},
                    "defaultSoil": {"type": "LOAMY", "state": "MOIST"},
                },
                "plots": [
                    {
                        "plotId": "P01",
                        "position": {"x": 0, "y": 0, "z": 0},
                        "dimensions": {"width": 50, "length": 50},
                        "soil": {"useDefault": True},
                        "status": "active",
                        "crop": {"type": "maize", "plantingDate": "2026-03-01"},
                    }
                ],
            },
        )

    assert response.status_code == 201
    created_farm = next(obj for obj in db.added if isinstance(obj, Farm))
    created_plot = next(obj for obj in db.added if isinstance(obj, Plot))
    assert created_farm.raw_input_json["farm"]["farmId"] == "F001"
    assert created_plot.external_plot_id == "P01"
    assert response.json()["farm_identifier"] == "F001"
