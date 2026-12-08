from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Deployment settings from .env. Business settings (hours, name...) live in the
    database and are edited in the admin panel, see business.py."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: str = "gemini"  # "openai" | "gemini"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Industry template loaded on first start: salon, clinic, restaurant, gym or repair.
    # Everything it sets can be changed later in the admin panel.
    starter_template: str = "salon"
    business_timezone: str = "UTC"
    database_url: str = "sqlite:///./chatbot.db"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_per_minute: int = 30

    # First admin account, created on startup if no admin exists yet.
    admin_email: str = "admin@example.com"
    admin_password: str = "admin123"
    admin_name: str = "Owner"
    admin_session_hours: int = 12
    # Shows the demo login on the sign-in page. Turn off for a real deployment.
    demo_mode: bool = True

    # Email (optional). Without SMTP_HOST, emails are skipped and only logged.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True

    # Agent behaviour
    max_tool_rounds: int = 6
    history_messages: int = 30
    max_user_message_chars: int = 2000

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
