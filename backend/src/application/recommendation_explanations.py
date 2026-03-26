from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from backend.src.models.banking_transactions import BankingTransaction

_PRIVACY_NOTE = "Показываем только агрегированные причины без сумм, адресов, точных мест и отдельных транзакций."
_WHITESPACE_RE = re.compile(r"\s+")
_TEXT_RE = re.compile(r"[^0-9a-zа-яё\s]+", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class _Factor:
    type: str
    title: str
    badge: str
    details: tuple[str, ...]
    strength: str
    score: float


class RecommendationExplanationFactorPayload(TypedDict):
    type: str
    title: str
    details: list[str]
    strength: str


class RecommendationExplanationPayload(TypedDict):
    summary: str
    badges: list[str]
    factors: list[RecommendationExplanationFactorPayload]
    privacy_note: str
    reasons: list[str]
    categories: list[str]


def build_recommendation_explanation(
    *,
    current_transactions: Sequence[BankingTransaction],
    candidate_transactions: Sequence[BankingTransaction],
    has_preference_history: bool,
) -> RecommendationExplanationPayload:
    visible_current = [item for item in current_transactions if item.is_visible is not False]
    visible_candidate = [item for item in candidate_transactions if item.is_visible is not False]

    factors = [
        factor
        for factor in (
            _build_category_factor(visible_current, visible_candidate),
            _build_time_factor(visible_current, visible_candidate),
            _build_merchant_factor(visible_current, visible_candidate),
            _build_preference_factor(has_preference_history),
        )
        if factor is not None
    ]
    if not factors:
        factors = [_fallback_factor()]

    factors.sort(key=lambda item: item.score, reverse=True)
    top_factors = factors[:4]

    categories: list[str] = []
    for factor in top_factors:
        if factor.type == "shared_categories":
            categories = list(factor.details[:3])
            break

    reasons = [factor.title for factor in top_factors[:3]]
    badges = [factor.badge for factor in top_factors[:3]]

    return {
        "summary": _build_summary(top_factors),
        "badges": badges,
        "factors": [
            {
                "type": factor.type,
                "title": factor.title,
                "details": list(factor.details),
                "strength": factor.strength,
            }
            for factor in top_factors
        ],
        "privacy_note": _PRIVACY_NOTE,
        "reasons": reasons,
        "categories": categories,
    }


def build_legacy_explanation(
    *,
    reasons: Sequence[str],
    categories: Sequence[str],
) -> RecommendationExplanationPayload:
    sections: list[RecommendationExplanationFactorPayload] = []

    if categories:
        sections.append(
            {
                "type": "shared_categories",
                "title": "Есть пересечения в повседневных категориях",
                "details": list(categories[:3]),
                "strength": "medium",
            }
        )
    for reason in reasons[:2]:
        sections.append(
            {
                "type": "legacy_reason",
                "title": str(reason),
                "details": [],
                "strength": "medium",
            }
        )

    if not sections:
        sections.append(
            {
                "type": "fallback",
                "title": "Совместимость рассчитана по агрегированным сигналам",
                "details": [
                    "Детализация для этой рекомендации появится после обновления explain-layer."
                ],
                "strength": "low",
            }
        )

    summary = "У вас есть пересечения в образе жизни и повседневных сценариях."
    if reasons and categories:
        summary = "У вас пересекаются повседневные категории, и это подкреплено дополнительными сигналами совместимости."
    elif reasons:
        summary = "Совпадение объясняется несколькими поведенческими сигналами совместимости."

    return {
        "summary": summary,
        "badges": [section["title"] for section in sections[:3]],
        "factors": sections[:4],
        "privacy_note": _PRIVACY_NOTE,
        "reasons": list(reasons[:3]),
        "categories": list(categories[:3]),
    }


def _build_category_factor(
    current_transactions: Sequence[BankingTransaction],
    candidate_transactions: Sequence[BankingTransaction],
) -> _Factor | None:
    current_counts = Counter(
        category
        for category in (
            _category_bucket(item.category_nm, item.merchant_nm) for item in current_transactions
        )
        if category is not None
    )
    candidate_counts = Counter(
        category
        for category in (
            _category_bucket(item.category_nm, item.merchant_nm) for item in candidate_transactions
        )
        if category is not None
    )
    overlap = _overlap_counts(current_counts, candidate_counts)
    if not overlap:
        return None

    details = tuple(name for name, _ in overlap[:3])
    overlap_total = sum(score for _, score in overlap)
    return _Factor(
        type="shared_categories",
        title="Есть пересечения в повседневных категориях",
        badge="Общие категории",
        details=details,
        strength=_strength_from_score(overlap_total, high=10, medium=4),
        score=1.0 + min(overlap_total, 12) / 20,
    )


def _build_time_factor(
    current_transactions: Sequence[BankingTransaction],
    candidate_transactions: Sequence[BankingTransaction],
) -> _Factor | None:
    current_slots = Counter(_time_slot(item) for item in current_transactions)
    candidate_slots = Counter(_time_slot(item) for item in candidate_transactions)
    overlap = _overlap_counts(current_slots, candidate_slots)
    overlap_total = sum(score for _, score in overlap)
    if overlap_total < 2:
        return None

    return _Factor(
        type="time_rhythm",
        title="У вас похожий ритм жизни",
        badge="Схожий ритм недели",
        details=tuple(name for name, _ in overlap[:3]),
        strength=_strength_from_score(overlap_total, high=12, medium=5),
        score=0.85 + min(overlap_total, 15) / 30,
    )


def _build_merchant_factor(
    current_transactions: Sequence[BankingTransaction],
    candidate_transactions: Sequence[BankingTransaction],
) -> _Factor | None:
    current_counts = Counter(
        merchant
        for merchant in (_merchant_chain_label(item.merchant_nm) for item in current_transactions)
        if merchant is not None
    )
    candidate_counts = Counter(
        merchant
        for merchant in (_merchant_chain_label(item.merchant_nm) for item in candidate_transactions)
        if merchant is not None
    )
    overlap = _overlap_counts(current_counts, candidate_counts)
    overlap_total = sum(score for _, score in overlap)
    if overlap_total < 2:
        return None

    return _Factor(
        type="shared_merchants",
        title="Есть совпадения по знакомым сервисам",
        badge="Схожие сервисы",
        details=tuple(name for name, _ in overlap[:2]),
        strength=_strength_from_score(overlap_total, high=6, medium=3),
        score=0.6 + min(overlap_total, 8) / 40,
    )


def _build_preference_factor(has_preference_history: bool) -> _Factor | None:
    if not has_preference_history:
        return None
    return _Factor(
        type="preference_alignment",
        title="Учтены ваши прошлые реакции",
        badge="Учтены ваши лайки",
        details=("Алгоритм учитывает, кого вы чаще лайкаете и пропускаете.",),
        strength="medium",
        score=0.58,
    )


_KNOWN_CATEGORY_LABELS = frozenset(
    label
    for _, label in (
        (("супермаркет", "продукт", "samokat", "lavka"), "Покупки продуктов"),
        (("кафе", "кофе", "кофейн", "ресторан", "фаст фуд"), "Кафе и рестораны"),
        (("развлеч", "кино", "музы"), "Досуг и развлечения"),
        (("транспорт", "авиабилет", "ж д", "автоуслуг", "топливо"), "Поездки и транспорт"),
        (("дом", "ремонт"), "Дом и обустройство"),
        (("красот", "цвет"), "Красота и забота о себе"),
        (("аптек", "медицин", "медицина", "здоров"), "Здоровье"),
        (("спорт",), "Спорт и активность"),
        (("книг", "образова", "хобби", "фото", "видео", "животн"), "Хобби и интересы"),
        (("одежд", "обув", "сувенир"), "Покупки и вещи"),
        (("связь", "телеком", "сервис", "финанс"), "Повседневные сервисы"),
    )
)


def extract_user_interests(
    transactions: Sequence[BankingTransaction],
    *,
    limit: int = 5,
) -> list[str]:
    """Return top spending categories for a user, derived from their visible transactions."""
    visible = [t for t in transactions if t.is_visible is not False]
    counts: Counter[str] = Counter()
    for t in visible:
        bucket = _category_bucket(t.category_nm, t.merchant_nm)
        if bucket is not None and bucket in _KNOWN_CATEGORY_LABELS:
            counts[bucket] += 1
    return [name for name, _ in counts.most_common(limit)]


def _fallback_factor() -> _Factor:
    return _Factor(
        type="fallback",
        title="Совместимость рассчитана по безопасным сигналам",
        badge="Агрегированные сигналы",
        details=("Показываем только общие поведенческие пересечения без чувствительных деталей.",),
        strength="low",
        score=0.2,
    )


def _build_summary(factors: Sequence[_Factor]) -> str:
    factor_types = {factor.type for factor in factors}
    if "shared_categories" in factor_types and "time_rhythm" in factor_types:
        return "У вас пересекаются повседневные категории и похожий ритм жизни."
    if "shared_categories" in factor_types and "shared_merchants" in factor_types:
        return "У вас есть общие повседневные категории и похожие привычные сервисы."
    if "shared_categories" in factor_types:
        return "У вас пересекаются привычные категории и сценарии повседневной жизни."
    if "time_rhythm" in factor_types:
        return "У вас похожий ритм активности в течение недели."
    if "shared_merchants" in factor_types:
        return "У вас заметны совпадения по знакомым сервисам и местам."
    if "preference_alignment" in factor_types:
        return "Рекомендация учитывает ваши прошлые реакции и общий поведенческий профиль."
    return "Совместимость рассчитана по агрегированным поведенческим сигналам."


def _overlap_counts(left: Counter[str], right: Counter[str]) -> list[tuple[str, int]]:
    items = [
        (name, min(left[name], right[name]))
        for name in left.keys() & right.keys()
        if min(left[name], right[name]) > 0
    ]
    items.sort(key=lambda item: (-item[1], item[0]))
    return items


def _category_bucket(category_name: str | None, merchant_name: str | None) -> str | None:
    text = _normalize_text(category_name)
    if not text:
        text = _normalize_text(merchant_name)
    if not text or text.startswith("other "):
        return None

    keyword_groups = (
        (("супермаркет", "продукт", "samokat", "lavka"), "Покупки продуктов"),
        (("кафе", "кофе", "кофейн", "ресторан", "фаст фуд"), "Кафе и рестораны"),
        (("развлеч", "кино", "музы"), "Досуг и развлечения"),
        (
            ("транспорт", "авиабилет", "ж д", "автоуслуг", "топливо"),
            "Поездки и транспорт",
        ),
        (("дом", "ремонт"), "Дом и обустройство"),
        (("красот", "цвет"), "Красота и забота о себе"),
        (("аптек", "медицин", "медицина", "здоров"), "Здоровье"),
        (("спорт",), "Спорт и активность"),
        (("книг", "образова", "хобби", "фото", "видео", "животн"), "Хобби и интересы"),
        (("одежд", "обув", "сувенир"), "Покупки и вещи"),
        (("связь", "телеком", "сервис", "финанс"), "Повседневные сервисы"),
    )
    for keywords, label in keyword_groups:
        if any(keyword in text for keyword in keywords):
            return label

    return None


def _merchant_chain_label(value: str | None) -> str | None:
    text = _normalize_text(value)
    if not text:
        return None

    chain_keywords = (
        (("vkusvill", "вкусвилл"), "ВкусВилл"),
        (("perekrestok", "перекресток"), "Перекресток"),
        (("samokat", "самокат"), "Самокат"),
        (("yandex go", "яндекс go", "mos transport"), "Транспортные сервисы"),
        (("aeroexpress", "аэроэкспресс"), "Аэроэкспресс"),
        (("skuratov", "surf coffee"), "Кофейни"),
        (("karo", "афиша"), "Развлечения"),
        (("leroy merlin", "petrovich"), "Дом и ремонт"),
        (("golden apple", "l etoile", "hair project"), "Красота"),
        (("sportmaster",), "Спортмастер"),
        (("m video", "restore"), "Электроника"),
        (("gorzdrav", "invitro"), "Здоровье"),
        (("flowwow", "azalianow"), "Цветы"),
        (("avito", "yandex plus"), "Повседневные сервисы"),
        (("t bank", "insurance"), "Финансовые сервисы"),
    )
    for keywords, label in chain_keywords:
        if any(keyword in text for keyword in keywords):
            return label
    return None


def _time_slot(transaction: BankingTransaction) -> str:
    weekday_label = "Будни" if transaction.real_transaction_dttm.weekday() < 5 else "Выходные"
    hour = transaction.real_transaction_dttm.hour
    if 6 <= hour <= 11:
        daypart = "утром"
    elif 12 <= hour <= 17:
        daypart = "днем"
    elif 18 <= hour <= 22:
        daypart = "вечером"
    else:
        daypart = "поздно вечером"
    return f"{weekday_label} {daypart}"


def _strength_from_score(score: int, *, high: int, medium: int) -> str:
    if score >= high:
        return "high"
    if score >= medium:
        return "medium"
    return "low"


def _normalize_text(value: str | None) -> str:
    if value is None:
        return ""
    text = str(value).strip().lower().replace("/", " ")
    text = _TEXT_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()
