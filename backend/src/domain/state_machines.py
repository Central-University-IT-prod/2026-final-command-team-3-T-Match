from backend.src.domain.exceptions import ConflictError

RECOMMENDATION_TRANSITIONS: dict[str, set[str]] = {
    "new": {"shown", "liked", "disliked", "matched"},
    "shown": {"liked", "disliked", "matched"},
    "liked": {"matched"},
    "disliked": set(),
    "matched": set(),
}

MATCH_TRANSITIONS: dict[str, set[str]] = {
    "active": {"closed"},
    "closed": {"active"},
}

CONVERSATION_TRANSITIONS: dict[str, set[str]] = {
    "active": {"closed"},
    "closed": {"active"},
}


def validate_transition(
    transitions: dict[str, set[str]],
    current: str,
    target: str,
    entity_name: str = "entity",
) -> None:
    allowed = transitions.get(current)
    if allowed is None:
        raise ConflictError(f"Неизвестный статус {entity_name}: {current}")
    if target not in allowed:
        raise ConflictError(f"Недопустимый переход {entity_name}: {current} → {target}")
