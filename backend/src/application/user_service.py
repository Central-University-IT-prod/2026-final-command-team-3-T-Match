from __future__ import annotations

import random
from typing import TYPE_CHECKING
from uuid import uuid4

from backend.src.application.ml_payloads import (
    serialize_gender_for_ml,
    serialize_transactions_for_ml,
)
from backend.src.application.recommendation_explanations import extract_user_interests
from backend.src.core.settings import settings
from backend.src.domain.exceptions import BadRequestError, EntityNotFoundError, UnauthorizedError
from backend.src.domain.interfaces.hash_creator_interface import HashCreatorInterface
from backend.src.domain.interfaces.ml_client_interface import MlClientInterface
from backend.src.domain.interfaces.photo_storage_interface import PhotoStorageInterface
from backend.src.domain.interfaces.repositories.banking_transaction_repository_interface import (
    BankingTransactionRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.base_repository_interface import (
    SortOrder,
)
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.domain.interfaces.token_creator_interface import TokenCreatorInterface
from backend.src.domain.interfaces.transaction_generator_interface import (
    TransactionGeneratorInterface,
)
from backend.src.models.audit_log import AuditAction
from backend.src.models.users import UserGender, UserRole, Users
from backend.src.schemas.auth import AuthResponse
from backend.src.schemas.users import (
    MockUserCredentialsResponse,
    MockUsersBatchResponse,
    PagedUsers,
    UserPhotoUploadResponse,
    UserProfileResponse,
    UsersMeUpdate,
    UsersRegister,
    UsersResponse,
)


class UsersService:
    _MOCK_FIRST_NAMES = {
        "MALE": ("Alex", "Dmitry", "Ivan", "Maxim", "Nikita", "Pavel", "Roman"),
        "FEMALE": ("Alina", "Anna", "Daria", "Elena", "Maria", "Olga", "Sofia"),
    }
    _MOCK_LAST_NAMES = {
        "MALE": ("Ivanov", "Petrov", "Smirnov", "Sokolov", "Volkov", "Lebedev"),
        "FEMALE": (
            "Ivanova",
            "Petrova",
            "Smirnova",
            "Sokolova",
            "Volkova",
            "Lebedeva",
        ),
    }

    if TYPE_CHECKING:
        from backend.src.application.audit_service import AuditService

    def __init__(
        self,
        repository: UserRepositoryInterface,
        token_creator: TokenCreatorInterface,
        hash_creator: HashCreatorInterface,
        transaction_repository: BankingTransactionRepositoryInterface,
        transaction_generator: TransactionGeneratorInterface,
        photo_storage: PhotoStorageInterface,
        ml_client: MlClientInterface,
        audit_service: AuditService | None = None,
    ):
        self.repository = repository
        self.token_creator = token_creator
        self.hash_creator = hash_creator
        self.transaction_repository = transaction_repository
        self.transaction_generator = transaction_generator
        self.photo_storage = photo_storage
        self.ml_client = ml_client
        self.audit_service = audit_service

    async def create_user(self, user_create) -> UsersResponse:
        password_hash = await self.hash_creator.create_hash(user_create.password)
        user = Users(
            email=user_create.email,
            password_hash=password_hash,
            gender=user_create.gender,
            first_name=(user_create.first_name if hasattr(user_create, "first_name") else None),
            last_name=(user_create.last_name if hasattr(user_create, "last_name") else None),
            age=user_create.age if hasattr(user_create, "age") else None,
            role=UserRole.USER,
        )
        user_read = await self.repository.create(user)
        return self._build_user_response(user_read)

    async def register_user(self, user_create: UsersRegister) -> tuple[AuthResponse, str, int]:
        user_read, _, _ = await self._create_registered_user(user_create)
        await self._audit(
            user_id=user_read.id,
            action=AuditAction.user_registered,
            entity_type="user",
            entity_id=user_read.id,
        )
        return await self._issue_tokens(user_read)

    async def generate_mock_users(
        self,
        count: int = 50,
        *,
        age_from: int = 18,
        age_to: int = 60,
    ) -> MockUsersBatchResponse:
        if age_from > age_to:
            raise BadRequestError("age_from must be less than or equal to age_to")

        generated_users: list[MockUserCredentialsResponse] = []
        reserved_emails: set[str] = set()

        for _ in range(count):
            mock_user = self._build_mock_user_registration(
                reserved_emails,
                age_from=age_from,
                age_to=age_to,
            )
            user_read, transactions, ml_vector_created = await self._create_registered_user(
                mock_user, fetch_photo=True
            )
            generated_users.append(
                MockUserCredentialsResponse(
                    **self._build_user_response(user_read).model_dump(),
                    password=mock_user.password,
                    transactions_created=len(transactions),
                    ml_vector_created=ml_vector_created,
                )
            )

        return MockUsersBatchResponse(total_created=len(generated_users), items=generated_users)

    async def sign_in_user(self, user) -> tuple[AuthResponse, str, int]:
        try:
            user_read = await self.repository.get_by_email(user.email)
        except EntityNotFoundError:
            raise UnauthorizedError("Токен отсутствует или невалиден") from None

        password_hash = await self.hash_creator.create_hash(user.password)
        if user_read.password_hash != password_hash:
            raise UnauthorizedError("Токен отсутствует или невалиден")

        await self._audit(
            user_id=user_read.id,
            action=AuditAction.user_login,
            entity_type="user",
            entity_id=user_read.id,
        )
        return await self._issue_tokens(user_read)

    async def refresh_user_tokens(self, refresh_token: str) -> tuple[AuthResponse, str, int]:
        user_id = await self.token_creator.verify_refresh_token(refresh_token)
        user_read = await self.repository.get(user_id)
        return await self._issue_tokens(user_read)

    async def _issue_tokens(self, user_read: Users) -> tuple[AuthResponse, str, int]:
        access_token, access_expires_in = await self.token_creator.create_access_token(user_read.id)
        refresh_token, refresh_expires_in = await self.token_creator.create_refresh_token(
            user_read.id
        )
        auth_response = AuthResponse(
            accessToken=access_token,
            expiresIn=access_expires_in,
            user=self._build_user_response(user_read),
        )
        return auth_response, refresh_token, refresh_expires_in

    async def get_users(self, page, size):
        offset = page * size
        limit = size
        users, total = await self.repository.get_all(
            limit, offset, "createdAt", order=SortOrder.ASC
        )
        return PagedUsers(
            items=[self._build_user_response(user) for user in users],
            total=total,
            page=page,
            size=size,
        )

    async def get_me(self, user_id: str) -> UserProfileResponse:
        user_read = await self.repository.get(user_id)
        return await self._build_user_profile_response(user_read)

    async def update_me(
        self,
        user_update: UsersMeUpdate,
        user_id: str,
    ) -> UserProfileResponse:
        current_user = await self.repository.get(user_id)
        update_data = user_update.model_dump(exclude_none=True)

        user_read = await self.repository.update(
            Users(
                id=user_id,
                email=current_user.email,
                password_hash=current_user.password_hash,
                gender=current_user.gender,
                first_name=update_data.get("first_name", current_user.first_name),
                last_name=update_data.get("last_name", current_user.last_name),
                age=update_data.get("age", current_user.age),
                photo_url=current_user.photo_url,
                role=current_user.role,
                createdAt=current_user.createdAt,
            )
        )
        await self._audit(
            user_id=user_id,
            action=AuditAction.user_profile_updated,
            entity_type="user",
            entity_id=user_id,
            details={"updated_fields": list(update_data.keys())},
        )
        return await self._build_user_profile_response(user_read)

    async def upload_me_photo(
        self,
        *,
        user_id: str,
        original_filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> UserPhotoUploadResponse:
        current_user = await self.repository.get(user_id)
        photo_url = await self.photo_storage.replace_user_photo(
            user_id=user_id,
            original_filename=original_filename,
            content_type=content_type,
            content=content,
        )
        user_read = await self.repository.update(
            Users(
                id=user_id,
                email=current_user.email,
                password_hash=current_user.password_hash,
                gender=current_user.gender,
                first_name=current_user.first_name,
                last_name=current_user.last_name,
                age=current_user.age,
                photo_url=photo_url,
                role=current_user.role,
                createdAt=current_user.createdAt,
            )
        )
        await self._audit(
            user_id=user_id,
            action=AuditAction.user_photo_uploaded,
            entity_type="user",
            entity_id=user_id,
        )
        return UserPhotoUploadResponse(
            photo_url=photo_url, user=self._build_user_response(user_read)
        )

    def _build_user_response(self, user_read: Users) -> UsersResponse:
        return UsersResponse.model_validate(user_read, from_attributes=True)

    async def _build_user_profile_response(self, user_read: Users) -> UserProfileResponse:
        transactions = await self.transaction_repository.list_all_by_user_id(user_read.id)
        interests = extract_user_interests(transactions)
        return UserProfileResponse(
            **self._build_user_response(user_read).model_dump(),
            user_interests=interests,
        )

    async def _create_registered_user(
        self, user_create: UsersRegister, *, fetch_photo: bool = False
    ) -> tuple[Users, list, bool]:
        password_hash = await self.hash_creator.create_hash(user_create.password)
        user = Users(
            email=user_create.email,
            password_hash=password_hash,
            gender=user_create.gender,
            first_name=user_create.first_name,
            last_name=user_create.last_name,
            age=user_create.age,
            role=UserRole.USER,
        )
        user_read = await self.repository.create(user)
        transactions = self.transaction_generator.generate_for_user(
            user_id=user_read.id,
            gender=user_read.gender,
            count=settings.mock_transactions_count,
        )
        await self.transaction_repository.create_many(transactions)

        if fetch_photo:
            # Best-effort: fetch a cat image and store as user's photo
            try:
                photo_url = await self._fetch_and_store_cat_photo(user_read.id)
                if photo_url:
                    user_read = await self.repository.update(
                        Users(
                            id=user_read.id,
                            email=user_read.email,
                            password_hash=user_read.password_hash,
                            gender=user_read.gender,
                            first_name=user_read.first_name,
                            last_name=user_read.last_name,
                            age=user_read.age,
                            photo_url=photo_url,
                            role=user_read.role,
                            createdAt=user_read.createdAt,
                        )
                    )
            except Exception:
                pass

        ml_vector_created = True
        try:
            await self.ml_client.create_user_vector(
                user_id=user_read.id,
                age=user_read.age,
                gender=serialize_gender_for_ml(user_read.gender),
                transactions=serialize_transactions_for_ml(transactions),
            )
        except Exception:
            ml_vector_created = False

        return user_read, transactions, ml_vector_created

    async def _fetch_and_store_cat_photo(self, user_id: str) -> str | None:
        """Fetch a cat image from thecatapi and store it via photo_storage. Returns stored photo_url or None."""
        import asyncio
        import json
        from urllib.parse import urlparse

        def _download_json_and_image(api_url: str):
            from urllib.request import Request, urlopen

            req = Request(api_url, headers={"User-Agent": "t-match-mock-generator/1.0"})
            with urlopen(req, timeout=10) as resp:
                raw = resp.read()
                data = json.loads(raw.decode("utf-8"))
                if not data:
                    return None, None, None
                image_url = data[0].get("url")
                if not image_url:
                    return None, None, None

            req2 = Request(image_url, headers={"User-Agent": "t-match-mock-generator/1.0"})
            with urlopen(req2, timeout=10) as resp2:
                content = resp2.read()
                info = resp2.info()
                ctype = (
                    info.get_content_type()
                    if hasattr(info, "get_content_type")
                    else info.get("Content-Type")
                )
                path = urlparse(image_url).path
                filename = path.rsplit("/", 1)[-1] if path else None
                return image_url, content, (ctype, filename)

        try:
            api_url = "https://api.thecatapi.com/v1/images/search?limit=1"
            image_url, content, meta = await asyncio.to_thread(_download_json_and_image, api_url)
            if not image_url or not content:
                return None

            content_type, filename = meta
            stored_url = await self.photo_storage.replace_user_photo(
                user_id=user_id,
                original_filename=filename,
                content_type=content_type,
                content=content,
            )
            return stored_url
        except Exception:
            return None

    def _build_mock_user_registration(
        self,
        reserved_emails: set[str],
        *,
        age_from: int = 18,
        age_to: int = 60,
    ) -> UsersRegister:
        gender = random.choice((UserGender.MALE, UserGender.FEMALE))
        first_name = random.choice(self._MOCK_FIRST_NAMES[gender.value])
        last_name = random.choice(self._MOCK_LAST_NAMES[gender.value])

        return UsersRegister(
            email=self._generate_mock_email(first_name, last_name, reserved_emails),
            password=self._generate_mock_password(),
            gender=gender,
            first_name=first_name,
            last_name=last_name,
            age=random.randint(age_from, age_to),
        )

    def _generate_mock_email(
        self,
        first_name: str,
        last_name: str,
        reserved_emails: set[str],
    ) -> str:
        email = ""
        while not email or email in reserved_emails:
            unique_suffix = uuid4().hex[:10]
            email = f"{first_name}.{last_name}.{unique_suffix}@example.com".lower()

        reserved_emails.add(email)
        return email

    def _generate_mock_password(self) -> str:
        return f"MockUser{uuid4().hex[:8]}!"

    async def _audit(self, **kwargs) -> None:
        if self.audit_service is None:
            return
        await self.audit_service.log(**kwargs)
