from functools import lru_cache

from backend.src.application.action_service import ActionService
from backend.src.application.audit_service import AuditService
from backend.src.application.banking_transaction_service import (
    BankingTransactionService,
)
from backend.src.application.blocks_service import BlocksService
from backend.src.application.conversations_service import ConversationsService
from backend.src.application.conversations_ws_service import ConversationsWsService
from backend.src.application.experiment_context_service import ExperimentContextService
from backend.src.application.experiment_metrics_service import ExperimentMetricsService
from backend.src.application.experiment_service import ExperimentAssignmentService
from backend.src.application.recommendation_gateway import RecommendationGateway
from backend.src.application.recommendation_service import RecommendationService
from backend.src.application.user_service import UsersService
from backend.src.core.paths import STATIC_DIR
from backend.src.core.settings import settings
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)
from backend.src.domain.interfaces.experiment_metrics_reader_interface import (
    ExperimentMetricsReaderInterface,
)
from backend.src.domain.interfaces.ml_client_interface import MlClientInterface
from backend.src.domain.interfaces.photo_storage_interface import PhotoStorageInterface
from backend.src.domain.interfaces.recommendation_blacklist_cache_interface import (
    RecommendationBlacklistCacheInterface,
)
from backend.src.domain.interfaces.recommendation_gateway_interface import (
    RecommendationGatewayInterface,
)
from backend.src.domain.interfaces.repositories.banking_transaction_repository_interface import (
    BankingTransactionRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.experiment_assignment_repository_interface import (
    ExperimentAssignmentRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.match_experiment_context_repository_interface import (
    MatchExperimentContextRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.recommendation_experiment_context_repository_interface import (
    RecommendationExperimentContextRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.domain.interfaces.transaction_generator_interface import (
    TransactionGeneratorInterface,
)
from backend.src.infra.analytics.clickhouse_event_sink import ClickHouseAnalyticsEventSink
from backend.src.infra.analytics.clickhouse_metrics_reader import (
    ClickHouseExperimentMetricsReader,
)
from backend.src.infra.analytics.noop_event_sink import NoopAnalyticsEventSink
from backend.src.infra.analytics.noop_metrics_reader import NoopExperimentMetricsReader
from backend.src.infra.cache.redis_recommendation_blacklist_cache import (
    RedisRecommendationBlacklistCache,
)
from backend.src.infra.database.repositories.action_repository import ActionRepository
from backend.src.infra.database.repositories.audit_log_repository import AuditLogRepository
from backend.src.infra.database.repositories.banking_transaction_repository import (
    BankingTransactionRepository,
)
from backend.src.infra.database.repositories.block_repository import BlockRepository
from backend.src.infra.database.repositories.conversation_repository import (
    ConversationRepository,
)
from backend.src.infra.database.repositories.experiment_assignment_repository import (
    ExperimentAssignmentRepository,
)
from backend.src.infra.database.repositories.match_experiment_context_repository import (
    MatchExperimentContextRepository,
)
from backend.src.infra.database.repositories.match_repository import MatchRepository
from backend.src.infra.database.repositories.recommendation_experiment_context_repository import (
    RecommendationExperimentContextRepository,
)
from backend.src.infra.database.repositories.recommendation_repository import (
    RecommendationRepository,
)
from backend.src.infra.database.repositories.user_repository import UserRepository
from backend.src.infra.database.session import get_session
from backend.src.infra.ml.client import MlNatsClient
from backend.src.infra.ml.failover_client import MlFailoverClient
from backend.src.infra.ml.fallback_client import MlFallbackClient
from backend.src.infra.utils.hash_creator import HashCreator
from backend.src.infra.utils.local_photo_storage import LocalPhotoStorage
from backend.src.infra.utils.mock_transaction_generator import MockTransactionGenerator
from backend.src.infra.utils.token_creator import TokenCreator
from backend.src.infra.ws.connection_manager import manager
from backend.src.models.banking_transactions import BankingTransaction
from backend.src.models.blocks import Block
from backend.src.models.conversations import Conversation
from backend.src.models.experiment_assignments import ExperimentAssignment
from backend.src.models.matches import Match
from backend.src.models.recommendations import Recommendation
from backend.src.models.user_actions import UserAction
from backend.src.models.users import Users
from fastapi import Depends
from fastapi.requests import Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

bearer_scheme = HTTPBearer(auto_error=False)


def get_user_repository(
    session: AsyncSession = Depends(get_session),
) -> UserRepositoryInterface:
    return UserRepository(session=session, model=Users, read_schema=Users)


def get_banking_transaction_repository(
    session: AsyncSession = Depends(get_session),
) -> BankingTransactionRepositoryInterface:
    return BankingTransactionRepository(
        session=session,
        model=BankingTransaction,
        read_schema=BankingTransaction,
    )


def get_hash_creator() -> HashCreator:
    return HashCreator()


def get_token_creator(
    repo: UserRepositoryInterface = Depends(get_user_repository),
) -> TokenCreator:
    return TokenCreator(secret_key=settings.random_secret, algorithm="HS256", repository=repo)


@lru_cache
def get_transaction_generator() -> TransactionGeneratorInterface:
    return MockTransactionGenerator(
        csv_path=settings.mock_transactions_csv_path,
        window_days=settings.mock_transactions_window_days,
    )


@lru_cache
def get_photo_storage() -> PhotoStorageInterface:
    return LocalPhotoStorage(root_dir=STATIC_DIR, base_url_prefix="/static")


@lru_cache
def get_redis_blacklist_cache() -> RecommendationBlacklistCacheInterface:
    client = Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        db=settings.redis_db,
        password=settings.redis_password or None,
        decode_responses=True,
    )
    return RedisRecommendationBlacklistCache(
        client=client,
        key_prefix=settings.redis_blacklist_key_prefix,
        default_ttl_seconds=settings.redis_blacklist_ttl_seconds,
    )


@lru_cache
def get_nats_ml_client() -> MlClientInterface:
    return MlNatsClient(
        nats_url=settings.ml_nats_url or "",
        transactions_subject=settings.ml_transactions_subject,
        interactions_subject=settings.ml_interactions_subject,
        recommendations_subject=settings.ml_recommendations_subject,
        request_timeout_seconds=settings.ml_request_timeout_seconds,
        request_max_attempts=settings.ml_request_max_attempts,
        request_retry_delay_seconds=settings.ml_request_retry_delay_seconds,
    )


def get_primary_ml_client() -> MlClientInterface:
    return get_nats_ml_client()


def get_fallback_ml_client(
    session: AsyncSession = Depends(get_session),
    blacklist_cache: RecommendationBlacklistCacheInterface = Depends(get_redis_blacklist_cache),
) -> MlClientInterface:
    return MlFallbackClient(
        session=session,
        recommendation_blacklist_cache=blacklist_cache,
    )


def get_resilient_ml_client(
    fallback_client: MlClientInterface = Depends(get_fallback_ml_client),
) -> MlClientInterface:
    if not settings.ml_nats_url:
        return fallback_client

    return MlFailoverClient(
        primary=get_primary_ml_client(),
        fallback=fallback_client,
    )


@lru_cache
def get_analytics_event_sink() -> AnalyticsEventSinkInterface:
    if not settings.clickhouse_enabled:
        return NoopAnalyticsEventSink()

    return ClickHouseAnalyticsEventSink(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        database=settings.clickhouse_database,
        user=settings.clickhouse_user,
        password=settings.clickhouse_password,
        table=settings.clickhouse_events_table,
        secure=settings.clickhouse_secure,
        timeout_seconds=settings.clickhouse_timeout_seconds,
    )


@lru_cache
def get_experiment_metrics_reader() -> ExperimentMetricsReaderInterface:
    if not settings.clickhouse_enabled:
        return NoopExperimentMetricsReader()

    return ClickHouseExperimentMetricsReader(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        database=settings.clickhouse_database,
        user=settings.clickhouse_user,
        password=settings.clickhouse_password,
        table=settings.clickhouse_events_table,
        secure=settings.clickhouse_secure,
        timeout_seconds=settings.clickhouse_timeout_seconds,
    )


def get_experiment_assignment_repository(
    session: AsyncSession = Depends(get_session),
) -> ExperimentAssignmentRepositoryInterface:
    return ExperimentAssignmentRepository(
        session=session,
        model=ExperimentAssignment,
        read_schema=ExperimentAssignment,
    )


def get_recommendation_experiment_context_repository(
    session: AsyncSession = Depends(get_session),
) -> RecommendationExperimentContextRepositoryInterface:
    return RecommendationExperimentContextRepository(session=session)


def get_match_experiment_context_repository(
    session: AsyncSession = Depends(get_session),
) -> MatchExperimentContextRepositoryInterface:
    return MatchExperimentContextRepository(session=session)


def get_experiment_context_service(
    recommendation_context_repository: RecommendationExperimentContextRepositoryInterface = Depends(
        get_recommendation_experiment_context_repository
    ),
    match_context_repository: MatchExperimentContextRepositoryInterface = Depends(
        get_match_experiment_context_repository
    ),
) -> ExperimentContextService:
    return ExperimentContextService(
        recommendation_context_repository=recommendation_context_repository,
        match_context_repository=match_context_repository,
    )


def get_experiment_assignment_service(
    repository: ExperimentAssignmentRepositoryInterface = Depends(
        get_experiment_assignment_repository
    ),
    analytics_sink: AnalyticsEventSinkInterface = Depends(get_analytics_event_sink),
) -> ExperimentAssignmentService:
    return ExperimentAssignmentService(
        repository=repository,
        analytics_sink=analytics_sink,
        experiment_key=settings.recommendation_experiment_key,
        ml_rollout_percent=settings.recommendation_ml_rollout_percent,
        salt=settings.recommendation_experiment_salt,
    )


def get_recommendation_gateway(
    primary_client: MlClientInterface = Depends(get_resilient_ml_client),
    fallback_client: MlClientInterface = Depends(get_fallback_ml_client),
    experiment_assignment_service: ExperimentAssignmentService = Depends(
        get_experiment_assignment_service
    ),
) -> RecommendationGatewayInterface:
    return RecommendationGateway(
        primary_client=primary_client,
        fallback_client=fallback_client,
        experiment_assignment_service=experiment_assignment_service,
        ml_model_version=settings.ml_model_version,
    )


def get_experiment_metrics_service(
    reader: ExperimentMetricsReaderInterface = Depends(get_experiment_metrics_reader),
) -> ExperimentMetricsService:
    return ExperimentMetricsService(reader=reader)


def get_ml_client(
    ml_client: MlClientInterface = Depends(get_resilient_ml_client),
) -> MlClientInterface:
    return ml_client


def get_banking_transaction_service(
    repo: BankingTransactionRepositoryInterface = Depends(get_banking_transaction_repository),
    user_repo: UserRepositoryInterface = Depends(get_user_repository),
    ml_client: MlClientInterface = Depends(get_ml_client),
) -> BankingTransactionService:
    return BankingTransactionService(repo, user_repo, ml_client)


def get_audit_log_repository(
    session: AsyncSession = Depends(get_session),
) -> AuditLogRepository:
    return AuditLogRepository(session=session)


def get_audit_service(
    repo: AuditLogRepository = Depends(get_audit_log_repository),
) -> AuditService:
    return AuditService(repository=repo)


def get_user_service(
    token_creator: TokenCreator = Depends(get_token_creator),
    hash_creator: HashCreator = Depends(get_hash_creator),
    repo: UserRepositoryInterface = Depends(get_user_repository),
    transaction_repo: BankingTransactionRepositoryInterface = Depends(
        get_banking_transaction_repository
    ),
    transaction_generator: TransactionGeneratorInterface = Depends(get_transaction_generator),
    photo_storage: PhotoStorageInterface = Depends(get_photo_storage),
    ml_client: MlClientInterface = Depends(get_ml_client),
    audit_service: AuditService = Depends(get_audit_service),
) -> UsersService:
    return UsersService(
        repo,
        token_creator,
        hash_creator,
        transaction_repo,
        transaction_generator,
        photo_storage,
        ml_client,
        audit_service=audit_service,
    )


def get_block_repository(
    session: AsyncSession = Depends(get_session),
) -> BlockRepository:
    return BlockRepository(session=session, model=Block, read_schema=Block)


def get_conversation_repository(
    session: AsyncSession = Depends(get_session),
) -> ConversationRepository:
    return ConversationRepository(
        session=session,
        model=Conversation,
        read_schema=Conversation,
    )


def get_blocks_service(
    block_repository: BlockRepository = Depends(get_block_repository),
    user_repository: UserRepository = Depends(get_user_repository),
    analytics_sink: AnalyticsEventSinkInterface = Depends(get_analytics_event_sink),
    experiment_assignment_service: ExperimentAssignmentService = Depends(
        get_experiment_assignment_service
    ),
    audit_service: AuditService = Depends(get_audit_service),
) -> BlocksService:
    return BlocksService(
        block_repository=block_repository,
        user_repository=user_repository,
        analytics_sink=analytics_sink,
        experiment_assignment_service=experiment_assignment_service,
        audit_service=audit_service,
    )


def get_conversations_service(
    repository: ConversationRepository = Depends(get_conversation_repository),
    user_repository: UserRepository = Depends(get_user_repository),
    analytics_sink: AnalyticsEventSinkInterface = Depends(get_analytics_event_sink),
    experiment_context_service: ExperimentContextService = Depends(get_experiment_context_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> ConversationsService:
    return ConversationsService(
        repository=repository,
        user_repository=user_repository,
        connection_manager=manager,
        analytics_sink=analytics_sink,
        experiment_context_service=experiment_context_service,
        audit_service=audit_service,
    )


def get_action_repository(
    session: AsyncSession = Depends(get_session),
) -> ActionRepository:
    return ActionRepository(session=session, model=UserAction, read_schema=UserAction)


def get_match_repository(
    session: AsyncSession = Depends(get_session),
) -> MatchRepository:
    return MatchRepository(session=session, model=Match, read_schema=Match)


def get_recommendation_repository(
    session: AsyncSession = Depends(get_session),
) -> RecommendationRepository:
    return RecommendationRepository(
        session=session,
        model=Recommendation,
        read_schema=Recommendation,
    )


def get_recommendation_service(
    recommendation_repo: RecommendationRepository = Depends(get_recommendation_repository),
    block_repo: BlockRepository = Depends(get_block_repository),
    ml_client: MlClientInterface = Depends(get_ml_client),
    fallback_ml_client: MlClientInterface = Depends(get_fallback_ml_client),
    user_repo: UserRepository = Depends(get_user_repository),
    recommendation_gateway: RecommendationGatewayInterface = Depends(get_recommendation_gateway),
    analytics_sink: AnalyticsEventSinkInterface = Depends(get_analytics_event_sink),
    experiment_context_service: ExperimentContextService = Depends(get_experiment_context_service),
    transaction_repo: BankingTransactionRepositoryInterface = Depends(
        get_banking_transaction_repository
    ),
    action_repo: ActionRepository = Depends(get_action_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> RecommendationService:
    return RecommendationService(
        recommendation_repo=recommendation_repo,
        block_repo=block_repo,
        ml_client=ml_client,
        fallback_ml_client=fallback_ml_client,
        user_repo=user_repo,
        transaction_repo=transaction_repo,
        action_repo=action_repo,
        recommendation_gateway=recommendation_gateway,
        analytics_sink=analytics_sink,
        experiment_context_service=experiment_context_service,
        audit_service=audit_service,
    )


def get_action_service(
    action_repo: ActionRepository = Depends(get_action_repository),
    match_repo: MatchRepository = Depends(get_match_repository),
    recommendation_repo: RecommendationRepository = Depends(get_recommendation_repository),
    block_repo: BlockRepository = Depends(get_block_repository),
    conversation_repo: ConversationRepository = Depends(get_conversation_repository),
    user_repo: UserRepository = Depends(get_user_repository),
    transaction_repo: BankingTransactionRepositoryInterface = Depends(
        get_banking_transaction_repository
    ),
    ml_client: MlClientInterface = Depends(get_ml_client),
    blacklist_cache: RecommendationBlacklistCacheInterface = Depends(get_redis_blacklist_cache),
    analytics_sink: AnalyticsEventSinkInterface = Depends(get_analytics_event_sink),
    experiment_context_service: ExperimentContextService = Depends(get_experiment_context_service),
    experiment_assignment_service: ExperimentAssignmentService = Depends(
        get_experiment_assignment_service
    ),
    audit_service: AuditService = Depends(get_audit_service),
) -> ActionService:
    return ActionService(
        action_repo=action_repo,
        match_repo=match_repo,
        recommendation_repo=recommendation_repo,
        block_repo=block_repo,
        conversation_repo=conversation_repo,
        user_repo=user_repo,
        transaction_repo=transaction_repo,
        ml_client=ml_client,
        recommendation_blacklist_cache=blacklist_cache,
        analytics_sink=analytics_sink,
        experiment_context_service=experiment_context_service,
        experiment_assignment_service=experiment_assignment_service,
        audit_service=audit_service,
    )


def get_conversations_ws_service(
    conversations_service: ConversationsService = Depends(get_conversations_service),
    token_creator: TokenCreator = Depends(get_token_creator),
) -> ConversationsWsService:
    return ConversationsWsService(
        conversations_service=conversations_service,
        token_creator=token_creator,
    )


def get_token(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> str:
    if credentials is None:
        from backend.src.domain.exceptions import UnauthorizedError

        raise UnauthorizedError()
    return credentials.credentials


async def get_user_id(
    request: Request,
    token: str = Depends(get_token),
    token_creator: TokenCreator = Depends(get_token_creator),
):
    user_id = await token_creator.verify_access_token(token)
    request.state.user_id = user_id
    return user_id


async def get_current_user(
    token: str = Depends(get_token),
    token_creator: TokenCreator = Depends(get_token_creator),
    repo: UserRepositoryInterface = Depends(get_user_repository),
) -> Users:
    user_id = await token_creator.verify_access_token(token)
    return await repo.get(user_id)


# Временнo отключено вместе с рольовой моделью доступа.
# def require_roles(allowed_roles: list[str]):
#     async def dependency(current_user: Users = Depends(get_current_user)) -> Users:
#         authorize_roles(current_user, allowed_roles)
#         return current_user
#
#     return dependency
