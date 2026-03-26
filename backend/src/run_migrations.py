import asyncio
import os
import sys
from pathlib import Path

from backend.src.core.init_data import drop_all_in_database
from backend.src.core.settings import settings
from backend.src.infra.database.session import engine


async def _reset_database() -> None:
    await drop_all_in_database()
    await engine.dispose()
    print("Dropped all tables (drop_db_on_startup=true)", flush=True)


def _should_reset_database(args: list[str]) -> bool:
    return settings.drop_db_on_startup and args == ["upgrade", "head"]


def main() -> None:
    args = sys.argv[1:] or ["upgrade", "head"]
    if _should_reset_database(args):
        asyncio.run(_reset_database())

    backend_dir = Path(__file__).resolve().parent.parent
    os.chdir(backend_dir)
    alembic_ini = backend_dir / "alembic.ini"
    os.execvp("alembic", ["alembic", "-c", str(alembic_ini), *args])


if __name__ == "__main__":
    main()
