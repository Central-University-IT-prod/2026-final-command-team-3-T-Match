from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    admin_email: str
    admin_fullname: str
    admin_password: str
    server_address: str = "0.0.0.0:8080"
    db_host: str
    db_port: str
    db_name: str
    db_user: str
    db_password: str
    random_secret: str
    drop_db_on_startup: bool = False

    access_token_ttl_seconds: int = 60 * 15
    refresh_token_ttl_seconds: int = 60 * 60 * 24 * 7
    refresh_cookie_name: str = "refresh_token"
    refresh_cookie_path: str = "/api/v1/auth"
    refresh_cookie_secure: bool = False
    refresh_cookie_samesite: str = Field(default="lax")
    mock_transactions_csv_path: str | None = None
    mock_transactions_count: int = 50
    mock_transactions_window_days: int = 60
    user_photo_max_size_bytes: int = 104857600
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str | None = None
    redis_blacklist_key_prefix: str = "recommendation:blacklist"
    redis_blacklist_ttl_seconds: int = 60 * 60 * 24 * 3
    ml_nats_url: str | None = Field(default=None, alias="NATS_URL")
    ml_transactions_subject: str = "ml.transactions.process"
    ml_interactions_subject: str = "ml.interactions.update"
    ml_recommendations_subject: str = "ml.recommendations.get"
    ml_request_timeout_seconds: float = 5.0
    ml_request_max_attempts: int = 5
    ml_request_retry_delay_seconds: float = 0.25
    ml_model_version: str = "ml-service"
    recommendation_experiment_key: str = "recommendation_ranker_v1"
    recommendation_ml_rollout_percent: int = 50
    recommendation_experiment_salt: str = Field(default="recommendation-ranker-salt")
    clickhouse_enabled: bool = False
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_database: str = "analytics"
    clickhouse_user: str = "analytics"
    clickhouse_password: str = "analytics"
    clickhouse_secure: bool = False
    clickhouse_events_table: str = "analytics_events"
    clickhouse_timeout_seconds: float = 3.0


settings = Settings()
