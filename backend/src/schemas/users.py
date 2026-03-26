from backend.src.models.users import UserGender
from pydantic import BaseModel, EmailStr, Field


class UsersRegister(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=72)
    gender: UserGender
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    age: int | None = Field(default=None, ge=18, le=100)


class UsersCreate(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=72)
    gender: UserGender
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    age: int | None = Field(default=None, ge=18, le=100)
    # role: UserRole | None


class UsersMeUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    age: int | None = Field(default=None, ge=18, le=100)


class UsersLogin(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=72)


class UsersResponse(BaseModel):
    id: str
    email: str
    gender: UserGender
    first_name: str | None
    last_name: str | None
    age: int | None
    photo_url: str | None
    # role: UserRole


class UserProfileResponse(UsersResponse):
    user_interests: list[str]


class UserPhotoUploadResponse(BaseModel):
    photo_url: str
    user: UsersResponse


class PagedUsers(BaseModel):
    items: list[UsersResponse]
    total: int
    page: int
    size: int


class MockUserCredentialsResponse(UsersResponse):
    password: str = Field(min_length=8, max_length=72)
    transactions_created: int = Field(ge=0)
    ml_vector_created: bool


class MockUsersBatchResponse(BaseModel):
    total_created: int = Field(ge=0)
    items: list[MockUserCredentialsResponse]
