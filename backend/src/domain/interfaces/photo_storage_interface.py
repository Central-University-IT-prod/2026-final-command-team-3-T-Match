from abc import abstractmethod
from typing import Protocol


class PhotoStorageInterface(Protocol):
    @abstractmethod
    async def replace_user_photo(
        self,
        *,
        user_id: str,
        original_filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> str: ...
