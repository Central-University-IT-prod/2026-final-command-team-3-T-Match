from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from .contracts import InteractionUpdateRequest, RecommendationResponse, TransactionProcessRequest


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _increment_counter(counter: Counter[str], values: list[int | str]) -> None:
    for value in values:
        counter[str(value)] += 1


@dataclass(slots=True)
class _InputWindow:
    request_count: int = 0
    unusable_history_count: int = 0
    empty_merchant_count: int = 0
    merchant_slot_count: int = 0
    feature_distributions: dict[str, Counter[str]] | None = None

    def __post_init__(self) -> None:
        if self.feature_distributions is None:
            self.feature_distributions = {
                "mcc": Counter(),
                "category": Counter(),
                "hour": Counter(),
                "dow": Counter(),
                "month": Counter(),
            }


@dataclass(slots=True)
class _QualityWindow:
    recommendation_requests: int = 0
    ok_count: int = 0
    empty_count: int = 0
    returned_match_count: int = 0
    top1_score_sum: float = 0.0
    top1_score_count: int = 0
    interaction_count: int = 0
    like_count: int = 0
    dislike_count: int = 0
    failure_details: Counter[str] | None = None

    def __post_init__(self) -> None:
        if self.failure_details is None:
            self.failure_details = Counter()


class ServiceDriftMonitor:
    def __init__(self, *, model_version: str, snapshot_dir: str) -> None:
        self.model_version = model_version
        self.snapshot_dir = Path(snapshot_dir)
        self._lock = Lock()
        self._input_window = _InputWindow()
        self._quality_window = _QualityWindow()

    def record_transaction(self, request: TransactionProcessRequest) -> None:
        seq_len = max(
            len(request.mcc),
            len(request.cat),
            len(request.raw_merchants),
            len(request.hour),
            len(request.dow),
            len(request.month),
            0,
        )
        with self._lock:
            self._input_window.request_count += 1
            if seq_len == 0:
                self._input_window.unusable_history_count += 1
            self._input_window.merchant_slot_count += max(seq_len, len(request.raw_merchants))
            self._input_window.empty_merchant_count += sum(
                1 for merchant in request.raw_merchants if not merchant.strip()
            )
            if seq_len > len(request.raw_merchants):
                self._input_window.empty_merchant_count += seq_len - len(request.raw_merchants)

            feature_distributions = self._input_window.feature_distributions
            assert feature_distributions is not None
            _increment_counter(feature_distributions["mcc"], request.mcc)
            _increment_counter(feature_distributions["category"], request.cat)
            _increment_counter(feature_distributions["hour"], request.hour)
            _increment_counter(feature_distributions["dow"], request.dow)
            _increment_counter(feature_distributions["month"], request.month)

    def record_recommendation_result(
        self,
        *,
        ok: bool,
        response: RecommendationResponse,
        detail: str | None = None,
    ) -> None:
        with self._lock:
            self._quality_window.recommendation_requests += 1
            if ok:
                self._quality_window.ok_count += 1
            else:
                self._quality_window.failure_details[(detail or "unknown")] += 1
            if not response.matches:
                self._quality_window.empty_count += 1
            self._quality_window.returned_match_count += len(response.matches)
            if response.matches:
                self._quality_window.top1_score_sum += float(response.matches[0].sim)
                self._quality_window.top1_score_count += 1

    def record_interaction(self, request: InteractionUpdateRequest, *, applied: bool) -> None:
        if not applied:
            return
        with self._lock:
            self._quality_window.interaction_count += 1
            if request.action.value == "like":
                self._quality_window.like_count += 1
            elif request.action.value == "dislike":
                self._quality_window.dislike_count += 1

    def build_input_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._build_input_snapshot_unlocked(self._input_window)

    def build_quality_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._build_quality_snapshot_unlocked(self._quality_window)

    def flush(self) -> tuple[Path, Path]:
        with self._lock:
            input_snapshot = self._build_input_snapshot_unlocked(self._input_window)
            quality_snapshot = self._build_quality_snapshot_unlocked(self._quality_window)
            self._input_window = _InputWindow()
            self._quality_window = _QualityWindow()

        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        input_path = self.snapshot_dir / "input_runtime_snapshot.json"
        quality_path = self.snapshot_dir / "quality_drift_snapshot.json"
        input_path.write_text(json.dumps(input_snapshot, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
        quality_path.write_text(json.dumps(quality_snapshot, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
        return input_path, quality_path

    def _build_input_snapshot_unlocked(self, current: _InputWindow) -> dict[str, Any]:
        distributions = current.feature_distributions or {}
        request_count = current.request_count
        merchant_slots = current.merchant_slot_count
        return {
            "profile_type": "input_drift_profile",
            "created_at_utc": utc_now_iso(),
            "data_version": None,
            "source": "runtime-service",
            "db_path": None,
            "table_name": None,
            "user_summary_table": None,
            "model_version": self.model_version,
            "stats": {
                "request_count": request_count,
                "unusable_history_rate": round(current.unusable_history_count / request_count, 6)
                if request_count
                else 0.0,
                "empty_merchant_rate": round(current.empty_merchant_count / merchant_slots, 6)
                if merchant_slots
                else 0.0,
            },
            "distributions": {
                name: dict(counter)
                for name, counter in distributions.items()
            },
        }

    def _build_quality_snapshot_unlocked(self, current: _QualityWindow) -> dict[str, Any]:
        recommendation_requests = current.recommendation_requests
        interaction_count = current.interaction_count
        failure_details = current.failure_details or Counter()
        return {
            "profile_type": "quality_drift_snapshot",
            "created_at_utc": utc_now_iso(),
            "model_version": self.model_version,
            "window": {"label": "runtime-since-last-flush"},
            "metrics": {
                "recommendation_requests": recommendation_requests,
                "ok_rate": round(current.ok_count / recommendation_requests, 6) if recommendation_requests else None,
                "empty_rate": round(current.empty_count / recommendation_requests, 6) if recommendation_requests else None,
                "avg_returned_matches": round(current.returned_match_count / recommendation_requests, 6)
                if recommendation_requests
                else None,
                "avg_top1_score": round(current.top1_score_sum / current.top1_score_count, 6)
                if current.top1_score_count
                else None,
                "like_rate": round(current.like_count / interaction_count, 6) if interaction_count else None,
                "dislike_rate": round(current.dislike_count / interaction_count, 6) if interaction_count else None,
            },
            "failure_details": dict(failure_details),
        }
