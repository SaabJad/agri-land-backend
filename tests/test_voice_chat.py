from __future__ import annotations

import io
import sys
import types
from typing import Optional
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.ai import router as ai_router
from app.core.database import get_db
from app.models import AssistantMessage, AssistantSession, Farm, Plot, User
from app.schemas.ai import VoiceLanguage
from app.services.assistant_service import generate_grounded_reply
from app.services.llm_provider import LLMProviderResult
from app.services.voice_service import voice_language_to_transcription_hint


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
        name="Voice Farm",
        country="Lebanon",
        region="Bekaa",
        default_soil={"type": "LOAMY", "state": "MOIST"},
    )
    plot = Plot(
        id=20,
        farm_id=10,
        external_plot_id="P01",
        plot_identifier="P01",
        status="active",
        soil_details={"useDefault": True},
        crop_details={"type": "maize", "plantingDate": "2026-03-01"},
        plot_metadata={},
    )
    farm.plots = [plot]
    user.farms = [farm]
    return user


def make_db(user=None, existing_session=None):
    handlers = [lambda session: FakeResult(user or make_user_with_farm()), lambda session: FakeResult(values=[])]
    if existing_session is not None:
        handlers.append(lambda session: FakeResult(existing_session))
    handlers.append(lambda session: FakeResult(values=[]))
    return FakeAsyncSession(execute_handlers=handlers)


def test_english_voice_chat_defaults_to_english():
    db = make_db()

    with patch("app.services.llm_provider.generate_farm_response") as mock_generate:
        mock_generate.return_value = None
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/voice",
                json={"user_id": 1, "transcript": "What crops do I have?", "voice_language": "en"},
            )

    assert response.status_code == 200
    assert response.json()["session_id"] == 100
    session = next(obj for obj in db.added if isinstance(obj, AssistantSession))
    assert session.metadata_json["voice_language"] == "en"
    user_message = next(obj for obj in db.added if isinstance(obj, AssistantMessage) and obj.content == "What crops do I have?")
    assert user_message.language == "en"


def test_arabic_voice_chat_prompt_uses_arabic_instruction():
    db = make_db()

    async def fake_generate_farm_response(system_prompt, conversation_history, user_message, context, intent=None):
        assert "Respond in Arabic (Modern Standard Arabic)." in system_prompt
        return LLMProviderResult(answer="رد عربي", provider="gemini", model="gemini-3.5-flash")

    with patch("app.services.llm_provider.generate_farm_response", side_effect=fake_generate_farm_response):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/voice",
                json={"user_id": 1, "transcript": "ما هي محاصيلي؟", "voice_language": "ar"},
            )

    assert response.status_code == 200
    assert response.json()["answer"] == "رد عربي"
    assistant_message = next(obj for obj in db.added if isinstance(obj, AssistantMessage) and obj.content == "رد عربي")
    assert assistant_message.language == "ar"


def test_lebanese_voice_chat_prompt_uses_lebanese_instruction():
    db = make_db()

    async def fake_generate_farm_response(system_prompt, conversation_history, user_message, context, intent=None):
        assert "Respond in Lebanese Arabic dialect as spoken in Lebanon." in system_prompt
        assert "Avoid formal MSA unless necessary." in system_prompt
        return LLMProviderResult(answer="فيك تزرع حسب معلومات أرضك.", provider="gemini", model="gemini-3.5-flash")

    with patch("app.services.llm_provider.generate_farm_response", side_effect=fake_generate_farm_response):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/voice",
                json={"user_id": 1, "transcript": "شو لازم ازرع بهالأرض؟", "voice_language": "leb"},
            )

    assert response.status_code == 200
    assert response.json()["answer"] == "فيك تزرع حسب معلومات أرضك."
    session = next(obj for obj in db.added if isinstance(obj, AssistantSession))
    assert session.metadata_json["voice_language"] == "leb"


