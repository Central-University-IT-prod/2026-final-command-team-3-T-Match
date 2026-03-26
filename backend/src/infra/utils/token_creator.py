from datetime import UTC, datetime

import jwt
from backend.src.core.settings import settings
from backend.src.domain.exceptions import UnauthorizedError
from backend.src.domain.interfaces.token_creator_interface import TokenCreatorInterface
from backend.src.infra.database.repositories.user_repository import UserRepository


class TokenCreator(TokenCreatorInterface):
    def __init__(self, secret_key: str, algorithm: str, repository: UserRepository):
        self.secret_key = secret_key
        self.algorithm = algorithm
        self.repository = repository

    async def create_access_token(self, user_id: str) -> tuple[str, int]:
        now = int(datetime.now(UTC).timestamp())
        expire = now + settings.access_token_ttl_seconds
        payload = {
            "sub": user_id,
            # "role": user.role.value,
            "type": "access",
            "iat": now,
            "exp": expire,
        }
        token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
        return token, expire

    async def create_refresh_token(self, user_id: str) -> tuple[str, int]:
        now = int(datetime.now(UTC).timestamp())
        expire = now + settings.refresh_token_ttl_seconds
        payload = {
            "sub": user_id,
            "type": "refresh",
            "iat": now,
            "exp": expire,
        }
        token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
        return token, expire

    async def verify_access_token(self, token: str) -> str:
        return await self._verify_token(token, expected_type="access")

    async def verify_refresh_token(self, token: str) -> str:
        return await self._verify_token(token, expected_type="refresh")

    async def _verify_token(self, token: str, expected_type: str) -> str:
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            if payload.get("type") != expected_type:
                raise jwt.PyJWTError
            user_id = payload.get("sub")
            if not user_id or not await self.repository.get(user_id):
                raise jwt.PyJWTError
            return user_id
        except jwt.PyJWTError:
            raise UnauthorizedError from None
