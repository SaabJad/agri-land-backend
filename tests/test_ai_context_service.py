import pytest

from app.models.diagnosis import DiagnosisMessage, DiagnosisSession, MessageRole, SessionStatus
from app.models.farm import Farm
from app.models.plot import Plot
from app.models.user import User
from app.services import ai_context_service
from app.services.ai_context_service import AIContextError, assemble_context_payload, build_ai_context


def build_sample_records():
    user = User(
        id=1,
        email="farmer@example.com",
        hashed_password="super-secret",
        full_name="Farmer One",
        phone_number="+961000000",
        accessibility_settings={"language": "ar"},
        is_active=True,
        is_superuser=False,
    )
    farm = Farm(
        id=10,
        user_id=1,
        farm_identifier="F-1",
        name="North Farm",
        country="Lebanon",
        region="Bekaa",
        district="Zahle",
        default_soil={"type": "loamy", "state": "moist"},
        raw_input_json={"source": "unity"},
    )
    plot = Plot(
        id=20,
        farm_id=10,
        plot_identifier="P-1",
        external_plot_id="plot-ext-1",
        soil_details={"use_default": True, "type": "loamy", "state": "moist"},
        crop_details={
            "type": "corn",
            "plantingDate": "2026-05-01",
            "irrigation": {"method": "drip"},
        },
        plot_metadata={
            "ai": {
                "weather": {"humidity": 60, "rainfall": 3.2},
                "growth": {"stage": "Vegetative", "daysSincePlanting": 34},
            }
        },
    )
    session = DiagnosisSession(
        id=30,
        plot_id=20,
        initial_prediction="symptom:common_rust",
        initial_confidence=0.81,
        final_prediction="symptom:common_rust",
        final_confidence=0.9,
        status=SessionStatus.COMPLETED,
        metadata_json={
            "chat_context": {"plotId": "20"},
            "chatbot_state": {
                "phase": "advisory",
                "plot_id": "20",
                "diagnosis_type": "symptom",
                "prediction": "common_rust",
                "initial_confidence": 0.81,
                "detection_confidence": 0.7,
                "top3": [],
                "source": "",
                "note": "",
                "answers": {},
                "asked_nodes": [],
                "current_node_id": None,
                "candidate_scores": {},
                "candidate_ranked": [],
                "updated_confidence": 0.9,
                "severity": "mild",
                "final_assessment": "high confidence",
                "final_prediction": "common_rust",
                "treatment_plan": {"actions": ["Monitor spread"]},
                "pending_question": None,
                "differential_questions": [],
                "differential_index": 0,
                "summary": {"finalPrediction": "common_rust"},
            },
        },
    )
    message = DiagnosisMessage(
        id=40,
        session_id=30,
        role=MessageRole.AI,
        content="Diagnosis summary ready.",
        language="en",
    )
    session.messages = [message]
    farm.plots = [plot]
    user.farms = [farm]
    return user, farm, plot, session


def test_assemble_context_payload_includes_real_json_fields_and_excludes_secrets():
    user, farm, plot, session = build_sample_records()

    context = assemble_context_payload(
        user=user,
        farms=[farm],
        diagnosis_sessions=[session],
        scope={"user_id": 1, "farm_id": 10, "plot_id": 20, "diagnosis_session_id": 30},
    )

    assert "hashed_password" not in str(context)
    assert context["user"]["email"] == "farmer@example.com"
    assert context["farms"][0]["plots"][0]["plot_metadata"]["ai"]["weather"]["humidity"] == 60
    assert context["farms"][0]["plots"][0]["diagnosis_sessions"][0]["messages"][0]["content"] == "Diagnosis summary ready."
    assert "farms[0].plots[0].plot_metadata.ai.weather.humidity" in context["available_fields"]


@pytest.mark.asyncio
async def test_build_ai_context_resolves_scope_without_hardcoded_fields(monkeypatch):
    user, farm, plot, session = build_sample_records()

    async def fake_load_user_with_farms(db, user_id):
        assert user_id == 1
        return user

    async def fake_load_diagnosis_sessions(db, plot_ids, diagnosis_session_id):
        assert plot_ids == [20]
        assert diagnosis_session_id is None
        return [session]

    monkeypatch.setattr(ai_context_service, "_load_user_with_farms", fake_load_user_with_farms)
    monkeypatch.setattr(ai_context_service, "_load_diagnosis_sessions", fake_load_diagnosis_sessions)

    context = await build_ai_context(db=object(), user_id=1, plot_id=20, use_cache=False)

    assert context["scope"]["plot_id"] == 20
    assert context["farms"][0]["plots"][0]["plot_identifier"] == "P-1"


@pytest.mark.asyncio
async def test_build_ai_context_rejects_invalid_plot_scope(monkeypatch):
    user, _, _, _ = build_sample_records()

    async def fake_load_user_with_farms(db, user_id):
        return user

    async def fake_load_diagnosis_sessions(db, plot_ids, diagnosis_session_id):
        return []

    monkeypatch.setattr(ai_context_service, "_load_user_with_farms", fake_load_user_with_farms)
    monkeypatch.setattr(ai_context_service, "_load_diagnosis_sessions", fake_load_diagnosis_sessions)

    with pytest.raises(AIContextError):
        await build_ai_context(db=object(), user_id=1, plot_id=999, use_cache=False)
