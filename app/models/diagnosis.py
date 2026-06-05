import enum
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum as SQLEnum, JSON, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import Base

class SessionStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

class MessageRole(str, enum.Enum):
    USER = "user"
    AI = "ai"
    SYSTEM = "system"

class DiagnosisSession(Base):
    __tablename__ = "diagnosis_sessions"

    id = Column(Integer, primary_key=True, index=True)
    plot_id = Column(Integer, ForeignKey("plots.id", ondelete="CASCADE"), nullable=False)
    
    # Track predictions
    initial_prediction = Column(String(255), nullable=True)
    initial_confidence = Column(Float, nullable=True)
    
    final_prediction = Column(String(255), nullable=True)
    final_confidence = Column(Float, nullable=True)
    
    status = Column(SQLEnum(SessionStatus), nullable=False, default=SessionStatus.PENDING)
    
    # Store history of confidences or any other JSON data
    metadata_json = Column(JSON, default={})
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    plot = relationship("Plot", backref="diagnosis_sessions")
    messages = relationship("DiagnosisMessage", back_populates="session", cascade="all, delete-orphan")

class DiagnosisMessage(Base):
    __tablename__ = "diagnosis_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("diagnosis_sessions.id", ondelete="CASCADE"), nullable=False)
    
    role = Column(SQLEnum(MessageRole), nullable=False)
    content = Column(Text, nullable=False)
    
    # en, ar, arabizi
    language = Column(String(50), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    session = relationship("DiagnosisSession", back_populates="messages")
