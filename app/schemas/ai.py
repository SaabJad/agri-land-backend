from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class VoiceLanguage(str, Enum):
    EN = "en"
    AR = "ar"
    LEB = "leb"


class FarmChatRequest(BaseModel):
    user_id: int
    farm_id: Optional[int] = None
    plot_id: Optional[int] = None
    diagnosis_session_id: Optional[int] = Field(default=None, alias="session_id")
    conversation_id: Optional[str] = None
    message: str = Field(..., min_length=1)
    language: Optional[str] = "en"

    class Config:
        populate_by_name = True


class AIContextScopeResponse(BaseModel):
    user_id: int
    farm_id: Optional[int] = None
    plot_id: Optional[int] = None
    diagnosis_session_id: Optional[int] = None
    route: str


class FarmChatResponse(BaseModel):
    answer: str
    used_context_scope: AIContextScopeResponse
    missing_fields: List[str] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list)
    available_fields: List[str] = Field(default_factory=list)
    general_advice: bool = False
    assistant_mode: str = "farm"
    conversation_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AssistantChatRequest(BaseModel):
    user_id: int
    message: str = Field(..., min_length=1)
    language: Optional[str] = "en"
    session_id: Optional[int] = None
    farm_id: Optional[int] = None
    plot_id: Optional[int] = None
    diagnosis_type: Optional[str] = "symptom"
    voice_language: Optional[VoiceLanguage] = None


class AssistantContextUsed(BaseModel):
    farms_count: int
    plots_count: int
    farm_ids: List[str] = Field(default_factory=list)
    plot_ids: List[str] = Field(default_factory=list)


class AssistantChatResponse(BaseModel):
    session_id: int
    message_id: int
    answer: str
    intent: str
    context_used: AssistantContextUsed
    requires_image: bool = False
    suggested_actions: List[str] = Field(default_factory=list)


class AssistantVoiceAudioChatResponse(AssistantChatResponse):
    transcript: str
    voice_language: VoiceLanguage


class AssistantVoiceChatRequest(BaseModel):
    user_id: int
    transcript: str = Field(..., min_length=1)
    voice_language: VoiceLanguage = VoiceLanguage.EN
    session_id: Optional[int] = None
    farm_id: Optional[int] = None
    plot_id: Optional[int] = None
