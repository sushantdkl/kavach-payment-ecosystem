"""Settings come from environment variables only."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr
    services: str = "backend-auth,backend-payments"
    log_level: str = "INFO"

    # API
    service_token: SecretStr | None = Field(None, min_length=32)
    host: str = "0.0.0.0"  # noqa: S104 - runs in a container
    port: int = 8100

    # Controller
    namespace: str = "kavach-pay"
    prometheus_url: str = "http://prometheus:9090"
    kubernetes_url: str = "https://kubernetes.default.svc"
    # Cores that all scaled pods together may reserve on this machine.
    budget_cores: float = Field(5.0, gt=0)

    # Trainer
    # Windows ahead. The shortest that covers one measurement, one decision and a pod's start.
    horizon: int = Field(4, ge=1, le=24)
    check_seconds: int = Field(60, ge=5)
    threads: int = Field(1, ge=1, le=8)

    @property
    def names(self) -> list[str]:
        return [name.strip() for name in self.services.split(",") if name.strip()]
