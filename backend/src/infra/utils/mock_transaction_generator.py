from __future__ import annotations

import csv
import hashlib
import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.src.domain.interfaces.transaction_generator_interface import (
    TransactionGeneratorInterface,
)
from backend.src.models.banking_transactions import BankingTransaction
from backend.src.models.users import UserGender


@dataclass(frozen=True)
class TransactionTemplate:
    merchant_type_code: str | None
    merchant_nm: str | None
    category_nm: str | None
    bucket: str


class MockTransactionGenerator(TransactionGeneratorInterface):
    def __init__(self, csv_path: str | None = None, window_days: int = 60):
        self.csv_path = csv_path
        self.window_days = window_days
        self._templates = self._load_templates()
        self._available_buckets = sorted({template.bucket for template in self._templates})

    def generate_for_user(
        self, user_id: str, gender: UserGender, count: int = 50
    ) -> list[BankingTransaction]:
        rng = random.Random(self._seed_for(user_id, gender))
        party_rk = self._party_rk(user_id)
        dominant_buckets = self._select_dominant_buckets(rng)

        transactions: list[BankingTransaction] = []
        for index in range(count):
            bucket = self._pick_bucket(rng, dominant_buckets)
            template = rng.choice(self._templates_by_bucket(bucket))
            transaction_dt = self._build_transaction_datetime(rng, bucket)
            transaction_rk = self._transaction_rk(
                user_id=user_id,
                index=index,
                merchant_nm=template.merchant_nm,
                transaction_dt=transaction_dt,
            )
            transactions.append(
                BankingTransaction(
                    user_id=user_id,
                    real_transaction_dttm=transaction_dt,
                    party_rk=party_rk,
                    transaction_rk=transaction_rk,
                    merchant_type_code=template.merchant_type_code,
                    merchant_nm=template.merchant_nm,
                    category_nm=template.category_nm,
                )
            )

        transactions.sort(key=lambda item: item.real_transaction_dttm, reverse=True)
        return transactions

    def _load_templates(self) -> list[TransactionTemplate]:
        csv_templates = self._load_templates_from_csv()
        if csv_templates:
            return csv_templates
        return self._built_in_templates()

    def _load_templates_from_csv(self) -> list[TransactionTemplate]:
        if not self.csv_path:
            return []

        path = Path(self.csv_path)
        if not path.exists() or not path.is_file():
            return []

        templates: list[TransactionTemplate] = []
        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            for row in reader:
                merchant_type_code = (row.get("merchant_type_code") or "").strip() or None
                merchant_nm = (row.get("merchant_nm") or "").strip() or None
                category_nm = (row.get("category_nm") or "").strip() or None
                bucket = self._bucket_for(category_nm, merchant_nm, merchant_type_code)
                templates.append(
                    TransactionTemplate(
                        merchant_type_code=merchant_type_code,
                        merchant_nm=merchant_nm,
                        category_nm=category_nm,
                        bucket=bucket,
                    )
                )
        return templates

    def _built_in_templates(self) -> list[TransactionTemplate]:
        raw_templates = [
            ("5411", "VkusVill", "Супермаркеты", "groceries"),
            ("5411", "Perekrestok", "Супермаркеты", "groceries"),
            ("5411", "MONETKA", "Супермаркеты", "groceries"),
            ("5499", "SAMOKAT", "Продукты", "groceries"),
            ("4111", "Mos.Transport", "Транспорт", "transport"),
            ("4121", "Yandex Go", "Транспорт", "transport"),
            ("4112", "Aeroexpress", "Транспорт", "transport"),
            ("5814", "Skuratov Coffee", "Кофейни", "coffee"),
            ("5814", "Surf Coffee", "Кофейни", "coffee"),
            ("5812", "Frank by Basta", "Рестораны", "restaurants"),
            ("5812", "Ramen Ten", "Рестораны", "restaurants"),
            ("5722", "ELEKOM", "Дом/Ремонт", "home"),
            ("5211", "Leroy Merlin", "Дом/Ремонт", "home"),
            ("5200", "Petrovich", "Дом/Ремонт", "home"),
            ("5992", "flowwow", "Цветы", "flowers"),
            ("5992", "AzaliaNow", "Цветы", "flowers"),
            ("7230", "Hair Project", "Красота", "beauty"),
            ("5977", "Golden Apple", "Красота", "beauty"),
            ("5977", "L'Etoile", "Красота", "beauty"),
            ("5964", "YM*avito", "Сервисные услуги", "services"),
            ("4899", "Yandex Plus", None, "services"),
            ("5734", "M.Video", "Электроника", "electronics"),
            ("5732", "re:Store", "Электроника", "electronics"),
            ("6050", "PIKE PAYMENT SERVICES", "Финансовые услуги", "finance"),
            ("6009", "ekapusta", None, "finance"),
            ("6300", "T-Bank Insurance", "Финансовые услуги", "finance"),
            ("5912", "Gorzdrav", "Аптеки", "health"),
            ("8099", "INVITRO", "Медицина", "health"),
            ("5947", "Leonardo", "Хобби", "hobby"),
            ("5941", "Sportmaster", "Спорт", "sport"),
            ("7832", "KARO", "Развлечения", "entertainment"),
            ("7922", "Yandex Afisha", "Развлечения", "entertainment"),
        ]
        return [
            TransactionTemplate(
                merchant_type_code=merchant_type_code,
                merchant_nm=merchant_nm,
                category_nm=category_nm,
                bucket=bucket,
            )
            for merchant_type_code, merchant_nm, category_nm, bucket in raw_templates
        ]

    def _select_dominant_buckets(self, rng: random.Random) -> list[str]:
        weighted_population = [
            ("groceries", 12),
            ("transport", 11),
            ("coffee", 8),
            ("restaurants", 8),
            ("home", 6),
            ("flowers", 4),
            ("beauty", 5),
            ("services", 8),
            ("electronics", 5),
            ("finance", 6),
            ("health", 4),
            ("hobby", 3),
            ("sport", 3),
            ("entertainment", 5),
        ]
        population = [
            bucket for bucket, _ in weighted_population if bucket in self._available_buckets
        ]
        weights = [
            weight for bucket, weight in weighted_population if bucket in self._available_buckets
        ]
        chosen: list[str] = []
        max_bucket_count = max(1, min(4, len(population)))
        min_bucket_count = 1 if max_bucket_count == 1 else 2
        bucket_count = rng.randint(min_bucket_count, max_bucket_count)
        while len(chosen) < bucket_count:
            bucket = rng.choices(population, weights=weights, k=1)[0]
            if bucket not in chosen:
                chosen.append(bucket)
        return chosen

    def _pick_bucket(self, rng: random.Random, dominant_buckets: list[str]) -> str:
        if rng.random() < 0.75:
            return rng.choice(dominant_buckets)
        return rng.choice(self._available_buckets)

    def _templates_by_bucket(self, bucket: str) -> list[TransactionTemplate]:
        bucket_templates = [template for template in self._templates if template.bucket == bucket]
        return bucket_templates or self._templates

    def _build_transaction_datetime(self, rng: random.Random, bucket: str) -> datetime:
        now = datetime.now(UTC)
        days_ago = rng.randint(0, max(self.window_days - 1, 0))
        base_date = now - timedelta(days=days_ago)

        hour_ranges = {
            "transport": (7, 21),
            "coffee": (8, 18),
            "restaurants": (12, 23),
            "groceries": (9, 22),
            "beauty": (10, 20),
            "flowers": (10, 21),
            "finance": (9, 18),
            "home": (10, 21),
            "services": (9, 23),
            "electronics": (11, 21),
            "health": (9, 20),
            "hobby": (11, 20),
            "sport": (7, 22),
            "entertainment": (12, 23),
        }
        start_hour, end_hour = hour_ranges.get(bucket, (9, 21))
        transaction_hour = rng.randint(start_hour, end_hour)
        transaction_minute = rng.randint(0, 59)
        transaction_second = rng.randint(0, 59)
        return base_date.replace(
            hour=transaction_hour,
            minute=transaction_minute,
            second=transaction_second,
            microsecond=0,
        )

    def _bucket_for(
        self,
        category_nm: str | None,
        merchant_nm: str | None,
        merchant_type_code: str | None,
    ) -> str:
        haystack = " ".join(
            part.lower()
            for part in (category_nm or "", merchant_nm or "", merchant_type_code or "")
            if part
        )
        keywords = {
            "groceries": (
                "супермаркет",
                "продукт",
                "5411",
                "5499",
                "monetka",
                "perekrestok",
            ),
            "transport": ("транспорт", "4111", "4112", "4121", "metro", "go"),
            "coffee": ("кофе", "кофейн", "5814"),
            "restaurants": ("ресторан", "еда", "5812", "доставка"),
            "home": ("дом", "ремонт", "5211", "5200", "5722"),
            "flowers": ("цвет", "5992"),
            "beauty": ("красота", "7230", "5977"),
            "services": ("сервис", "4899", "5964"),
            "electronics": ("электрон", "5732", "5734"),
            "finance": ("финанс", "6009", "6050", "6300"),
            "health": ("аптек", "мед", "5912", "8099"),
            "hobby": ("хобби", "5947"),
            "sport": ("спорт", "5941"),
            "entertainment": ("развлеч", "7832", "7922"),
        }
        for bucket, bucket_keywords in keywords.items():
            if any(keyword in haystack for keyword in bucket_keywords):
                return bucket
        return "services"

    def _seed_for(self, user_id: str, gender: UserGender) -> int:
        digest = hashlib.sha256(f"{user_id}:{gender.value}:transactions".encode()).hexdigest()
        return int(digest[:16], 16)

    def _party_rk(self, user_id: str) -> str:
        return hashlib.sha256(f"party:{user_id}".encode()).hexdigest()

    def _transaction_rk(
        self,
        user_id: str,
        index: int,
        merchant_nm: str | None,
        transaction_dt: datetime,
    ) -> str:
        payload = f"{user_id}:{index}:{merchant_nm or 'unknown'}:{transaction_dt.isoformat()}"
        return hashlib.sha256(payload.encode()).hexdigest()
