from pathlib import Path
from uuid import uuid4

from backend.src.core.settings import settings
from backend.src.domain.exceptions import BadRequestError
from backend.src.domain.interfaces.photo_storage_interface import PhotoStorageInterface


class LocalPhotoStorage(PhotoStorageInterface):
    _allowed_content_types = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
    }
    _allowed_extensions = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

    def __init__(self, root_dir: Path, base_url_prefix: str = "/static") -> None:
        self.root_dir = root_dir
        self.base_url_prefix = base_url_prefix.rstrip("/")
        self.user_photos_dir = self.root_dir / "uploads" / "users"
        self.user_photos_dir.mkdir(parents=True, exist_ok=True)

    async def replace_user_photo(
        self,
        *,
        user_id: str,
        original_filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> str:
        if not content:
            raise BadRequestError("Файл изображения пустой")

        if len(content) > settings.user_photo_max_size_bytes:
            raise BadRequestError("Файл изображения слишком большой")

        suffix = self._resolve_suffix(
            original_filename=original_filename, content_type=content_type
        )
        user_dir = self.user_photos_dir / user_id
        user_dir.mkdir(parents=True, exist_ok=True)

        for existing_file in user_dir.iterdir():
            if existing_file.is_file():
                existing_file.unlink()

        filename = f"photo-{uuid4().hex}{suffix}"
        file_path = user_dir / filename
        file_path.write_bytes(content)

        relative_path = file_path.relative_to(self.root_dir).as_posix()
        return f"{self.base_url_prefix}/{relative_path}"

    def _resolve_suffix(self, *, original_filename: str | None, content_type: str | None) -> str:
        if content_type in self._allowed_content_types:
            return self._allowed_content_types[content_type]

        suffix = Path(original_filename or "").suffix.lower()
        if suffix == ".jpeg":
            return ".jpg"
        if suffix in self._allowed_extensions:
            return suffix

        raise BadRequestError("Поддерживаются только изображения jpg, png, webp и gif")
