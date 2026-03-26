from backend.src.domain.exceptions import EntityNotFoundError
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.users import Users
from sqlalchemy import select


class UserRepository(BaseRepository, UserRepositoryInterface):
    async def get_by_email(self, email: str) -> Users:
        stmt = select(self.model).where(self.model.email == email)
        result = await self.session.execute(stmt)
        obj = result.scalar_one_or_none()
        if obj is None:
            raise EntityNotFoundError
        return self.read_schema.model_validate(obj, from_attributes=True)
