"""
Application configuration loaded from environment variables / .env file.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralised application settings with sensible defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    # PlantUML server base URL (no trailing slash)
    plantuml_server: str = "https://www.plantuml.com/plantuml"

    # spaCy model identifier
    spacy_model: str = "en_core_web_sm"

    # Server binding
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # Logging
    log_level: str = "INFO"


# Singleton – import this wherever settings are needed.
settings = Settings()
