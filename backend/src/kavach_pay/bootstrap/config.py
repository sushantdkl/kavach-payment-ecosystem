"""Settings come from environment variables only, so every run can record them."""

import socket
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Service = Literal["all", "auth", "payments"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which routes this process serves. One image runs as either service, or as both on a laptop.
    service: Service = "all"

    database_url: SecretStr
    db_pool_size: int = Field(5, ge=1, le=50)
    db_timeout_seconds: float = Field(5.0, gt=0)

    # Ed25519 private key in PEM form: the text itself, or a path to it.
    jwt_private_key: SecretStr | None = None
    jwt_private_key_file: Path | None = None
    jwt_issuer: str = "kavach-pay"
    jwt_audience: str = "kavach"
    access_token_seconds: int = Field(600, ge=60, le=900)
    session_days: int = Field(30, ge=1, le=90)
    session_idle_hours: int = Field(12, ge=1, le=720)  # without a visit; then a new sign-in
    device_days: int = Field(90, ge=1, le=365)  # a browser that may sign in with the PIN

    # OWASP's stated minimum for Argon2id. Tests may not lower these in production.
    argon2_memory_kib: int = Field(19456, ge=8)
    argon2_iterations: int = Field(2, ge=1)
    argon2_lanes: int = Field(1, ge=1)
    # Hashes running at once. Each one holds argon2_memory_kib of memory.
    hash_concurrency: int = Field(2, ge=1, le=16)

    # Same values for every scaling strategy; recorded with each run.
    login_attempts_per_account: int = Field(10, ge=1)
    login_attempts_per_address: int = Field(100, ge=1)
    registrations_per_address: int = Field(20, ge=1)
    rate_window_seconds: int = Field(900, ge=1)
    trust_forwarded_for: bool = False

    recipient_lookups: int = Field(60, ge=1)

    # Signs webhooks. Needed only by processes that show or use webhook secrets.
    webhook_key: SecretStr = Field(min_length=32)
    # Mixed into every PIN before it is hashed. Without it all PINs must be set again.
    pin_key: SecretStr = Field(min_length=32)
    webhook_allow_private: bool = False  # true only on a laptop
    website_url: str = "http://localhost:3000"

    max_in_flight: int = Field(64, ge=1)
    request_timeout_seconds: float = Field(10.0, gt=0)
    max_body_bytes: int = Field(16_384, ge=1024)

    host: str = "0.0.0.0"  # noqa: S104 - runs in a container
    port: int = 8000
    ops_port: int = 9000
    log_level: str = "INFO"
    pod_name: str = Field(default_factory=socket.gethostname)
    # Raw observations kept in memory for Kavach to collect. About 200 bytes each.
    observation_buffer: int = Field(20_000, ge=100, le=200_000)

    @model_validator(mode="after")
    def _one_key_source(self) -> "Settings":
        if bool(self.jwt_private_key) == bool(self.jwt_private_key_file):
            raise ValueError("set exactly one of JWT_PRIVATE_KEY and JWT_PRIVATE_KEY_FILE")
        return self

    def private_key_pem(self) -> bytes:
        if self.jwt_private_key_file:
            return self.jwt_private_key_file.read_bytes()
        assert self.jwt_private_key is not None  # noqa: S101 - guaranteed by the validator
        return self.jwt_private_key.get_secret_value().replace("\\n", "\n").encode()


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
