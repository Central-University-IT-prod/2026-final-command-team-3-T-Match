import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool
from sqlmodel import SQLModel

from alembic import context

# Add project root to path so we can import models
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

# Import all models to register them with SQLModel.metadata
from backend.src.models.banking_transactions import BankingTransaction  # noqa: F401, E402
from backend.src.models.blocks import Block  # noqa: F401, E402
from backend.src.models.conversations import Conversation  # noqa: F401, E402
from backend.src.models.experiment_assignments import ExperimentAssignment  # noqa: F401, E402
from backend.src.models.match_experiment_contexts import MatchExperimentContext  # noqa: F401, E402
from backend.src.models.matches import Match  # noqa: F401, E402
from backend.src.models.messages import Message  # noqa: F401, E402
from backend.src.models.recommendation_experiment_contexts import (  # noqa: F401, E402
    RecommendationExperimentContext,
)
from backend.src.models.recommendations import Recommendation  # noqa: F401, E402
from backend.src.models.user_actions import UserAction  # noqa: F401, E402
from backend.src.models.users import Users  # noqa: F401, E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata


def get_sync_url() -> str:
    """Build sync PostgreSQL URL from environment variables."""
    db_user = os.environ["DB_USER"]
    db_password = os.environ["DB_PASSWORD"]
    db_host = os.environ["DB_HOST"]
    db_port = os.environ["DB_PORT"]
    db_name = os.environ["DB_NAME"]
    return f"DB_USER:REDACTED_PASSWORD@{db_host}:{db_port}/{db_name}"


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_sync_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_sync_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
