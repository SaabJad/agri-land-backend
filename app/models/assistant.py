import enum

from sqlalchemy import Column, DateTime, Enum as SQLEnum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import Base


class AssistantSessionStatus(str, enum.Enum):
    ACTIVE = "active"
    CLOSED = "closed"


class AssistantMessageRole(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class AssistantSession(Base):
    __tablename__ = "assistant_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=True)
    status = Column(SQLEnum(AssistantSessionStatus), nullable=False, default=AssistantSessionStatus.ACTIVE)
    metadata_json = Column(JSON, default={})
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="assistant_sessions")
    messages = relationship("AssistantMessage", back_populates="session", cascade="all, delete-orphan")


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("assistant_sessions.id", ondelete="CASCADE"), nullable=False)
    role = Column(SQLEnum(AssistantMessageRole), nullable=False)
    content = Column(Text, nullable=False)
    language = Column(String(50), nullable=True)
    intent = Column(String(100), nullable=True)
    context_snapshot_json = Column(JSON, nullable=True)
    tool_calls_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("AssistantSession", back_populates="messages")
