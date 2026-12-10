from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    APP_NAME: str = "LawLens AI API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./lawlens.db"
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_BYTES: int = 25 * 1024 * 1024  # 25 MB

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:3b"
    OLLAMA_FALLBACK_MODEL: str = "qwen2.5:7b"
    OLLAMA_KEEP_ALIVE: str = "30m"
    OLLAMA_TEMPERATURE: float = 0.05
    OLLAMA_MAX_OUTPUT_TOKENS: int = 1200
    OLLAMA_MAX_CTX: int = 16384
    OLLAMA_TIMEOUT_SECONDS: float = 300.0
    ANALYSIS_CHUNK_MAX_CHARS: int = 6000

    TESSERACT_CMD: str | None = None
    OCR_DPI: int = 300
    OCR_TIMEOUT_SECONDS: float = 45.0
    OCR_LANGUAGE: str = "eng"

    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
