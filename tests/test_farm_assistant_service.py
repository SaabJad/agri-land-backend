import pytest

from app.services.ai_context_service import assemble_context_payload
from app.services.farm_assistant_service import (
    answer_farm_question,
    answer_general_agriculture_question,
)
from app.services.llm_client import LLMClient
from tests.test_ai_context_service import build_sample_records


def build_sample_context():
    user, farm, _, session = build_sample_records()
    return assemble_context_payload(
        user=user,
        farms=[farm],
        diagnosis_sessions=[session],
        scope={"user_id": 1, "farm_id": 10, "plot_id": 20, "diagnosis_session_id": 30},
    )


@pytest.mark.asyncio
async def test_farm_assistant_returns_grounded_field_value():
    context = build_sample_context()

    reply = await answer_farm_question(
        message="What is the humidity for plot 1?",
        context=context,
        language="en",
    )

    assert "60" in reply.answer
    assert any("humidity" in source for source in reply.sources)
    assert not reply.missing_fields


@pytest.mark.asyncio
async def test_farm_assistant_reports_missing_metadata_instead_of_hallucinating():
    context = build_sample_context()

    reply = await answer_farm_question(
        message="What is the soil pH of plot 1?",
        context=context,
        language="en",
    )

    assert reply.missing_fields
    assert "don't have" in reply.answer.lower()
    assert "ph" in " ".join(reply.missing_fields).lower()


@pytest.mark.asyncio
async def test_general_advice_is_clearly_labeled_when_using_mock_llm():
    context = build_sample_context()

    reply = await answer_general_agriculture_question(
        message="Any general advice for my corn?",
        context=context,
        language="en",
        llm_client=LLMClient(provider="mock"),
    )

    assert reply.general_advice is True
    assert reply.answer.lower().startswith("general advice")