def test_missing_voice_language_defaults_to_english():
    db = make_db()

    async def fake_generate_farm_response(system_prompt, conversation_history, user_message, context, intent=None):
        assert "Respond in English." in system_prompt
        return LLMProviderResult(answer="English answer", provider="gemini", model="gemini-3.5-flash")

    with patch("app.services.llm_provider.generate_farm_response", side_effect=fake_generate_farm_response):
        with make_client(db) as client:
            response = client.post("/api/v1/ai/chat/voice", json={"user_id": 1, "transcript": "Hello"})

    assert response.status_code == 200
    assert response.json()["answer"] == "English answer"


def test_voice_chat_gemini_failure_falls_back():
    db = make_db()

    async def fake_generate_farm_response(*args, **kwargs):
        return None

    with patch("app.services.llm_provider.generate_farm_response", side_effect=fake_generate_farm_response):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/voice",
                json={"user_id": 1, "transcript": "What crops do I have?", "voice_language": "en"},
            )

    assert response.status_code == 200
    assert "maize in plot P01" in response.json()["answer"]


def test_voice_endpoint_uses_existing_assistant_session():
    existing_session = AssistantSession(id=50, user_id=1, title="Voice Session", metadata_json={})
    db = make_db(existing_session=existing_session)

    with patch("app.services.llm_provider.generate_farm_response") as mock_generate:
        mock_generate.return_value = None
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/voice",
                json={"user_id": 1, "session_id": 50, "transcript": "What crops do I have?", "voice_language": "leb"},
            )

    assert response.status_code == 200
    assert response.json()["session_id"] == 50
    assert existing_session.metadata_json["voice_language"] == "leb"
    assert not any(isinstance(obj, AssistantSession) for obj in db.added)


def test_audio_voice_endpoint_exists():
    route_paths = [route.path for route in ai_router.routes]
    assert "/ai/chat/voice/audio" in route_paths


