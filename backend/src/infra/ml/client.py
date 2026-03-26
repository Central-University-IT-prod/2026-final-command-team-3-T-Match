from __future__ import annotations

import asyncio
import json
import logging
from uuid import uuid4

from backend.src.domain.exceptions import AppException
from backend.src.domain.interfaces.ml_client_interface import (
    MlClientInterface,
    RecommendationCandidate,
)
from nats.aio.client import Client as NATS
from nats.errors import (
    ConnectionClosedError,
    NoRespondersError,
    NoServersError,
    TimeoutError,
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger(__name__)


class MlServiceUnavailableError(AppException):
    status_code = 503
    message = "ML service is unavailable"


class _RecommendationRequest(BaseModel):
    user_id: str
    limit: int = Field(default=10, ge=1, le=100)
    age_min: int | None = Field(default=None, ge=18, le=100)
    age_max: int | None = Field(default=None, ge=18, le=100)
    gender_target: str | None = None


class _RecommendationMatch(BaseModel):
    user_id: str
    sim: float


class _RecommendationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ok: bool = True
    matches: list[_RecommendationMatch] = Field(default_factory=list)
    detail: str | None = None


class _InteractionRequest(BaseModel):
    event_id: str
    user_id: str
    target_id: str
    action: str


class _TransactionRequest(BaseModel):
    user_id: str
    age: int | None = Field(default=None, ge=18, le=100)
    gender: str | None = None
    mcc: list[int] = Field(default_factory=list)
    cat: list[int] = Field(default_factory=list)
    raw_merchants: list[str] = Field(default_factory=list)
    hour: list[int] = Field(default_factory=list)
    dow: list[int] = Field(default_factory=list)
    month: list[int] = Field(default_factory=list)
    reset_rec_vec: bool = False


class _StatusResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: str
    detail: str | None = None


class _ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    error: str


class MlNatsClient(MlClientInterface):
    def __init__(
        self,
        *,
        nats_url: str,
        transactions_subject: str = "ml.transactions.process",
        interactions_subject: str = "ml.interactions.update",
        recommendations_subject: str = "ml.recommendations.get",
        request_timeout_seconds: float = 5.0,
        request_max_attempts: int = 5,
        request_retry_delay_seconds: float = 0.25,
    ) -> None:
        self.nats_url = nats_url
        self.transactions_subject = transactions_subject
        self.interactions_subject = interactions_subject
        self.recommendations_subject = recommendations_subject
        self.request_timeout_seconds = request_timeout_seconds
        self.request_max_attempts = request_max_attempts
        self.request_retry_delay_seconds = request_retry_delay_seconds
        self._nc: NATS | None = None
        self._connect_lock = asyncio.Lock()

    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> list[RecommendationCandidate]:
        request = _RecommendationRequest(
            user_id=user_id,
            limit=limit,
            age_min=age_min,
            age_max=age_max,
            gender_target=gender_target,
        )
        payload = await self._request(
            self.recommendations_subject,
            request.model_dump(mode="json"),
        )
        response = self._parse_response(payload, _RecommendationResponse)
        if not response.ok:
            logger.warning(
                "ML recommendations on subject %s returned ok=false (%s)",
                self.recommendations_subject,
                response.detail,
            )
            raise MlServiceUnavailableError(
                details={
                    "subject": self.recommendations_subject,
                    "detail": response.detail,
                }
            )
        return [
            RecommendationCandidate(
                user_id=match.user_id,
                score=match.sim,
            )
            for match in response.matches
        ]

    async def update_actions_vector(
        self,
        actor_user_id: str,
        target_user_id: str,
        action_type: str,
    ) -> None:
        request = _InteractionRequest(
            event_id=str(uuid4()),
            user_id=actor_user_id,
            target_id=target_user_id,
            action=str(action_type),
        )
        await self._send_status_command(
            self.interactions_subject,
            request.model_dump(mode="json"),
        )

    async def update_transactions_vector(
        self,
        user_id: str,
        transactions: dict[str, object],
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        request = self._build_transaction_request(
            user_id=user_id,
            transactions=transactions,
            age=age,
            gender=gender,
            reset_rec_vec=False,
        )
        await self._send_status_command(
            self.transactions_subject,
            request.model_dump(mode="json"),
        )

    async def create_user_vector(
        self,
        user_id: str,
        age: int | None,
        gender: str | None,
        transactions: dict[str, object],
    ) -> None:
        request = self._build_transaction_request(
            user_id=user_id,
            transactions=transactions,
            age=age,
            gender=gender,
            reset_rec_vec=True,
        )
        await self._send_status_command(
            self.transactions_subject,
            request.model_dump(mode="json"),
        )

    async def close(self) -> None:
        async with self._connect_lock:
            if self._nc is None:
                return
            try:
                await self._nc.drain()
            except Exception:
                logger.exception("Failed to drain ML NATS connection")
            finally:
                self._nc = None

    async def _request(self, subject: str, payload: dict) -> bytes:
        last_error: Exception | None = None

        for attempt in range(1, self.request_max_attempts + 1):
            try:
                nc = await self._get_connection()
                response = await nc.request(
                    subject,
                    json.dumps(payload).encode("utf-8"),
                    timeout=self.request_timeout_seconds,
                )
                return response.data
            except (
                ConnectionClosedError,
                NoRespondersError,
                NoServersError,
                TimeoutError,
            ) as exc:
                last_error = exc
                logger.warning(
                    "ML NATS request failed on attempt %s/%s for %s: %s",
                    attempt,
                    self.request_max_attempts,
                    subject,
                    exc,
                )
                await self._reset_connection()
                if attempt < self.request_max_attempts:
                    await asyncio.sleep(self.request_retry_delay_seconds)

        raise MlServiceUnavailableError(
            details={"subject": subject, "reason": repr(last_error)},
        )

    async def _send_status_command(self, subject: str, payload: dict) -> None:
        response_payload = await self._request(subject, payload)
        response = self._parse_response(response_payload, _StatusResponse)
        if response.status not in {"ok", "created", "reset", "updated", "duplicate"}:
            logger.warning(
                "ML command on subject %s returned non-success status %s (%s)",
                subject,
                response.status,
                response.detail,
            )
            raise MlServiceUnavailableError(
                details={
                    "subject": subject,
                    "status": response.status,
                    "detail": response.detail,
                }
            )

    async def _get_connection(self) -> NATS:
        if self._nc is not None and self._nc.is_connected:
            return self._nc

        async with self._connect_lock:
            if self._nc is not None and self._nc.is_connected:
                return self._nc

            nc = NATS()
            await nc.connect(self.nats_url)
            self._nc = nc
            return nc

    async def _reset_connection(self) -> None:
        async with self._connect_lock:
            if self._nc is None:
                return
            try:
                await self._nc.close()
            except Exception:
                logger.exception("Failed to close broken ML NATS connection")
            finally:
                self._nc = None

    def _parse_response(self, payload: bytes, model: type[BaseModel]) -> BaseModel:
        try:
            data = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MlServiceUnavailableError(details={"reason": repr(exc)}) from exc

        error_response = _ErrorResponse.model_validate(data) if "error" in data else None
        if error_response is not None:
            raise MlServiceUnavailableError(details={"error": error_response.error})

        try:
            return model.model_validate(data)
        except ValidationError as exc:
            raise MlServiceUnavailableError(details={"errors": exc.errors()}) from exc

    def _build_transaction_request(
        self,
        *,
        user_id: str,
        transactions: dict[str, object],
        age: int | None,
        gender: str | None,
        reset_rec_vec: bool,
    ) -> _TransactionRequest:
        return _TransactionRequest(
            user_id=user_id,
            age=age,
            gender=gender,
            mcc=self._coerce_int_list(transactions.get("mcc")),
            cat=self._coerce_int_list(transactions.get("cat")),
            raw_merchants=self._coerce_str_list(transactions.get("raw_merchants")),
            hour=self._coerce_int_list(transactions.get("hour")),
            dow=self._coerce_int_list(transactions.get("dow")),
            month=self._coerce_int_list(transactions.get("month")),
            reset_rec_vec=reset_rec_vec,
        )

    def _coerce_int_list(self, value: object) -> list[int]:
        if not isinstance(value, list):
            return []

        result: list[int] = []
        for item in value:
            if isinstance(item, bool):
                continue
            try:
                result.append(int(item))
            except (TypeError, ValueError):
                continue
        return result

    def _coerce_str_list(self, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value if str(item).strip()]
