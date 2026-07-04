from pydantic import field_validator
from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Any, List, Optional


class Settings(BaseSettings):
    """
    Application configuration.
    Loads from environment variables or .env file.

    """
    
    # Application
    APP_NAME: str = "Agri-Land API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    

    POSTGRES_USER: str  #  from .env
    POSTGRES_PASSWORD: str  # from .env
    POSTGRES_DB: str  #from .env
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: Optional[str] = None
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    

    SECRET_KEY: str  #from .env
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:19006"
    
    # External APIs
    NASA_POWER_API_URL: str = "https://power.larc.nasa.gov/api/temporal/daily/point"
    AZURE_SPEECH_KEY: Optional[str] = None  # From .env
    AZURE_SPEECH_REGION: Optional[str] = None  # From .env
    ANTHROPIC_API_KEY: Optional[str] = None  # From .env
    OPENAI_API_KEY: Optional[str] = None  # From .env
    LLM_PROVIDER: str = "deterministic"   # deterministic | mock | openai | anthropic | gemini | groq
    LLM_MODEL: str = "mock-farm-assistant"
    LLM_API_KEY: Optional[str] = None  # From .env
    GEMINI_API_KEY: Optional[str] = None  # From .env
    GEMINI_MODEL: str = "gemini-2.0-flash"  # Gemini model name
    GROQ_API_KEY: Optional[str] = None  # From .env
    GROQ_MODEL: str = "llama-3.3-70b-versatile"  # Groq model name
    ELEVENLABS_API_KEY: Optional[str] = None  # From .env

    # Email — SendGrid (sendgrid.com)
    SENDGRID_API_KEY: Optional[str] = None
    SENDGRID_FROM_EMAIL: Optional[str] = None  # the verified sender email
    LLM_HISTORY_LIMIT: int = 10  # Number of prior messages to inject into LLM context
    WHISPER_MODEL_SIZE: str = "tiny"  # tiny=Railway-safe, base=better Arabic accuracy

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_value(cls, value: Any) -> Any:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "y", "on", "debug"}:
                return True
            if normalized in {"false", "0", "no", "n", "off", "release"}:
                return False
        return value
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.DATABASE_URL:
            self.DATABASE_URL = (
                f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
                f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
            )
    
    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]


@lru_cache()
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
