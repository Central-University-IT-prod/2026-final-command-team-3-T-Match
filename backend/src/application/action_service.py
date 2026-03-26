from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from backend.src.application.experiment_context_service import ExperimentContextService
from backend.src.application.experiment_service import ExperimentAssignmentService
from backend.src.application.recommendation_explanations import extract_user_interests
from backend.src.domain.analytics import AnalyticsEvent, AnalyticsEventType
from backend.src.domain.exceptions import (
    BadRequestError,
    ConflictError,
    EntityAlreadyExistsError,
)
from backend.src.domain.experiments import ExperimentContext
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)
from backend.src.domain.interfaces.ml_client_interface import MlClientInterface
from backend.src.domain.interfaces.recommendation_blacklist_cache_interface import (
    RecommendationBlacklistCacheInterface,
)
from backend.src.domain.interfaces.repositories.action_repository_interface import (
    ActionRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.banking_transaction_repository_interface import (
    BankingTransactionRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.block_repository_interface import (
    BlockRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.conversation_repository_interface import (
    ConversationRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.match_repository_interface import (
    MatchRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.recommendation_repository_interface import (
    RecommendationRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.models.audit_log import AuditAction
from backend.src.models.conversations import Conversation
from backend.src.models.matches import Match
from backend.src.models.recommendations import RecommendationStatus

if TYPE_CHECKING:
    from backend.src.application.audit_service import AuditService
from backend.src.models.user_actions import ActionType, UserAction
from backend.src.schemas.actions import (
    ActionCreate,
    ActionDirection,
    ActionHistoryItem,
    ActionHistoryResponse,
    ActionResponse,
    ActionUserPreview,
    ActionWithMatchResponse,
)

logger = logging.getLogger(__name__)


class ActionService:
    def __init__(
        self,
        action_repo: ActionRepositoryInterface,
        match_repo: MatchRepositoryInterface,
        recommendation_repo: RecommendationRepositoryInterface,
        block_repo: BlockRepositoryInterface,
        conversation_repo: ConversationRepositoryInterface,
        user_repo: UserRepositoryInterface,
        transaction_repo: BankingTransactionRepositoryInterface,
        ml_client: MlClientInterface,
        recommendation_blacklist_cache: RecommendationBlacklistCacheInterface,
        analytics_sink: AnalyticsEventSinkInterface | None = None,
        experiment_context_service: ExperimentContextService | None = None,
        experiment_assignment_service: ExperimentAssignmentService | None = None,
        audit_service: AuditService | None = None,
    ):
        self.action_repo = action_repo
        self.match_repo = match_repo
        self.recommendation_repo = recommendation_repo
        self.block_repo = block_repo
        self.conversation_repo = conversation_repo
        self.user_repo = user_repo
        self.transaction_repo = transaction_repo
        self.ml_client = ml_client
        self.recommendation_blacklist_cache = recommendation_blacklist_cache
        self.analytics_sink = analytics_sink
        self.experiment_context_service = experiment_context_service
        self.experiment_assignment_service = experiment_assignment_service
        self.audit_service = audit_service

    async def create_action(
        self,
        actor_user_id: str,
        body: ActionCreate,
    ) -> ActionWithMatchResponse:
        if actor_user_id == body.target_user_id:
            raise BadRequestError("Нельзя выполнить действие на самого себя")

        existing = await self.action_repo.get_by_actor_and_target(
            actor_user_id, body.target_user_id
        )

        if existing is not None:
            # Already submitted the same action: make request idempotent
            if existing.action_type == body.action_type:
                # If a match already exists, return it
                match = await self.match_repo.get_by_users(actor_user_id, body.target_user_id)
                return ActionWithMatchResponse(
                    action=ActionResponse(
                        id=existing.id,
                        actor_user_id=existing.actor_user_id,
                        target_user_id=existing.target_user_id,
                        action_type=existing.action_type,
                        created_at=existing.created_at,
                    ),
                    match_id=match.id if match is not None else None,
                )

            # Different action type (e.g. changed from dislike to like) - update record
            existing.action_type = body.action_type
            existing.recommendation_id = body.recommendation_id
            existing = await self.action_repo.update(existing)
            action = existing
        else:
            block1 = await self.block_repo.get_by_users(actor_user_id, body.target_user_id)
            block2 = await self.block_repo.get_by_users(body.target_user_id, actor_user_id)
            if block1 is not None or block2 is not None:
                raise ConflictError("Невозможно выполнить действие: пользователь заблокирован")

            action = UserAction(
                actor_user_id=actor_user_id,
                target_user_id=body.target_user_id,
                action_type=body.action_type,
                recommendation_id=body.recommendation_id,
            )
            try:
                existing = await self.action_repo.create_action(action)
            except EntityAlreadyExistsError:
                existing = await self.action_repo.get_by_actor_and_target(
                    actor_user_id, body.target_user_id
                )
                if existing is None:
                    raise
            action = existing

        recommendation_context = None
        if body.recommendation_id:
            recommendation_context = await self._get_recommendation_context(body.recommendation_id)

        match_id = None
        match = None
        rec_status = None

        if body.action_type == ActionType.like:
            mutual = await self.action_repo.has_mutual_like(actor_user_id, body.target_user_id)
            logger.info(
                "has_mutual_like(%s, %s) = %s",
                actor_user_id,
                body.target_user_id,
                mutual,
            )
            if mutual:
                match = await self.match_repo.get_by_users(actor_user_id, body.target_user_id)
                if match is None:
                    match = Match(
                        user1_id=body.target_user_id,
                        user2_id=actor_user_id,
                    )
                    conversation = Conversation(match_id=match.id)
                    try:
                        await self.conversation_repo.save_conversation_and_match(
                            conversation, match
                        )
                        logger.info(
                            "Created match %s and conversation %s for users %s <-> %s",
                            match.id,
                            conversation.id,
                            actor_user_id,
                            body.target_user_id,
                        )
                    except Exception:
                        # Another process may have created the match concurrently
                        existing_match = await self.match_repo.get_by_users(
                            actor_user_id, body.target_user_id
                        )
                        if existing_match:
                            match = existing_match
                if match is not None:
                    match_context = await self._get_match_context(match.id)
                    if match_context is None:
                        match_context = await self._resolve_experiment_context(
                            actor_user_id=actor_user_id,
                            recommendation_context=recommendation_context,
                        )
                        await self._save_match_context(match.id, match_context)
                    match_id = match.id
                rec_status = RecommendationStatus.matched
            else:
                rec_status = RecommendationStatus.liked
        elif body.action_type == ActionType.dislike:
            rec_status = RecommendationStatus.disliked

        if rec_status and body.recommendation_id:
            await self.recommendation_repo.update_status(body.recommendation_id, rec_status)

        try:
            await self.recommendation_blacklist_cache.add_user(
                owner_user_id=actor_user_id,
                excluded_user_id=body.target_user_id,
            )
        except Exception:
            logger.warning(
                "Failed to update recommendation blacklist cache for user %s and target %s",
                actor_user_id,
                body.target_user_id,
                exc_info=True,
            )

        await self.ml_client.update_actions_vector(
            actor_user_id, body.target_user_id, body.action_type
        )
        match_context = await self._get_match_context(match_id) if match_id is not None else None
        experiment = await self._resolve_experiment_context(
            actor_user_id=actor_user_id,
            recommendation_context=recommendation_context,
            match_context=match_context,
        )
        await self._track_event(
            AnalyticsEvent(
                event_type=(
                    AnalyticsEventType.action_like
                    if body.action_type == ActionType.like
                    else AnalyticsEventType.action_dislike
                ),
                experiment_key=experiment.experiment_key if experiment is not None else None,
                variant=experiment.variant if experiment is not None else None,
                user_id=actor_user_id,
                target_user_id=body.target_user_id,
                recommendation_id=body.recommendation_id,
                model_version=experiment.model_version if experiment is not None else None,
                match_id=match_id,
            )
        )
        if match_id is not None:
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.match_created,
                    experiment_key=experiment.experiment_key if experiment is not None else None,
                    variant=experiment.variant if experiment is not None else None,
                    user_id=actor_user_id,
                    target_user_id=body.target_user_id,
                    recommendation_id=body.recommendation_id,
                    model_version=experiment.model_version if experiment is not None else None,
                    match_id=match_id,
                )
            )

        await self._audit(
            user_id=actor_user_id,
            action=AuditAction.action_created,
            entity_type="user_action",
            entity_id=action.id,
            target_user_id=body.target_user_id,
            details={"action_type": body.action_type},
        )
        if match_id is not None:
            await self._audit(
                user_id=actor_user_id,
                action=AuditAction.match_created,
                entity_type="match",
                entity_id=match_id,
                target_user_id=body.target_user_id,
            )

        action_response = ActionResponse(
            id=action.id,
            actor_user_id=action.actor_user_id,
            target_user_id=action.target_user_id,
            action_type=action.action_type,
            created_at=action.created_at,
        )
        return ActionWithMatchResponse(action=action_response, match_id=match_id)

    async def get_my_actions(
        self,
        user_id: str,
        page: int,
        size: int,
        direction: str | None = None,
        action_type: str | None = None,
    ) -> ActionHistoryResponse:
        offset = page * size
        actions, total = await self.action_repo.get_history(
            user_id=user_id,
            limit=size,
            offset=offset,
            direction=direction,
            action_type=action_type,
        )

        items = []
        for action in actions:
            if action.actor_user_id == user_id:
                act_direction = ActionDirection.outgoing
                other_user_id = action.target_user_id
            else:
                act_direction = ActionDirection.incoming
                other_user_id = action.actor_user_id

            other_user = await self.user_repo.get(other_user_id)
            transactions = await self.transaction_repo.list_all_by_user_id(other_user_id)
            interests = extract_user_interests(transactions, limit=3)
            preview = ActionUserPreview(
                id=other_user.id,
                first_name=other_user.first_name or "",
                last_name=other_user.last_name or "",
                age=other_user.age,
                gender=other_user.gender,
                photo_url=other_user.photo_url,
                user_interests=interests,
            )
            items.append(
                ActionHistoryItem(
                    id=action.id,
                    action_type=action.action_type,
                    direction=act_direction,
                    created_at=action.created_at,
                    user=preview,
                )
            )

        return ActionHistoryResponse(
            items=items,
            total=total,
            page=page,
            size=size,
        )

    async def _resolve_experiment_context(
        self,
        *,
        actor_user_id: str,
        recommendation_context: ExperimentContext | None = None,
        match_context: ExperimentContext | None = None,
    ) -> ExperimentContext | None:
        if recommendation_context is not None:
            return recommendation_context

        if match_context is not None:
            return match_context

        if self.experiment_assignment_service is None:
            return None

        assignment = await self.experiment_assignment_service.get_existing_assignment(actor_user_id)
        if assignment is None:
            return None

        return ExperimentContext(
            experiment_key=assignment.experiment_key,
            variant=assignment.variant,
            model_version=None,
        )

    async def _track_event(self, event: AnalyticsEvent) -> None:
        if self.analytics_sink is None:
            return
        await self.analytics_sink.publish(event)

    async def _get_recommendation_context(
        self,
        recommendation_id: str,
    ) -> ExperimentContext | None:
        if self.experiment_context_service is None:
            return None
        return await self.experiment_context_service.get_recommendation_context(recommendation_id)

    async def _get_match_context(
        self,
        match_id: str | None,
    ) -> ExperimentContext | None:
        if self.experiment_context_service is None or match_id is None:
            return None
        return await self.experiment_context_service.get_match_context(match_id)

    async def _save_match_context(
        self,
        match_id: str,
        context: ExperimentContext | None,
    ) -> None:
        if self.experiment_context_service is None:
            return
        await self.experiment_context_service.save_match_context(match_id, context)

    async def _audit(self, **kwargs) -> None:
        if self.audit_service is None:
            return
        await self.audit_service.log(**kwargs)
