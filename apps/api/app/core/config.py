"""Application configuration loaded from environment variables.

Owns runtime settings via pydantic-settings; must not contain business logic or secrets.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the SBR API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://sbr:sbr@localhost:5432/sbr"
    raw_store_path: str = "./raw_store"
    report_store_path: str = "./reports"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"


settings = Settings()
