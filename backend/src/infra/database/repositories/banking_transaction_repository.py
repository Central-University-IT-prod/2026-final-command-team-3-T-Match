from backend.src.domain.interfaces.repositories.banking_transaction_repository_interface import (
    BankingTransactionRepositoryInterface,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.banking_transactions import BankingTransaction
from sqlalchemy import desc, func, select


class BankingTransactionRepository(BaseRepository, BankingTransactionRepositoryInterface):
    async def create_many(self, transactions: list[BankingTransaction]) -> list[BankingTransaction]:
        if not transactions:
            return []

        db_transactions = [self.model(**transaction.model_dump()) for transaction in transactions]
        self.session.add_all(db_transactions)
        await self.session.commit()

        for transaction in db_transactions:
            await self.session.refresh(transaction)

        return [
            self.read_schema.model_validate(transaction, from_attributes=True)
            for transaction in db_transactions
        ]

    async def list_by_user_id(
        self, user_id: str, limit: int, offset: int
    ) -> tuple[list[BankingTransaction], int]:
        stmt = (
            select(self.model)
            .where(self.model.user_id == user_id)
            .order_by(desc(self.model.real_transaction_dttm), desc(self.model.id))
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        items = result.scalars().all()

        count_stmt = (
            select(func.count()).select_from(self.model).where(self.model.user_id == user_id)
        )
        total = await self.session.scalar(count_stmt)

        return [
            self.read_schema.model_validate(item, from_attributes=True) for item in items
        ], total or 0

    async def list_all_by_user_id(self, user_id: str) -> list[BankingTransaction]:
        stmt = (
            select(self.model)
            .where(self.model.user_id == user_id)
            .order_by(desc(self.model.real_transaction_dttm), desc(self.model.id))
        )
        result = await self.session.execute(stmt)
        items = result.scalars().all()
        return [self.read_schema.model_validate(item, from_attributes=True) for item in items]

    async def import_for_user(self, transactions: list[BankingTransaction]) -> tuple[int, int]:
        if not transactions:
            return 0, 0

        transaction_rks = [transaction.transaction_rk for transaction in transactions]
        existing_stmt = select(self.model.transaction_rk).where(
            self.model.transaction_rk.in_(transaction_rks)
        )
        existing = set((await self.session.execute(existing_stmt)).scalars().all())

        new_transactions = [
            self.model(**transaction.model_dump())
            for transaction in transactions
            if transaction.transaction_rk not in existing
        ]

        if new_transactions:
            self.session.add_all(new_transactions)
            await self.session.commit()

        return len(new_transactions), len(transactions) - len(new_transactions)

    async def get_by_id_for_user(
        self, transaction_id: str, user_id: str
    ) -> BankingTransaction | None:
        stmt = select(self.model).where(
            self.model.id == transaction_id,
            self.model.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        item = result.scalar_one_or_none()
        if item is None:
            return None
        return self.read_schema.model_validate(item, from_attributes=True)

    async def set_visibility(
        self, transaction_id: str, user_id: str, is_visible: bool
    ) -> BankingTransaction | None:
        existing = await self.get_by_id_for_user(transaction_id, user_id)
        if existing is None:
            return None

        await self.session.execute(
            self.model.__table__.update()
            .where(
                self.model.id == transaction_id,
                self.model.user_id == user_id,
            )
            .values(is_visible=is_visible)
        )
        await self.session.commit()
        return await self.get_by_id_for_user(transaction_id, user_id)