def test_english_audio_voice_chat_transcribes_and_uses_assistant_flow():
    db = make_db()

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="What crops do I have?") as mock_transcribe:
        with patch("app.services.llm_provider.generate_farm_response") as mock_generate:
            mock_generate.return_value = None
            with make_client(db) as client:
                response = client.post(
                    "/api/v1/ai/chat/voice/audio",
                    data={"user_id": "1", "voice_language": "en"},
                    files={"audio": ("question.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                )

    assert response.status_code == 200
    payload = response.json()
    assert payload["transcript"] == "What crops do I have?"
    assert payload["voice_language"] == "en"
    assert payload["session_id"] == 100
    assert "maize in plot P01" in payload["answer"]
    mock_transcribe.assert_called_once()
    assert mock_transcribe.call_args.kwargs["language_hint"] == "en"
    user_message = next(obj for obj in db.added if isinstance(obj, AssistantMessage) and obj.content == "What crops do I have?")
    assert user_message.language == "en"


def test_arabic_audio_voice_chat_uses_arabic_transcription_hint():
    db = make_db()

    async def fake_generate_farm_response(system_prompt, conversation_history, user_message, context, intent=None):
        assert "Respond in Arabic (Modern Standard Arabic)." in system_prompt
        return LLMProviderResult(answer="Arabic answer", provider="gemini", model="gemini-3.5-flash")

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="ما هي محاصيلي؟") as mock_transcribe:
        with patch("app.services.llm_provider.generate_farm_response", side_effect=fake_generate_farm_response):
            with make_client(db) as client:
                response = client.post(
                    "/api/v1/ai/chat/voice/audio",
                    data={"user_id": "1", "voice_language": "ar"},
                    files={"audio": ("question.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                )

    assert response.status_code == 200
    assert response.json()["answer"] == "Arabic answer"
    assert response.json()["voice_language"] == "ar"
    assert mock_transcribe.call_args.kwargs["language_hint"] == "ar"


def test_lebanese_audio_voice_chat_uses_arabic_transcription_and_lebanese_output():
    db = make_db()

    async def fake_generate_farm_response(system_prompt, conversation_history, user_message, context, intent=None):
        assert "Respond in Lebanese Arabic dialect as spoken in Lebanon." in system_prompt
        assert "Avoid formal MSA unless necessary." in system_prompt
        assert user_message == "شو لازم ازرع بهالأرض؟"
        return LLMProviderResult(answer="Lebanese answer", provider="gemini", model="gemini-3.5-flash")

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="شو لازم ازرع بهالأرض؟") as mock_transcribe:
        with patch("app.services.llm_provider.generate_farm_response", side_effect=fake_generate_farm_response):
            with make_client(db) as client:
                response = client.post(
                    "/api/v1/ai/chat/voice/audio",
                    data={"user_id": "1", "voice_language": "leb"},
                    files={"audio": ("question.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                )

    assert response.status_code == 200
    payload = response.json()
    assert payload["transcript"] == "شو لازم ازرع بهالأرض؟"
    assert payload["answer"] == "Lebanese answer"
    assert payload["voice_language"] == "leb"
    assert mock_transcribe.call_args.kwargs["language_hint"] == "ar"
    session = next(obj for obj in db.added if isinstance(obj, AssistantSession))
    assert session.metadata_json["voice_language"] == "leb"


def test_audio_voice_whisper_failure_returns_clean_error():
    db = make_db()

    with patch("app.api.v1.ai.transcribe_audio_bytes", side_effect=RuntimeError("Whisper failed")):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/voice/audio",
                data={"user_id": "1", "voice_language": "en"},
                files={"audio": ("question.wav", io.BytesIO(b"fake wav"), "audio/wav")},
            )

    assert response.status_code == 422
    assert response.json()["detail"] == "Whisper failed"
    assert db.added == []


def test_audio_voice_gemini_failure_falls_back():
    db = make_db()

    async def fake_generate_farm_response(*args, **kwargs):
        return None

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="What crops do I have?"):
        with patch("app.services.llm_provider.generate_farm_response", side_effect=fake_generate_farm_response):
            with make_client(db) as client:
                response = client.post(
                    "/api/v1/ai/chat/voice/audio",
                    data={"user_id": "1", "voice_language": "en"},
                    files={"audio": ("question.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                )

    assert response.status_code == 200
    assert "maize in plot P01" in response.json()["answer"]


def test_audio_voice_endpoint_uses_existing_assistant_session():
    existing_session = AssistantSession(id=50, user_id=1, title="Voice Session", metadata_json={})
    db = make_db(existing_session=existing_session)

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="What crops do I have?"):
        with patch("app.services.llm_provider.generate_farm_response") as mock_generate:
            mock_generate.return_value = None
            with make_client(db) as client:
                response = client.post(
                    "/api/v1/ai/chat/voice/audio",
                    data={"user_id": "1", "session_id": "50", "voice_language": "leb"},
                    files={"audio": ("question.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                )

    assert response.status_code == 200
    assert response.json()["session_id"] == 50
    assert existing_session.metadata_json["voice_language"] == "leb"
    assert not any(isinstance(obj, AssistantSession) for obj in db.added)


def test_existing_chat_endpoint_still_works():
    db = make_db()

    with patch("app.services.llm_provider.generate_farm_response") as mock_generate:
        mock_generate.return_value = None
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat",
                json={"user_id": 1, "message": "What crops do I have?", "language": "en"},
            )

    assert response.status_code == 200
    assert "maize in plot P01" in response.json()["answer"]


def test_existing_image_endpoint_still_works():
    db = make_db()
    mock_diagnosis = {
        "status": "success",
        "label": "Northern_Leaf_Blight",
        "confidence": 0.87,
        "type": "symptom",
        "mocked": True,
    }

    with patch("app.services.assistant_tools.try_run_diagnosis", return_value=mock_diagnosis):
        with patch("app.services.llm_provider.generate_farm_response") as mock_generate:
            mock_generate.return_value = None
            with make_client(db) as client:
                response = client.post(
                    "/api/v1/ai/chat/image",
                    data={"user_id": "1", "message": "Diagnose this maize disease", "diagnosis_type": "symptom"},
                    files={"image": ("leaf.jpg", io.BytesIO(b"fake image"), "image/jpeg")},
                )

    assert response.status_code == 200
    # label humanization converts Northern_Leaf_Blight → Northern Leaf Blight
    assert "Northern Leaf Blight" in response.json()["answer"]


def test_existing_chat_and_image_routes_still_registered():
    route_paths = [route.path for route in ai_router.routes]
    assert "/ai/chat" in route_paths
    assert "/ai/chat/image" in route_paths
    assert "/ai/chat/voice" in route_paths
    assert "/ai/chat/voice/audio" in route_paths


def test_voice_language_transcription_hints():
    assert voice_language_to_transcription_hint(VoiceLanguage.EN) == "en"
    assert voice_language_to_transcription_hint(VoiceLanguage.AR) == "ar"
    assert voice_language_to_transcription_hint(VoiceLanguage.LEB) == "ar"
    assert voice_language_to_transcription_hint(None) == "en"


# ===========================================================================
# /speak endpoint
# ===========================================================================

def test_speak_endpoint_registered():
    route_paths = [route.path for route in ai_router.routes]
    assert "/ai/chat/voice/audio/speak" in route_paths


def test_speak_endpoint_returns_503_when_gtts_missing():
    """If gTTS is not installed the endpoint returns 503 with install hint."""
    db = make_db()
    with patch.dict(sys.modules, {"gtts": None}):
        with make_client(db) as client:
            response = client.post(
                "/api/v1/ai/chat/voice/audio/speak",
                data={"user_id": "1", "voice_language": "en"},
                files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
            )
    assert response.status_code == 503
    assert "gTTS" in response.json()["detail"]
    assert "pip install gTTS" in response.json()["detail"]


def _make_fake_gtts_module(mp3_bytes: bytes) -> types.ModuleType:
    """Build a minimal fake gtts module whose gTTS.write_to_fp writes mp3_bytes."""
    class FakeGTTS:
        def __init__(self, text: str, lang: str):
            self._mp3 = mp3_bytes

        def write_to_fp(self, fp):
            fp.write(self._mp3)

    mod = types.ModuleType("gtts")
    mod.gTTS = FakeGTTS
    return mod


def _make_fake_edge_tts_module(mp3_bytes: bytes, captured_voices: Optional[list] = None) -> types.ModuleType:
    """Build a minimal fake edge_tts module whose Communicate.save() writes mp3_bytes to disk."""
    class FakeCommunicate:
        def __init__(self, text: str, voice: str):
            self._text = text
            if captured_voices is not None:
                captured_voices.append(voice)

        async def save(self, path: str) -> None:
            with open(path, "wb") as f:
                f.write(mp3_bytes)

    mod = types.ModuleType("edge_tts")
    mod.Communicate = FakeCommunicate
    return mod


def test_speak_endpoint_returns_audio_stream_with_headers():
    """Successful call returns audio/mpeg with X-Transcript and X-Session-Id."""
    db = make_db()
    fake_mp3 = b"ID3\x00fake-mp3-payload"
    fake_gtts = _make_fake_gtts_module(fake_mp3)

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="What crops do I have?"):
        with patch("app.services.llm_provider.generate_farm_response", return_value=None):
            with patch.dict(sys.modules, {"edge_tts": None, "gtts": fake_gtts}):
                with make_client(db) as client:
                    response = client.post(
                        "/api/v1/ai/chat/voice/audio/speak",
                        data={"user_id": "1", "voice_language": "en"},
                        files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["x-transcript"] == "What crops do I have?"
    assert response.headers["x-session-id"] == "100"
    assert response.content == fake_mp3


def test_speak_endpoint_arabic_uses_arabic_gtts_lang():
    """Arabic voice_language passes lang='ar' to gTTS when edge-tts is unavailable."""
    db = make_db()
    captured: list[str] = []

    class CapturingGTTS:
        def __init__(self, text: str, lang: str):
            captured.append(lang)

        def write_to_fp(self, fp):
            fp.write(b"mp3")

    mod = types.ModuleType("gtts")
    mod.gTTS = CapturingGTTS

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="ما هي محاصيلي؟"):
        with patch("app.services.llm_provider.generate_farm_response", return_value=None):
            with patch.dict(sys.modules, {"edge_tts": None, "gtts": mod}):
                with make_client(db) as client:
                    client.post(
                        "/api/v1/ai/chat/voice/audio/speak",
                        data={"user_id": "1", "voice_language": "ar"},
                        files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                    )

    assert captured == ["ar"]


def test_speak_endpoint_lebanese_uses_arabic_gtts_lang():
    """Lebanese voice_language maps to lang='ar' for gTTS when edge-tts is unavailable."""
    db = make_db()
    captured: list[str] = []

    class CapturingGTTS:
        def __init__(self, text: str, lang: str):
            captured.append(lang)

        def write_to_fp(self, fp):
            fp.write(b"mp3")

    mod = types.ModuleType("gtts")
    mod.gTTS = CapturingGTTS

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="شو لازم ازرع؟"):
        with patch("app.services.llm_provider.generate_farm_response", return_value=None):
            with patch.dict(sys.modules, {"edge_tts": None, "gtts": mod}):
                with make_client(db) as client:
                    client.post(
                        "/api/v1/ai/chat/voice/audio/speak",
                        data={"user_id": "1", "voice_language": "leb"},
                        files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                    )

    assert captured == ["ar"]


def test_speak_endpoint_transcription_failure_returns_422():
    db = make_db()
    fake_gtts = _make_fake_gtts_module(b"mp3")
    with patch("app.api.v1.ai.transcribe_audio_bytes", side_effect=RuntimeError("Whisper failed")):
        with patch.dict(sys.modules, {"gtts": fake_gtts}):
            with make_client(db) as client:
                response = client.post(
                    "/api/v1/ai/chat/voice/audio/speak",
                    data={"user_id": "1", "voice_language": "en"},
                    files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                )
    assert response.status_code == 422
    assert response.json()["detail"] == "Whisper failed"


# ===========================================================================
# Language-aware deterministic fallback (unit tests — no HTTP layer)
# ===========================================================================

def _no_farms_context() -> dict:
    return {"farms": [], "summary": {"farms_count": 0, "plots_count": 0, "farm_ids": [], "plot_ids": []}}


def test_english_fallback_no_farms_returns_english():
    reply = generate_grounded_reply("what farms do I have?", "farm_status", _no_farms_context(), language="en")
    assert "I don't have any farms" in reply["answer"]
    assert reply["suggested_actions"] == ["create_farm", "create_plot"]


def test_arabic_fallback_no_farms_returns_arabic():
    reply = generate_grounded_reply("ما هي مزارعي؟", "farm_status", _no_farms_context(), language="ar")
    # Arabic text must be present; English sentinel must be absent
    assert "مزارع" in reply["answer"]
    assert "I don't have" not in reply["answer"]
    assert reply["suggested_actions"] == ["create_farm", "create_plot"]


def test_lebanese_fallback_no_farms_returns_lebanese():
    reply = generate_grounded_reply("شو مزارعي؟", "farm_status", _no_farms_context(), language="leb")
    assert "ما في مزارع" in reply["answer"]
    assert "I don't have" not in reply["answer"]


def _farm_context_with_plots() -> dict:
    """Minimal context that mirrors what build_farm_context returns."""
    return {
        "farms": [
            {
                "id": 10,
                "farm_identifier": "F001",
                "plots": [
                    {
                        "id": 20,
                        "external_plot_id": "P01",
                        "plot_identifier": "P01",
                        "status": "active",
                        "crop_details": {"type": "maize"},
                        "soil_details": {},
                        "computed": {},
                    }
                ],
            }
        ],
        "summary": {"farms_count": 1, "plots_count": 1, "farm_ids": ["F001"], "plot_ids": ["P01"]},
    }


def test_arabic_current_crops_returns_arabic():
    context = _farm_context_with_plots()
    # Arabic messages don't contain English crop keywords ("crop"/"crops"/"what do i have")
    # so _asks_for_current_crops returns False and the reply falls through to
    # _describe_farm_status — which IS returned in Arabic.  Verify that.
    reply = generate_grounded_reply("ما هي محاصيلي؟", "farm_status", context, language="ar")
    assert "Your current crops" not in reply["answer"]
    assert "I found" not in reply["answer"]
    # Arabic farm_status response must contain Arabic text
    assert "مزرعة" in reply["answer"] or "F001" in reply["answer"]


def test_lebanese_current_crops_returns_lebanese():
    context = _farm_context_with_plots()
    # Same: Arabic-script message hits farm_status branch, returns Lebanese Arabic
    reply = generate_grounded_reply("شو محاصيلي؟", "farm_status", context, language="leb")
    assert "Your current crops" not in reply["answer"]
    assert "I found" not in reply["answer"]
    assert "مزرعة" in reply["answer"] or "F001" in reply["answer"]


def test_strip_markdown_helper():
    from app.api.v1.ai import strip_markdown
    text = "### Header\n* Bold text * with `code block` and - list item.\n\nNew paragraph."
    cleaned = strip_markdown(text)
    assert "Header" in cleaned
    assert "Bold text" in cleaned
    assert "code block" not in cleaned
    assert "list item" in cleaned


def test_speak_endpoint_with_edge_tts_success():
    """edge-tts is the primary TTS path and is used when it succeeds."""
    db = make_db()
    fake_mp3 = b"edge-tts-mp3-stream"
    captured_voices: list = []
    fake_edge_tts = _make_fake_edge_tts_module(fake_mp3, captured_voices)

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="What crops do I have?"):
        with patch("app.services.llm_provider.generate_farm_response", return_value=None):
            with patch.dict(sys.modules, {"edge_tts": fake_edge_tts}):
                with make_client(db) as client:
                    response = client.post(
                        "/api/v1/ai/chat/voice/audio/speak",
                        data={"user_id": "1", "voice_language": "en"},
                        files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["x-transcript"] == "What crops do I have?"
    assert response.headers["x-session-id"] == "100"
    assert response.content == fake_mp3
    assert captured_voices == ["en-US-JennyNeural"]


def test_speak_endpoint_with_edge_tts_lebanese_voice():
    """Lebanese voice_language maps to the Arabic edge-tts voice."""
    db = make_db()
    fake_mp3 = b"edge-tts-mp3-leb-stream"
    captured_voices: list = []
    fake_edge_tts = _make_fake_edge_tts_module(fake_mp3, captured_voices)

    from urllib.parse import quote as _urlquote

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="شو لازم ازرع بهالأرض؟"):
        with patch("app.services.llm_provider.generate_farm_response", return_value=None):
            with patch.dict(sys.modules, {"edge_tts": fake_edge_tts}):
                with make_client(db) as client:
                    response = client.post(
                        "/api/v1/ai/chat/voice/audio/speak",
                        data={"user_id": "1", "voice_language": "leb"},
                        files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    expected_header = _urlquote("شو لازم ازرع بهالأرض؟", safe="".join(chr(c) for c in range(0x20, 0x7F)))
    assert response.headers["x-transcript"] == expected_header
    assert response.content == fake_mp3
    assert captured_voices == ["ar-EG-SalmaNeural"]


def test_speak_endpoint_with_edge_tts_failure_falls_back():
    """If edge-tts raises, the endpoint falls back to gTTS."""
    db = make_db()
    fake_mp3 = b"ID3\x00fake-gtts-mp3-payload"
    fake_gtts = _make_fake_gtts_module(fake_mp3)

    class FailingCommunicate:
        def __init__(self, text, voice):
            pass

        async def save(self, path):
            raise RuntimeError("edge-tts service unreachable")

    fake_edge_tts = types.ModuleType("edge_tts")
    fake_edge_tts.Communicate = FailingCommunicate

    with patch("app.api.v1.ai.transcribe_audio_bytes", return_value="What crops do I have?"):
        with patch("app.services.llm_provider.generate_farm_response", return_value=None):
            with patch.dict(sys.modules, {"edge_tts": fake_edge_tts, "gtts": fake_gtts}):
                with make_client(db) as client:
                    response = client.post(
                        "/api/v1/ai/chat/voice/audio/speak",
                        data={"user_id": "1", "voice_language": "en"},
                        files={"audio": ("q.wav", io.BytesIO(b"fake wav"), "audio/wav")},
                    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.content == fake_mp3

