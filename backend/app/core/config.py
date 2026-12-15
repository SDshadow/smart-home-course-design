from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment / .env."""

    app_name: str = "Smart Home System"
    api_prefix: str = "/api"

    # 本地开发默认 SQLite，容器通过 DATABASE_URL 切到 PostgreSQL
    database_url: str = "sqlite+aiosqlite:///./smart_home.db"
    database_echo: bool = False

    jwt_secret: str = "dev-secret-0123456789abcdef0123456789abcdef"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    login_max_attempts: int = 5
    login_window_seconds: int = 300
    login_lockout_seconds: int = 300
    login_ip_max_attempts: int = 100
    login_ip_window_seconds: int = 60

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
    ]

    command_timeout_s: float = 3.0
    command_retries: int = 2

    simulator_enabled: bool = True
    automation_enabled: bool = True
    automation_engine_enabled: bool = True
    simulator_failure_rate: float = 0.02
    simulator_tick_s: float = 3.0
    automation_tick_s: float = 5.0
    automation_retry_enabled: bool = True
    automation_max_retries: int = 2
    automation_retry_delay_s: float = 1.0
    history_cleanup_enabled: bool = True
    history_retention_days: int = 30
    history_cleanup_interval_s: int = 21600

    backup_snapshot_enabled: bool = True
    backup_snapshot_interval_s: int = 86400
    backup_snapshot_retention: int = 10

    mqtt_enabled: bool = False
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_base_topic: str = "smarthome"
    mqtt_ha_discovery: bool = True
    mqtt_discovery_prefix: str = "homeassistant"
    mqtt_discovery_import: bool = True
    mqtt_tls: bool = False
    mqtt_ca_cert: str | None = None
    mqtt_certfile: str | None = None
    mqtt_keyfile: str | None = None
    mqtt_bridge_heartbeat_s: float = 30.0

    device_availability_enabled: bool = True
    device_offline_timeout_s: int = 120
    device_availability_check_s: float = 15.0

    sun_latitude: float = 39.9042
    sun_longitude: float = 116.4074
    sun_timezone_offset: float = 8.0

    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"

    # H6.5 Assist safety policy. Empty allow-list = allow every device type.
    assist_allowed_types: list[str] = []
    assist_confirm_types: list[str] = ["socket"]
    assist_confirm_ttl_s: int = 120

    # Offline speech recognition model directory; empty = backend/models/vosk-model-small-cn-0.22
    speech_model_dir: str | None = None

    vacuum_enabled: bool = True
    vacuum_tick_s: float = 0.25
    vacuum_speed_cm_s: float = 300.0

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
