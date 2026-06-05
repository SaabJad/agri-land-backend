from __future__ import annotations

import pytest

from app.models import Farm, Plot, User
from app.services.farm_context_service import build_farm_context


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

    async def execute(self, statement):
        handler = self.execute_handlers[self.execute_count]
        self.execute_count += 1
        return handler(self)


@pytest.mark.asyncio
async def test_farm_context_extracts_real_fields_and_missing_values():
    user = User(id=1, email="farmer@example.com", hashed_password="hashed", full_name="Farmer")
    farm = Farm(
        id=10,
        user_id=1,
        farm_identifier="F001",
        name="Farah Farm",
        country="Lebanon",
        region=None,
        default_soil={"type": "LOAMY", "state": "MOIST"},
    )
    plot = Plot(
        id=20,
        farm_id=10,
        external_plot_id="P01",
        plot_identifier="P01",
        soil_details={"useDefault": True},
        crop_details={"type": "maize", "plantingDate": "2026-03-01"},
        plot_metadata={"ai": {"weather": {"humidity": 63}}},
    )
    farm.plots = [plot]
    user.farms = [farm]
    db = FakeAsyncSession(
        execute_handlers=[
            lambda session: FakeResult(user),
            lambda session: FakeResult(values=[]),
        ]
    )

    context = await build_farm_context(db=db, user_id=1)

    assert context["summary"] == {"farms_count": 1, "plots_count": 1, "farm_ids": ["F001"], "plot_ids": ["P01"]}
    assert context["farms"][0]["location"]["region"] is None
    assert context["farms"][0]["plots"][0]["crop_details"]["type"] == "maize"
    assert context["farms"][0]["plots"][0]["computed"]["weather"]["humidity"] == 63
    assert "ph" not in context["farms"][0]["plots"][0]["soil_details"]
