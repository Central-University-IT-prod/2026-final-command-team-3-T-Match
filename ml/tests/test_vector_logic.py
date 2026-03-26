import numpy as np

from src.contracts import SearchCandidate
from src.vector_logic import RecommendationScorer, VectorUpdater, normalize_vector


def test_like_low_affinity_moves_more_than_high_affinity() -> None:
    updater = VectorUpdater()
    current = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    low_affinity_target = normalize_vector(np.array([0.0, 1.0], dtype=np.float32))
    high_affinity_target = normalize_vector(np.array([0.95, 0.31], dtype=np.float32))

    updated_low = updater.update(current, low_affinity_target, "like")
    updated_high = updater.update(current, high_affinity_target, "like")

    low_shift = np.linalg.norm(updated_low - current)
    high_shift = np.linalg.norm(updated_high - current)

    assert low_shift > high_shift
    assert np.isclose(np.linalg.norm(updated_low), 1.0)
    assert np.isclose(np.linalg.norm(updated_high), 1.0)


def test_dislike_high_affinity_moves_more_than_low_affinity() -> None:
    updater = VectorUpdater()
    current = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    low_affinity_target = normalize_vector(np.array([-1.0, 0.0], dtype=np.float32))
    high_affinity_target = normalize_vector(np.array([0.98, 0.2], dtype=np.float32))

    updated_low = updater.update(current, low_affinity_target, "dislike")
    updated_high = updater.update(current, high_affinity_target, "dislike")

    low_shift = np.linalg.norm(updated_low - current)
    high_shift = np.linalg.norm(updated_high - current)

    assert high_shift > low_shift
    assert np.isclose(np.linalg.norm(updated_low), 1.0)
    assert np.isclose(np.linalg.norm(updated_high), 1.0)


def test_recommendation_scorer_orders_by_combined_similarity() -> None:
    scorer = RecommendationScorer()
    user_vec = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    rec_vec = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    candidates = [
        SearchCandidate(
            user_id="b",
            user_vec=normalize_vector(np.array([0.8, 0.2], dtype=np.float32)),
            search_score=0.9,
            age=26,
            gender="FEMALE",
        ),
        SearchCandidate(
            user_id="a",
            user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
            search_score=0.8,
            age=31,
            gender="MALE",
        ),
        SearchCandidate(
            user_id="c",
            user_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
            search_score=0.7,
            age=24,
            gender="FEMALE",
        ),
    ]

    result = scorer.rank(user_vec, rec_vec, candidates, limit=2, exclude_user_ids={"c"})

    assert [item.user_id for item in result] == ["a", "b"]
    assert result[0].sim >= result[1].sim


def test_recommendation_scorer_uses_search_score_as_tiebreak_signal() -> None:
    scorer = RecommendationScorer()
    user_vec = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    rec_vec = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    shared_vec = normalize_vector(np.array([0.95, 0.31], dtype=np.float32))
    candidates = [
        SearchCandidate(
            user_id="higher-search",
            user_vec=shared_vec,
            search_score=0.95,
            age=27,
            gender="FEMALE",
        ),
        SearchCandidate(
            user_id="lower-search",
            user_vec=shared_vec,
            search_score=0.60,
            age=28,
            gender="FEMALE",
        ),
    ]

    result = scorer.rank(user_vec, rec_vec, candidates, limit=2)

    assert [item.user_id for item in result] == ["higher-search", "lower-search"]


def test_recommendation_scorer_applies_diversity_penalty_inside_top_k() -> None:
    scorer = RecommendationScorer(diversity_penalty=0.40)
    user_vec = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    rec_vec = normalize_vector(np.array([1.0, 0.0], dtype=np.float32))
    candidates = [
        SearchCandidate(
            user_id="anchor",
            user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
            search_score=0.95,
            age=27,
            gender="FEMALE",
        ),
        SearchCandidate(
            user_id="near-duplicate",
            user_vec=normalize_vector(np.array([0.995, 0.1], dtype=np.float32)),
            search_score=0.88,
            age=28,
            gender="FEMALE",
        ),
        SearchCandidate(
            user_id="diverse",
            user_vec=normalize_vector(np.array([0.96, 0.28], dtype=np.float32)),
            search_score=0.91,
            age=29,
            gender="FEMALE",
        ),
    ]

    result = scorer.rank(user_vec, rec_vec, candidates, limit=2)

    assert [item.user_id for item in result] == ["anchor", "diverse"]
