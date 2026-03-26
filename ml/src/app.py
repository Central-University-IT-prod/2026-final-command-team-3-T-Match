from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from pathlib import Path

from nats.aio.client import Client as NATS
from qdrant_client import AsyncQdrantClient
from redis.asyncio import Redis

from .core.settings import settings
from .dedupe import JetStreamEventDeduplicator
from .drift_monitor import ServiceDriftMonitor
from .embedding import OnnxEmbeddingModel
from .model_contract import load_runtime_model_contract
from .nats_transport import NatsMlTransport, ensure_dedup_bucket, ensure_stream
from .preprocessing import DataPreprocessor
from .qdrant_store import QdrantUserStore
from .redis_blacklist_store import RedisRecommendationBlacklistStore
from .service import MLWorker
from .tokenizer import CharTokenizer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


class DisabledEmbeddingModel:
    def __init__(self, detail: str) -> None:
        self.detail = detail

    def encode(self, onnx_inputs):
        raise RuntimeError(self.detail)


@dataclass(slots=True)
class AppRuntime:
    transport: NatsMlTransport
    nc: NATS
    redis_client: Redis
    drift_monitor: ServiceDriftMonitor | None = None
    drift_flush_task: asyncio.Task | None = None


def resolve_model_version() -> str:
    if settings.model_version:
        return settings.model_version
    return Path(settings.model_path).stem


async def run_drift_flush_loop(
    drift_monitor: ServiceDriftMonitor,
    *,
    interval_seconds: int,
) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        input_path, quality_path = drift_monitor.flush()
        logger.info("Drift snapshots flushed to %s and %s", input_path, quality_path)


async def build_app() -> AppRuntime:
    model_contract = load_runtime_model_contract(settings.model_path)
    tokenizer = CharTokenizer()
    preprocessor = DataPreprocessor(
        tokenizer=tokenizer,
        max_seq_len=settings.max_seq_len,
        max_char_len=settings.max_char_len,
        max_cat_id=model_contract.max_cat_id,
        month_pad_id=model_contract.month_pad_id,
    )
    drift_monitor = (
        ServiceDriftMonitor(
            model_version=resolve_model_version(),
            snapshot_dir=settings.drift_snapshot_dir,
        )
        if settings.drift_monitor_enabled
        else None
    )
    startup_errors: list[str] = []
    try:
        embedding_model = OnnxEmbeddingModel(settings.model_path)
    except Exception as exc:
        detail = f"embedding model init failed: {exc}"
        logger.exception(detail)
        startup_errors.append(detail)
        embedding_model = DisabledEmbeddingModel(detail)
    qdrant_store = QdrantUserStore(
        AsyncQdrantClient(url=settings.qdrant_url),
        collection_name=settings.collection_name,
        vector_size=settings.embed_dim,
    )
    try:
        await qdrant_store.ensure_collection()
    except Exception as exc:
        detail = f"vector store init failed: {exc}"
        logger.exception(detail)
        startup_errors.append(detail)
    redis_client = Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        db=settings.redis_db,
        password=settings.redis_password or None,
        decode_responses=True,
    )
    blacklist_store = RedisRecommendationBlacklistStore(
        redis_client,
        key_prefix=settings.redis_blacklist_key_prefix,
    )

    nc = NATS()
    await nc.connect(settings.nats_url)
    js = nc.jetstream()
    await ensure_stream(
        js,
        stream_name=settings.jetstream_stream_name,
        subjects=[settings.transactions_subject, settings.interactions_subject],
    )
    dedup_bucket = await ensure_dedup_bucket(js, bucket_name=settings.dedup_bucket_name)
    worker = MLWorker(
        preprocessor=preprocessor,
        embedding_model=embedding_model,
        vector_store=qdrant_store,
        deduplicator=JetStreamEventDeduplicator(dedup_bucket),
        recommendation_blacklist_store=blacklist_store,
        drift_monitor=drift_monitor,
        candidate_pool_limit=settings.candidate_pool_limit,
        available=not startup_errors,
        availability_detail="; ".join(startup_errors) if startup_errors else None,
    )

    transport = NatsMlTransport(
        nc=nc,
        js=js,
        worker=worker,
        transactions_subject=settings.transactions_subject,
        interactions_subject=settings.interactions_subject,
        recommendations_subject=settings.recommendations_subject,
        transactions_durable=settings.transactions_durable,
        interactions_durable=settings.interactions_durable,
        stream_name=settings.jetstream_stream_name,
    )
    await transport.subscribe()
    logger.info("ML worker subscribed to NATS subjects and ready")
    drift_flush_task = None
    if drift_monitor is not None:
        drift_flush_task = asyncio.create_task(
            run_drift_flush_loop(
                drift_monitor,
                interval_seconds=settings.drift_flush_interval_seconds,
            )
        )
    return AppRuntime(
        transport=transport,
        nc=nc,
        redis_client=redis_client,
        drift_monitor=drift_monitor,
        drift_flush_task=drift_flush_task,
    )


async def main() -> None:
    runtime = await build_app()
    try:
        await asyncio.Future()
    finally:
        if runtime.drift_flush_task is not None:
            runtime.drift_flush_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await runtime.drift_flush_task
        if runtime.drift_monitor is not None:
            runtime.drift_monitor.flush()
        del runtime.transport
        await runtime.nc.drain()
        await runtime.redis_client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
