from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    nats_url: str
    qdrant_url: str
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str | None = None
    redis_blacklist_key_prefix: str = "recommendation:blacklist"

    #model_path: str = Field(default="ml/data/model.onnx")
    model_path: str = Field(default="data/model.onnx")
    collection_name: str = Field(default="users")
    embed_dim: int = Field(default=196)
    max_seq_len: int = Field(default=50)
    max_char_len: int = Field(default=35)
    candidate_pool_limit: int = Field(default=100)
    drift_monitor_enabled: bool = Field(default=True)
    drift_snapshot_dir: str = Field(default="data/drift")
    drift_flush_interval_seconds: int = Field(default=300)
    model_version: str = Field(default="")

    jetstream_stream_name: str = Field(default="ML_EVENTS")
    dedup_bucket_name: str = Field(default="ml_event_dedup")
    transactions_subject: str = Field(default="ml.transactions.process")
    interactions_subject: str = Field(default="ml.interactions.update")
    recommendations_subject: str = Field(default="ml.recommendations.get")
    transactions_durable: str = Field(default="ml-transactions-worker")
    interactions_durable: str = Field(default="ml-interactions-worker")


settings = Settings()
