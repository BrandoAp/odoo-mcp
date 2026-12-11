from pathlib import Path

from pydantic import HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: MCP clients start the server from a working directory we don't control,
# so the .env is looked up next to pyproject.toml as well as in the cwd.
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    odoo_url: HttpUrl
    odoo_db: str
    odoo_username: str
    odoo_api_key: SecretStr
    log_level: str = "INFO"
