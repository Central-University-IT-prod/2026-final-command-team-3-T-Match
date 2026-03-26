from collections.abc import Iterable

from backend.src.models.banking_transactions import BankingTransaction
from backend.src.models.users import UserGender

_UNKNOWN_MCC = 1
_UNKNOWN_CATEGORY = 0

_CATEGORY_NAMES = (
    "Авиабилеты",
    "Автоуслуги",
    "Аптеки",
    "Аренда авто",
    "Госсборы",
    "Дом/Ремонт",
    "Ж/д билеты",
    "Животные",
    "Кино",
    "Книги",
    "Красота",
    "Медицинские услуги",
    "Музыка",
    "НКО",
    "Образование",
    "Одежда/Обувь",
    "Отели",
    "Развлечения",
    "Разные товары",
    "Рестораны",
    "Связь/Телеком",
    "Сервисные услуги",
    "Спорттовары",
    "Сувениры",
    "Супермаркеты",
    "Топливо",
    "Транспорт",
    "Турагентства",
    "Фаст Фуд",
    "Финансовые услуги",
    "Фото/Видео",
    "Цветы",
    "Частные услуги",
)

_CATEGORY_TO_ID = {name.lower(): index for index, name in enumerate(_CATEGORY_NAMES, start=1)}
_CATEGORY_ALIASES = {
    "кафе": "рестораны",
    "кофейни": "рестораны",
    "кофе": "рестораны",
    "продукты": "супермаркеты",
    "супермаркет": "супермаркеты",
}


def serialize_transactions_for_ml(transactions: Iterable[object]) -> dict[str, object]:
    rows: list[dict[str, int | str]] = []
    for transaction in transactions:
        item = _coerce_transaction(transaction)
        if item.is_visible is False:
            continue
        rows.append(_serialize_transaction_row(item))

    return {
        "mcc": [int(row["mcc"]) for row in rows],
        "cat": [int(row["cat"]) for row in rows],
        "raw_merchants": [str(row["raw_merchant"]) for row in rows],
        "hour": [int(row["hour"]) for row in rows],
        "dow": [int(row["dow"]) for row in rows],
        "month": [int(row["month"]) for row in rows],
    }


def serialize_gender_for_ml(gender: UserGender | str | None) -> str | None:
    if gender is None:
        return None
    if isinstance(gender, UserGender):
        return gender.value
    return str(gender)


def _coerce_transaction(transaction: object) -> BankingTransaction:
    if isinstance(transaction, BankingTransaction):
        return transaction
    if hasattr(transaction, "model_dump"):
        return BankingTransaction.model_validate(transaction.model_dump())
    return BankingTransaction.model_validate(dict(transaction))


def _coerce_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value

    text = str(value).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _serialize_transaction_row(item: BankingTransaction) -> dict[str, int | str]:
    merchant_code = _coerce_int(item.merchant_type_code)
    category_code = _category_code(item.category_nm)
    dttm = item.real_transaction_dttm

    return {
        "mcc": merchant_code if merchant_code is not None else _UNKNOWN_MCC,
        "cat": category_code if category_code is not None else _UNKNOWN_CATEGORY,
        "raw_merchant": str(item.merchant_nm or ""),
        "hour": dttm.hour,
        "dow": dttm.weekday(),
        "month": dttm.month - 1,
    }


def _category_code(value: object) -> int | None:
    numeric = _coerce_int(value)
    if numeric is not None:
        return numeric if 0 <= numeric <= len(_CATEGORY_NAMES) else 0
    if value is None:
        return None

    text = str(value).strip().lower()
    if not text:
        return None
    canonical = _CATEGORY_ALIASES.get(text, text)
    return _CATEGORY_TO_ID.get(canonical, 0)
