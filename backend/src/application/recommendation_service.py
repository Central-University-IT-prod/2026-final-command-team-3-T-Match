from __future__ import annotations

import json
from typing import TYPE_CHECKING

from backend.src.application.experiment_context_service import ExperimentContextService
from backend.src.application.recommendation_explanations import (
    RecommendationExplanationFactorPayload,
    RecommendationExplanationPayload,
    build_legacy_explanation,
    build_recommendation_explanation,
)
from backend.src.domain.analytics import AnalyticsEvent, AnalyticsEventType
from backend.src.domain.exceptions import AccessDeniedError, EntityNotFoundError
from backend.src.domain.experiments import ExperimentContext
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)
from backend.src.domain.interfaces.ml_client_interface import (
    MlClientInterface,
    RecommendationCandidate,
)
from backend.src.domain.interfaces.recommendation_gateway_interface import (
    RecommendationGatewayInterface,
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
from backend.src.domain.interfaces.repositories.recommendation_repository_interface import (
    RecommendationRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.models.audit_log import AuditAction
from backend.src.models.banking_transactions import BankingTransaction
from backend.src.models.recommendations import Recommendation
from backend.src.models.users import UserGender, Users

if TYPE_CHECKING:
    from backend.src.application.audit_service import AuditService
from backend.src.schemas.recommendations import (
    RecommendationExplanation,
    RecommendationExplanationFactor,
    RecommendationResponse,
    RecommendationUserPreview,
)


class RecommendationService:
    def __init__(
        self,
        recommendation_repo: RecommendationRepositoryInterface,
        block_repo: BlockRepositoryInterface,
        ml_client: MlClientInterface,
        user_repo: UserRepositoryInterface,
        transaction_repo: BankingTransactionRepositoryInterface | None = None,
        action_repo: ActionRepositoryInterface | None = None,
        recommendation_gateway: RecommendationGatewayInterface | None = None,
        fallback_ml_client: MlClientInterface | None = None,
        analytics_sink: AnalyticsEventSinkInterface | None = None,
        experiment_context_service: ExperimentContextService | None = None,
        audit_service: AuditService | None = None,
    ):
        self.recommendation_repo = recommendation_repo
        self.block_repo = block_repo
        self.ml_client = ml_client
        self.user_repo = user_repo
        self.transaction_repo = transaction_repo
        self.action_repo = action_repo
        self.recommendation_gateway = recommendation_gateway
        self.fallback_ml_client = fallback_ml_client
        self.analytics_sink = analytics_sink
        self.experiment_context_service = experiment_context_service
        self.audit_service = audit_service

    async def get_next(self, user_id: str) -> RecommendationResponse:
        gateway_candidate_limit = 1
        fallback_candidate_limit = 100
        actioned_ids = await self.recommendation_repo.get_actioned_user_ids(user_id)
        # seen_ids = await self.recommendation_repo.get_seen_user_ids(user_id)
        blocked_ids = await self.block_repo.get_all_blocked_user_ids(user_id)
        exclude = actioned_ids | blocked_ids
        current_user = await self.user_repo.get(user_id)
        age_min, age_max, gender_target = self._build_ml_filters(current_user)
        current_transactions = await self._get_user_transactions(user_id)
        has_preference_history = await self._has_preference_history(user_id)

        rec = await self.recommendation_repo.get_next_for_user(user_id, exclude)
        if rec is not None:
            rec_context = await self._get_recommendation_context(rec.id)
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.recommendation_requested,
                    experiment_key=self._context_key(rec_context),
                    variant=self._context_variant(rec_context),
                    user_id=user_id,
                    recommendation_id=rec.id,
                    model_version=self._context_model_version(rec_context),
                    payload={"source": "precomputed_queue"},
                )
            )
            return await self._to_response(rec)

        experiment_context: ExperimentContext | None = None

        if self.recommendation_gateway is not None:
            gateway_result = await self.recommendation_gateway.get_recommendations(
                user_id=user_id,
                limit=gateway_candidate_limit,
                age_min=age_min,
                age_max=age_max,
                gender_target=gender_target,
            )
            candidates = gateway_result.candidates
            if gateway_result.experiment_key is not None and gateway_result.variant is not None:
                experiment_context = ExperimentContext(
                    experiment_key=gateway_result.experiment_key,
                    variant=gateway_result.variant,
                    model_version=gateway_result.model_version,
                )
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.recommendation_requested,
                    experiment_key=self._context_key(experiment_context),
                    variant=self._context_variant(experiment_context),
                    user_id=user_id,
                    model_version=self._context_model_version(experiment_context),
                    payload={"source": "gateway"},
                )
            )
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.recommendation_candidates_loaded,
                    experiment_key=self._context_key(experiment_context),
                    variant=self._context_variant(experiment_context),
                    user_id=user_id,
                    model_version=self._context_model_version(experiment_context),
                    source=gateway_result.source,
                    latency_ms=gateway_result.latency_ms,
                    fallback_used=gateway_result.fallback_used,
                    error_code=gateway_result.error_code,
                    payload={"candidate_count": len(candidates)},
                )
            )
        else:
            candidates = await self.ml_client.get_recommendations(
                user_id=user_id,
                age_min=age_min,
                age_max=age_max,
                gender_target=gender_target,
            )

        if not candidates:
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.recommendation_empty,
                    experiment_key=self._context_key(experiment_context),
                    variant=self._context_variant(experiment_context),
                    user_id=user_id,
                    model_version=self._context_model_version(experiment_context),
                )
            )
            raise EntityNotFoundError("Нет доступных рекомендаций")

        seen_candidate_ids: set[str] = set()
        first_rec = await self._create_recommendations_from_candidates(
            user_id=user_id,
            candidates=candidates,
            exclude=exclude,
            current_transactions=current_transactions,
            has_preference_history=has_preference_history,
            experiment_context=experiment_context,
            seen_candidate_ids=seen_candidate_ids,
        )

        if (
            first_rec is None
            and self.recommendation_gateway is not None
            and self.fallback_ml_client is not None
        ):
            fallback_candidates = await self.fallback_ml_client.get_recommendations(
                user_id=user_id,
                limit=fallback_candidate_limit,
                age_min=age_min,
                age_max=age_max,
                gender_target=gender_target,
            )
            first_rec = await self._create_recommendations_from_candidates(
                user_id=user_id,
                candidates=fallback_candidates,
                exclude=exclude,
                current_transactions=current_transactions,
                has_preference_history=has_preference_history,
                experiment_context=experiment_context,
                seen_candidate_ids=seen_candidate_ids,
            )

        if first_rec is None:
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.recommendation_empty,
                    experiment_key=self._context_key(experiment_context),
                    variant=self._context_variant(experiment_context),
                    user_id=user_id,
                    model_version=self._context_model_version(experiment_context),
                )
            )
            raise EntityNotFoundError("Нет доступных рекомендаций")

        return await self._to_response(first_rec)

    async def _create_recommendations_from_candidates(
        self,
        *,
        user_id: str,
        candidates: list[RecommendationCandidate],
        exclude: set[str],
        current_transactions: list[BankingTransaction],
        has_preference_history: bool,
        experiment_context: ExperimentContext | None,
        seen_candidate_ids: set[str],
    ) -> Recommendation | None:
        first_rec = None
        for candidate in candidates:
            if candidate.user_id in exclude or candidate.user_id in seen_candidate_ids:
                continue
            seen_candidate_ids.add(candidate.user_id)
            try:
                await self.user_repo.get(candidate.user_id)
            except EntityNotFoundError:
                continue

            explanation = json.dumps(
                await self._build_explanation(
                    recommended_user_id=candidate.user_id,
                    current_transactions=current_transactions,
                    has_preference_history=has_preference_history,
                ),
                ensure_ascii=False,
            )
            rec = Recommendation(
                user_id=user_id,
                recommended_user_id=candidate.user_id,
                score=candidate.score,
                explanation_text=explanation,
            )
            rec = await self.recommendation_repo.create_recommendation(rec)
            await self._save_recommendation_context(rec.id, experiment_context)
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.recommendation_generated,
                    experiment_key=self._context_key(experiment_context),
                    variant=self._context_variant(experiment_context),
                    user_id=rec.user_id,
                    target_user_id=rec.recommended_user_id,
                    recommendation_id=rec.id,
                    model_version=self._context_model_version(experiment_context),
                    payload={"score": rec.score},
                )
            )
            if first_rec is None:
                first_rec = rec
        return first_rec

    async def mark_shown(self, rec_id: str, user_id: str) -> RecommendationResponse:
        rec = await self.recommendation_repo.get_by_id(rec_id)
        if rec is None:
            raise EntityNotFoundError("Рекомендация не найдена")
        if rec.user_id != user_id:
            raise AccessDeniedError("Нет доступа к этой рекомендации")

        rec = await self.recommendation_repo.mark_shown(rec_id)
        rec_context = await self._get_recommendation_context(rec.id)
        await self._track_event(
            AnalyticsEvent(
                event_type=AnalyticsEventType.recommendation_shown,
                experiment_key=self._context_key(rec_context),
                variant=self._context_variant(rec_context),
                user_id=rec.user_id,
                target_user_id=rec.recommended_user_id,
                recommendation_id=rec.id,
                model_version=self._context_model_version(rec_context),
                payload={"status": rec.status},
            )
        )
        await self._audit(
            user_id=user_id,
            action=AuditAction.recommendation_shown,
            entity_type="recommendation",
            entity_id=rec.id,
            target_user_id=rec.recommended_user_id,
        )
        return await self._to_response(rec)

    async def _to_response(self, rec: Recommendation) -> RecommendationResponse:
        try:
            data = json.loads(rec.explanation_text)
            if not isinstance(data, dict):
                raise TypeError("recommendation explanation payload must be a JSON object")
            explanation_payload = self._coerce_explanation_payload(data)
        except (json.JSONDecodeError, TypeError):
            explanation_payload = self._coerce_explanation_payload({})

        recommended_user = await self.user_repo.get(rec.recommended_user_id)

        return RecommendationResponse(
            id=rec.id,
            user_id=rec.user_id,
            recommended_user_id=rec.recommended_user_id,
            recommended_user=RecommendationUserPreview(
                id=recommended_user.id,
                first_name=recommended_user.first_name or "",
                last_name=recommended_user.last_name or "",
                age=recommended_user.age,
                gender=recommended_user.gender,
                photo_url=recommended_user.photo_url,
            ),
            score=self._format_score(rec.score),
            explanation_reasons=list(explanation_payload["reasons"]),
            explanation_categories=list(explanation_payload["categories"]),
            explanation=RecommendationExplanation(
                summary=explanation_payload["summary"],
                badges=list(explanation_payload["badges"]),
                factors=[
                    RecommendationExplanationFactor(
                        type=factor["type"],
                        title=factor["title"],
                        details=list(factor.get("details", [])),
                        strength=factor["strength"],
                    )
                    for factor in explanation_payload["factors"]
                ],
            ),
            status=rec.status,
            created_at=rec.created_at,
            shown_at=rec.shown_at,
        )

    def _format_score(self, score: float | None) -> int | None:
        if score is None:
            return None

        score_value = float(score)
        if score_value <= 1.0:
            score_value *= 100.0

        return max(1, min(100, round(score_value)))

    def _build_ml_filters(self, user: Users) -> tuple[int | None, int | None, str | None]:
        age_min = None
        age_max = None
        if user.age is not None:
            age_min = max(18, user.age - 5)
            age_max = min(100, user.age + 5)

        gender_target = None
        if user.gender == UserGender.MALE:
            gender_target = UserGender.FEMALE.value
        elif user.gender == UserGender.FEMALE:
            gender_target = UserGender.MALE.value

        return age_min, age_max, gender_target

    async def _build_explanation(
        self,
        *,
        recommended_user_id: str,
        current_transactions: list[BankingTransaction],
        has_preference_history: bool,
    ) -> RecommendationExplanationPayload:
        if self.transaction_repo is None:
            return build_legacy_explanation(
                reasons=["Похожие поведенческие сигналы"],
                categories=[],
            )

        candidate_transactions = await self._get_user_transactions(recommended_user_id)
        return build_recommendation_explanation(
            current_transactions=current_transactions,
            candidate_transactions=candidate_transactions,
            has_preference_history=has_preference_history,
        )

    async def _get_user_transactions(self, user_id: str) -> list[BankingTransaction]:
        if self.transaction_repo is None:
            return []
        return await self.transaction_repo.list_all_by_user_id(user_id)

    async def _has_preference_history(self, user_id: str) -> bool:
        if self.action_repo is None:
            return False
        _, total = await self.action_repo.get_history(
            user_id=user_id,
            limit=1,
            offset=0,
            direction="outgoing",
            action_type=None,
        )
        return total > 0

    def _coerce_explanation_payload(
        self,
        payload: dict[str, object],
    ) -> RecommendationExplanationPayload:
        reasons = self._coerce_str_list(payload.get("reasons"))
        categories = self._coerce_str_list(payload.get("categories"))

        if "summary" not in payload or "factors" not in payload:
            return build_legacy_explanation(reasons=reasons, categories=categories)

        summary = str(
            payload.get("summary")
            or "Совместимость рассчитана по агрегированным поведенческим сигналам."
        )
        badges = self._coerce_str_list(payload.get("badges"))
        privacy_note = str(
            payload.get("privacy_note")
            or "Показываем только агрегированные причины без чувствительных деталей."
        )

        raw_factors = payload.get("factors")
        factors: list[RecommendationExplanationFactorPayload] = []
        if isinstance(raw_factors, list):
            for item in raw_factors:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or "").strip()
                factor_type = str(item.get("type") or "").strip() or "unknown"
                strength = str(item.get("strength") or "").strip() or "low"
                if not title:
                    continue
                factors.append(
                    {
                        "type": factor_type,
                        "title": title,
                        "details": self._coerce_str_list(item.get("details")),
                        "strength": strength,
                    }
                )

        if not factors:
            return build_legacy_explanation(reasons=reasons, categories=categories)

        return {
            "summary": summary,
            "badges": badges or [factor["title"] for factor in factors[:3]],
            "factors": factors[:4],
            "privacy_note": privacy_note,
            "reasons": reasons or [factor["title"] for factor in factors[:3]],
            "categories": categories,
        }

    def _coerce_str_list(self, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        result: list[str] = []
        for item in value:
            text = str(item).strip()
            if text:
                result.append(text)
        return result

    async def _track_event(self, event: AnalyticsEvent) -> None:
        if self.analytics_sink is None:
            return
        await self.analytics_sink.publish(event)

    async def _save_recommendation_context(
        self,
        recommendation_id: str,
        context: ExperimentContext | None,
    ) -> None:
        if self.experiment_context_service is None:
            return
        await self.experiment_context_service.save_recommendation_context(
            recommendation_id,
            context,
        )

    async def _get_recommendation_context(
        self,
        recommendation_id: str,
    ) -> ExperimentContext | None:
        if self.experiment_context_service is None:
            return None
        return await self.experiment_context_service.get_recommendation_context(recommendation_id)

    def _context_key(self, context: ExperimentContext | None) -> str | None:
        return context.experiment_key if context is not None else None

    def _context_variant(self, context: ExperimentContext | None) -> str | None:
        return context.variant if context is not None else None

    def _context_model_version(self, context: ExperimentContext | None) -> str | None:
        return context.model_version if context is not None else None

    async def _audit(self, **kwargs) -> None:
        if self.audit_service is None:
            return
        await self.audit_service.log(**kwargs)
