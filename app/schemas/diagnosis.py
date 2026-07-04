from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.models.diagnosis import SessionStatus, MessageRole

# Message Schemas
class DiagnosisMessageBase(BaseModel):
    role: MessageRole
    content: str
    language: Optional[str] = None

class DiagnosisMessageCreate(DiagnosisMessageBase):
    include_ai_audio: bool = False

class DiagnosisMessageResponse(DiagnosisMessageBase):
    id: int
    session_id: int
    created_at: datetime

    class Config:
        from_attributes = True

# Session Schemas
class DiagnosisSessionBase(BaseModel):
    initial_prediction: Optional[str] = None
    initial_confidence: Optional[float] = None
    final_prediction: Optional[str] = None
    final_confidence: Optional[float] = None
    status: SessionStatus = SessionStatus.PENDING
    metadata_json: Optional[Dict] = Field(default_factory=dict)

class DiagnosisSessionCreate(BaseModel):
    plot_id: int
    initial_prediction: Optional[str] = None
    initial_confidence: Optional[float] = None

class DiagnosisSessionUpdate(BaseModel):
    final_prediction: Optional[str] = None
    final_confidence: Optional[float] = None
    status: Optional[SessionStatus] = None
    metadata_json: Optional[Dict] = None

class DiagnosisSessionResponse(DiagnosisSessionBase):
    id: int
    plot_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    messages: List[DiagnosisMessageResponse] = []
    ai_audio: Optional["VoiceArtifactResponse"] = None

    class Config:
        from_attributes = True


class VoiceArtifactResponse(BaseModel):
    filename: str
    mime_type: str
    base64_audio: str


class DiagnosisChatTurnResponse(BaseModel):
    session_id: int
    status: SessionStatus
    phase: str
    user_message: DiagnosisMessageResponse
    ai_message: DiagnosisMessageResponse
    pending_question: Optional[Dict[str, Any]] = None
    diagnosis_summary: Optional[Dict[str, Any]] = None
    plot_memory_updated: bool = False
    ai_audio: Optional[VoiceArtifactResponse] = None


class DiagnosisVoiceTurnResponse(DiagnosisChatTurnResponse):
    transcript: str
