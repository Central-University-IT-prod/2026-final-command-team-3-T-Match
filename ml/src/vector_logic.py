from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence

import numpy as np

from .contracts import RecommendationMatch, SearchCandidate, Vector


def normalize_vector(vector: Sequence[float] | np.ndarray) -> Vector:
    arr = np.asarray(vector, dtype=np.float32)
    norm = np.linalg.norm(arr)
    if norm == 0:
        return arr
    return arr / norm


def cosine_similarity(
    left: Sequence[float] | np.ndarray, right: Sequence[float] | np.ndarray
) -> float:
    left_vec = normalize_vector(left)
    right_vec = normalize_vector(right)
    if left_vec.size == 0 or right_vec.size == 0:
        return 0.0
    return float(np.clip(np.dot(left_vec, right_vec), -1.0, 1.0))


def cosine_affinity(
    left: Sequence[float] | np.ndarray, right: Sequence[float] | np.ndarray
) -> float:
    return float(np.clip((cosine_similarity(left, right) + 1.0) / 2.0, 0.0, 1.0))


class VectorUpdater:
    def update(
        self,
        current_vec: Sequence[float] | np.ndarray,
        target_vec: Sequence[float] | np.ndarray,
        action: str,
    ) -> Vector:
        current = normalize_vector(current_vec)
        target = normalize_vector(target_vec)
        affinity = cosine_affinity(current, target)

        if action == "like":
            step = 0.20 - 0.15 * affinity
            updated = ((1.0 - step) * current) + (step * target)
        elif action == "dislike":
            step = 0.03 + 0.12 * affinity
            updated = current - (step * target)
        else:
            updated = current

        return normalize_vector(updated)


@dataclass(slots=True)
class _RankedCandidate:
    user_id: str
    user_vec: Vector
    base_score: float


class RecommendationScorer:
    def __init__(
        self,
        *,
        rec_weight: float = 0.60,
        user_weight: float = 0.30,
        search_weight: float = 0.10,
        diversity_penalty: float = 0.08,
    ) -> None:
        self.rec_weight = rec_weight
        self.user_weight = user_weight
        self.search_weight = search_weight
        self.diversity_penalty = diversity_penalty

    def rank(
        self,
        user_vec: Sequence[float] | np.ndarray,
        rec_vec: Sequence[float] | np.ndarray,
        candidates: Sequence[SearchCandidate],
        *,
        limit: int,
        exclude_user_ids: set[str] | None = None,
    ) -> list[RecommendationMatch]:
        excluded = exclude_user_ids or set()
        pool: list[_RankedCandidate] = []

        for candidate in candidates:
            if candidate.user_id in excluded:
                continue

            rec_sim = cosine_affinity(rec_vec, candidate.user_vec)
            user_sim = cosine_affinity(user_vec, candidate.user_vec)
            search_score = float(np.clip(candidate.search_score, 0.0, 1.0))
            final_score = (
                (self.rec_weight * rec_sim)
                + (self.user_weight * user_sim)
                + (self.search_weight * search_score)
            )
            pool.append(
                _RankedCandidate(
                    user_id=candidate.user_id,
                    user_vec=normalize_vector(candidate.user_vec),
                    base_score=final_score,
                )
            )

        pool.sort(key=lambda item: item.base_score, reverse=True)
        selected: list[RecommendationMatch] = []
        selected_vectors: list[Vector] = []

        while pool and len(selected) < limit:
            best_idx = 0
            best_score = float("-inf")
            for idx, candidate in enumerate(pool):
                adjusted_score = candidate.base_score
                if selected_vectors:
                    diversity_overlap = max(
                        max(0.0, cosine_similarity(candidate.user_vec, selected_vec))
                        for selected_vec in selected_vectors
                    )
                    adjusted_score -= self.diversity_penalty * diversity_overlap
                if adjusted_score > best_score:
                    best_score = adjusted_score
                    best_idx = idx

            chosen = pool.pop(best_idx)
            selected.append(
                RecommendationMatch(
                    user_id=chosen.user_id,
                    sim=round(best_score, 6),
                )
            )
            selected_vectors.append(chosen.user_vec)

        return selected
