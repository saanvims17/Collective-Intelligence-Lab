
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


# Absolute path to the backend directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Location of the environment file
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):

    # Application
    APP_NAME: str = "Collective Intelligence Lab"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    # LLM API keys
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""

    # Model configuration
    DEFAULT_MODEL: str = "gpt-4o-mini"
    ALTERNATIVE_MODEL: str = "gemini/gemini-2.5-flash-lite"

    # Agent execution
    MAX_CONCURRENT_AGENTS: int = 5
    REQUEST_TIMEOUT: int = 60

    # Database
    DATABASE_PATH: str = str(
        BASE_DIR / "data" / "collective_lab.db"
    )

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


# Create one reusable settings instance
settings = Settings()
