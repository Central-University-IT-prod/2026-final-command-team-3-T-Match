import uuid

from backend.src.core.settings import settings
from backend.src.infra.database.session import engine
from backend.src.infra.utils.hash_creator import HashCreator
from backend.src.models.banking_transactions import BankingTransaction  # noqa: F401
from backend.src.models.blocks import Block  # noqa: F401
from backend.src.models.conversations import Conversation  # noqa: F401
from backend.src.models.matches import Match  # noqa: F401
from backend.src.models.messages import Message  # noqa: F401
from backend.src.models.recommendations import Recommendation  # noqa: F401
from backend.src.models.user_actions import UserAction  # noqa: F401
from backend.src.models.users import UserGender, UserRole, Users
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import SQLModel, select


async def add_super_admin(hash_creator: HashCreator, session: AsyncSession) -> None:
    res = await session.execute(select(Users).where(Users.email == settings.admin_email))
    obj = res.scalar_one_or_none()
    if obj is None:
        first_name, last_name = _split_full_name(settings.admin_fullname)
        user_db = Users(
            id=str(uuid.uuid4()),
            email=settings.admin_email,
            password_hash=await hash_creator.create_hash(settings.admin_password),
            gender=UserGender.MALE,
            first_name=first_name,
            last_name=last_name,
            age=30,
            role=UserRole.ADMIN,
        )
        session.add(user_db)
        await session.commit()


def _split_full_name(full_name: str) -> tuple[str | None, str | None]:
    parts = [part for part in full_name.split() if part]
    if not parts:
        return None, None

    first_name = parts[0]
    last_name = " ".join(parts[1:]) or None
    return first_name, last_name


async def drop_all_in_database() -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))


async def create_tables_and_mv(db_engine=None) -> None:
    target = db_engine or engine
    async with target.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS first_name TEXT"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_name TEXT"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS age INTEGER"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo_url TEXT"))
