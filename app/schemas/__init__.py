from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserLogin,
    Token,
    TokenData,
)
from app.schemas.farm import (
    FarmCreate,
    FarmUpdate,
    FarmResponse,
    FarmSummary,
    PlotCreate,
    PlotUpdate,
    PlotResponse,
)
from app.schemas.unity import (
    FarmCreateRequest,
    FarmSchema,
    PlotSchema,
    LocationSchema,
    DimensionsSchema,
    DefaultSoilSchema,
    SoilSchema,
    PositionSchema,
    CropSchema,
    SpacingSchema,
    IrrigationSchema,
    FertilizationSchema,
)
from app.schemas.ai import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantContextUsed,
    AssistantVoiceChatRequest,
    FarmChatRequest,
    FarmChatResponse,
    AIContextScopeResponse,
    VoiceLanguage,
)

__all__ = [
    # User schemas
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserLogin",
    "Token",
    "TokenData",
    # Farm schemas
    "FarmCreate",
    "FarmUpdate",
    "FarmResponse",
    "FarmSummary",
    # Plot schemas
    "PlotCreate",
    "PlotUpdate",
    "PlotResponse",
    # Unity schemas
    "FarmCreateRequest",
    "FarmSchema",
    "PlotSchema",
    "LocationSchema",
    "DimensionsSchema",
    "DefaultSoilSchema",
    "SoilSchema",
    "PositionSchema",
    "CropSchema",
    "SpacingSchema",
    "IrrigationSchema",
    "FertilizationSchema",
    # AI schemas
    "AssistantChatRequest",
    "AssistantChatResponse",
    "AssistantContextUsed",
    "AssistantVoiceChatRequest",
    "VoiceLanguage",
    "FarmChatRequest",
    "FarmChatResponse",
    "AIContextScopeResponse",
]
