from __future__ import annotations

from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import farms as farms_router
from app.api.v1 import unity_farms
from app.core.database import get_db
from app.models import Farm, Plot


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
    def __init__(self, execute_handlers):
        self.execute_handlers = execute_handlers
        self.execute_count = 0
        self.deleted = []

    async def execute(self, statement):
        handler = self.execute_handlers[self.execute_count]
        self.execute_count += 1
        return handler(self)

    async def commit(self):
        return None

    async def refresh(self, obj):
        return None

    async def delete(self, obj):
        self.deleted.append(obj)
        farm = getattr(obj, "farm", None)
        if farm and obj in farm.plots:
            farm.plots.remove(obj)


def make_client(db):
    app = FastAPI()
    app.include_router(farms_router.router, prefix="/api/v1")
    app.include_router(unity_farms.router, prefix="/api/v1")

    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def make_farm_with_plot() -> tuple[Farm, Plot]:
    farm = Farm(
        id=10,
        user_id=1,
        farm_identifier="F001",
        name="Old Farm",
        country="Lebanon",
        region="Bekaa",
        district="Zahle",
        location_lat=33.85,
        location_lng=35.9,
        width=300,
        length=220,
        dimension_unit="meters",
        default_soil={"type": "LOAMY", "state": "MOIST"},
        raw_input_json={"farm": {"farmId": "F001"}, "plots": []},
        created_at=NOW,
    )
    plot = Plot(
        id=1,
        farm_id=10,
        plot_identifier="P01",
        external_plot_id="P01",
        position_x=20,
        position_y=0,
        position_z=20,
        width=90,
        length=70,
        dimension_unit="meters",
        soil_details={"useDefault": False, "type": "CLAY", "state": "DRY"},
        status="active",
        crop_details={
            "type": "maize",
            "variety": "Hybrid_A",
            "plantingDate": "2026-03-01",
            "spacing": {"rowSpacingCm": 75, "plantSpacingCm": 20},
            "irrigation": {"method": "drip", "lastIrrigationDate": "2026-04-10"},
            "fertilization": {"nitrogenLevel": "medium"},
        },
        plot_metadata={"ai": {"growth": {"stage": "V6"}}},
        created_at=NOW,
    )
    farm.plots = [plot]
    plot.farm = farm
    return farm, plot


def test_update_farm_then_unity_get_reflects_structural_changes():
    farm, _ = make_farm_with_plot()
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(farm),
            lambda session: FakeResult(farm),
        ]
    )

    with make_client(db) as client:
        update_response = client.patch(
            "/api/v1/farms/10",
            json={
                "name": "Farah Farm",
                "location": {
                    "country": "Lebanon",
                    "region": "North",
                    "district": "Batroun",
                    "latitude": 34.25,
                    "longitude": 35.65,
                },
                "dimensions": {"width": 500, "length": 300, "unit": "meters"},
                "defaultSoil": {"state": "WET"},
            },
        )
        unity_response = client.get("/api/v1/unity/farms/10")

    assert update_response.status_code == 200
    payload = unity_response.json()
    assert payload["farm"]["name"] == "Farah Farm"
    assert payload["farm"]["location"]["region"] == "North"
    assert payload["farm"]["dimensions"] == {"width": 500, "length": 300, "unit": "meters"}
    assert payload["farm"]["defaultSoil"] == {"type": "LOAMY", "state": "WET"}
    assert farm.raw_input_json["farm"]["name"] == "Farah Farm"


def test_update_plot_then_unity_get_reflects_structural_changes():
    farm, plot = make_farm_with_plot()
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(plot),
            lambda session: FakeResult(farm),
        ]
    )

    with make_client(db) as client:
        update_response = client.patch(
            "/api/v1/farms/10/plots/1",
            json={
                "position": {"x": 130, "y": 0, "z": 115},
                "dimensions": {"width": 120, "length": 80, "unit": "meters"},
                "status": "inactive",
                "crop": {"type": "tomato", "variety": "Roma"},
                "soil": {"useDefault": False, "type": "SAND", "state": "WET"},
            },
        )
        unity_response = client.get("/api/v1/unity/farms/10")

    assert update_response.status_code == 200
    unity_plot = unity_response.json()["plots"][0]
    assert unity_plot["position"] == {"x": 130, "y": 0, "z": 115}
    assert unity_plot["dimensions"] == {"width": 120, "length": 80, "unit": "meters"}
    assert unity_plot["status"] == "inactive"
    assert unity_plot["crop"]["type"] == "tomato"
    assert unity_plot["crop"]["plantingDate"] == "2026-03-01"
    assert unity_plot["soil"] == {"useDefault": False, "type": "SAND", "state": "WET"}


def test_partial_crop_update_preserves_existing_nested_fields():
    farm, plot = make_farm_with_plot()
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(plot),
            lambda session: FakeResult(farm),
        ]
    )

    with make_client(db) as client:
        response = client.patch(
            "/api/v1/farms/10/plots/1",
            json={"crop": {"irrigation": {"lastIrrigationDate": "2026-04-20"}}},
        )
        unity_response = client.get("/api/v1/unity/farms/10")

    assert response.status_code == 200
    crop = unity_response.json()["plots"][0]["crop"]
    assert crop["type"] == "maize"
    assert crop["variety"] == "Hybrid_A"
    assert crop["irrigation"] == {"method": "drip", "lastIrrigationDate": "2026-04-20"}
    assert crop["spacing"] == {"rowSpacingCm": 75, "plantSpacingCm": 20}


def test_partial_soil_update_preserves_existing_nested_fields():
    farm, plot = make_farm_with_plot()
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(plot),
            lambda session: FakeResult(farm),
        ]
    )

    with make_client(db) as client:
        response = client.patch("/api/v1/farms/10/plots/1", json={"soil": {"state": "WET"}})
        unity_response = client.get("/api/v1/unity/farms/10")

    assert response.status_code == 200
    assert unity_response.json()["plots"][0]["soil"] == {
        "useDefault": False,
        "type": "CLAY",
        "state": "WET",
    }


def test_delete_plot_then_unity_get_excludes_plot():
    farm, plot = make_farm_with_plot()
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(plot),
            lambda session: FakeResult(farm),
        ]
    )

    with make_client(db) as client:
        delete_response = client.delete("/api/v1/farms/10/plots/1")
        unity_response = client.get("/api/v1/unity/farms/10")

    assert delete_response.status_code == 204
    assert unity_response.json()["plots"] == []
