"""Only read known environment keys and Docker secrets."""

import os
import re
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from src.adapters.writers import real_enabled


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    # production is the public site. It serves guests as test does, but over HTTPS only. main.py
    # says what else it asks for before it lets accounts and the shop in.
    environment: Literal["local", "test", "production"]
    build: str = Field(pattern="^[a-f0-9]{40}$")
    db_host: str = Field(min_length=1)
    redis_host: str = Field(min_length=1)
    pool_size: int = Field(ge=1, le=50)
    max_overflow: int = Field(ge=0, le=50)
    timeout: float = Field(gt=0, le=2)
    worker_enabled: bool = False
    chart_enabled: bool = True
    dev_http_enabled: bool = False
    writer_enabled: bool = False
    shop_enabled: bool = False
    # A button of the customer counts as the transfer. No money moves.
    shop_pretend: bool = False
    reports_enabled: bool = False
    mail_enabled: bool = False
    api: SecretStr
    redis: SecretStr
    status_admin: SecretStr
    status_viewer: SecretStr

    @classmethod
    def load(cls) -> Self:
        path = Path(os.getenv("SECRETS_DIR", "/run/secrets"))

        def secret(key: str) -> SecretStr:
            try:
                raw = (path / key).read_bytes()
            except OSError:
                raise ValueError(f"Missing secret: {key}") from None
            if not re.fullmatch(rb"[a-f0-9]{64}\n?", raw):
                raise ValueError(f"Invalid secret: {key}")
            return SecretStr(raw.decode("ascii").strip())

        worker_flag = os.getenv("WORKER_ENABLED", "0")
        if worker_flag not in {"0", "1"}:
            raise ValueError("Invalid WORKER_ENABLED")
        chart_flag = os.getenv("CHART_ENABLED", "1")
        if chart_flag not in {"0", "1"}:
            raise ValueError("Invalid CHART_ENABLED")
        dev_http = os.getenv("DEV_HTTP_ENABLED", "0")
        if dev_http not in {"0", "1"}:
            raise ValueError("Invalid DEV_HTTP_ENABLED")
        shop_flag = os.getenv("SHOP_ENABLED", "0")
        if shop_flag not in {"0", "1"}:
            raise ValueError("Invalid SHOP_ENABLED")
        switches = {}
        for name in ("REPORTS_ENABLED", "MAIL_ENABLED", "SHOP_PRETEND"):
            flag = os.getenv(name, "0")
            if flag not in {"0", "1"}:
                raise ValueError(f"Invalid {name}")
            switches[name.lower()] = flag == "1"
        cfg = cls.model_validate(
            {
                "environment": os.getenv("APP_ENV", "local"),
                "build": os.getenv("BUILD_SHA", ""),
                "db_host": os.getenv("DB_HOST", "postgres"),
                "redis_host": os.getenv("REDIS_HOST", "redis"),
                "pool_size": os.getenv("DB_POOL_SIZE", "5"),
                "max_overflow": os.getenv("DB_MAX_OVERFLOW", "5"),
                "timeout": os.getenv("HEALTH_TIMEOUT_SECONDS", "1.7"),
                "worker_enabled": worker_flag == "1",
                "chart_enabled": chart_flag == "1",
                "dev_http_enabled": dev_http == "1",
                "writer_enabled": real_enabled(),
                "shop_enabled": shop_flag == "1",
                **switches,
                **{k: secret(k) for k in ("api", "redis", "status_admin", "status_viewer")},
            }
        )
        if len({cfg.api, cfg.redis, cfg.status_admin, cfg.status_viewer}) != 4:
            raise ValueError("Secrets must be distinct")
        if cfg.environment == "production" and cfg.dev_http_enabled:
            raise ValueError("DEV_HTTP_ENABLED is for local development")
        return cfg
