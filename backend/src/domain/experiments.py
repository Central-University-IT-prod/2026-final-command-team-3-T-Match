from dataclasses import dataclass
from enum import StrEnum


class RecommendationExperimentVariant(StrEnum):
    ml = "ml"
    fallback = "fallback"


@dataclass(slots=True)
class ExperimentContext:
    experiment_key: str
    variant: str
    model_version: str | None = None


def normalize_recommendation_variant(value: str | None) -> str | None:
    if value == "mock":
        return RecommendationExperimentVariant.fallback.value
    return value
