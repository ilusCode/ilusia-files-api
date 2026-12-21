"""Settings, from environment variables and, in the container, from Docker secrets."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SECRETS_DIR = Path("/run/secrets")
MEBIBYTE = 1024 * 1024


class Settings(BaseSettings):
    """What the API needs; each field is read from the variable of the same name, in capitals."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        # Docker secrets: one file per field, such as /run/secrets/infisical_client_secret.
        secrets_dir=SECRETS_DIR if SECRETS_DIR.is_dir() else None,
    )

    # The database can be given directly, which is handy outside the container...
    mongodb_uri: SecretStr | None = None
    # ...and so can the key the Ilusia service sends with each request; without either, both are
    # read from Infisical, its INTERNAL_API_KEY secret.
    internal_api_key: SecretStr | None = None
    # ...or read from Infisical, where the store keeps it, with a machine identity.
    infisical_domain: str | None = None
    infisical_project_id: str | None = None
    infisical_env: str = "dev"
    infisical_client_id: SecretStr | None = None
    infisical_client_secret: SecretStr | None = None

    files_collection: str = "files"
    # The app's collections the cleanup reads: the photos of each product, and the revision.
    images_collection: str = "images"
    state_collection: str = "state"
    # Hours between cleanups of the photos no product uses; the first is on start. 0 turns it off.
    cleanup_hours: float = 24
    max_file_size: int = 10 * MEBIBYTE
    # Only requests addressed to these names are served.
    allowed_hosts: list[str] = ["localhost", "127.0.0.1"]
    # How long to wait before stopping when it cannot start, so restarts do not try a wrong key
    # again and again: Infisical locks it for a while after several tries.
    startup_retry_seconds: float = 60
    # The interactive documentation at /docs, off unless asked for.
    enable_docs: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
