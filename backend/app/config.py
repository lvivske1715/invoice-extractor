from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str = "postgresql+psycopg://invoice:invoice@localhost:55432/invoice"
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    storage_dir: Path = Path("data/documents")
    max_upload_mb: int = 20
    llm_timeout_s: float = 60.0
    llm_max_attempts: int = 3
    llm_retry_delay_s: float = 1.0
    llm_max_input_chars: int = 50_000
    max_email_mb: int = 40
    worker_poll_interval_s: float = 5.0
    imap_host: str = ""
    imap_port: int = 993
    imap_ssl: bool = True
    imap_user: str = ""
    imap_password: str = ""
    imap_folder: str = "INBOX"
    imap_poll_interval_s: float = 60.0
    imap_timeout_s: float = 30.0


settings = Settings()
