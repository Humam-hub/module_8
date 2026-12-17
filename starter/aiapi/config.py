"""Settings: every value comes from environment variables (or a .env file) and is validated at start-up."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent  # the project folder (one level above aiapi/)


class Settings(BaseSettings):
    """All configuration in one typed object. Defaults are safe for learning, NOT for production."""

    app_name: str = "Orbit Docs AI API"  # shown in /docs and /health
    version: str = "1.0.0"  # API version reported by /health
    llm_provider: str = "local"  # local (offline mock) | azure | openai

    database_url: str = f"sqlite:///{BASE_DIR / 'data' / 'app.db'}"  # where the data lives
    docs_dir: Path = BASE_DIR / "data" / "docs"  # the company documents we search
    upload_dir: Path = BASE_DIR / "data" / "uploads"  # where uploaded files are saved
    max_upload_bytes: int = 200_000  # largest allowed upload (about 200 KB)
    allowed_extensions: tuple[str, ...] = (".md", ".txt")  # only these file types

    # Demo credentials. In real life these come from the environment or a secret store.
    api_keys: dict[str, str] = {"demo-reader": "demo-key-123", "demo-editor": "demo-key-456", "demo-admin": "demo-key-789"}  # caller name -> key
    api_roles: dict[str, str] = {"demo-reader": "reader", "demo-editor": "editor", "demo-admin": "admin"}  # caller name -> role
    jwt_secret: str = "dev-only-secret-change-me-please-32-bytes"  # signing secret for tokens (override in .env)
    jwt_minutes: int = 30  # how long a token stays valid

    rate_limit_per_minute: int = 30  # requests per caller per minute
    max_body_bytes: int = 1_000_000  # biggest request body we accept (about 1 MB)
    provider_timeout_seconds: float = 5.0  # longest wait for the model
    provider_retries: int = 2  # how many times to try the provider
    report_delay_seconds: float = 0.2  # simulated work time for report jobs
    cors_origins: list[str] = ["http://localhost:8501"]  # websites allowed to call us from a browser

    azure_openai_endpoint: str = ""  # only used when llm_provider = azure
    azure_openai_api_key: str = ""  # keep this in .env, never in code
    azure_openai_deployment: str = ""  # your chat deployment name

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")  # read .env, ignore unknown names


def get_settings() -> Settings:
    """Create settings (a function, so tests can override it)."""
    return Settings()
