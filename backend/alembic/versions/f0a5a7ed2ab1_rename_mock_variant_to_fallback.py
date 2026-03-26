"""rename mock variant to fallback

Revision ID: f0a5a7ed2ab1
Revises: c4b2b0f6a1de
Create Date: 2026-03-17 09:30:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f0a5a7ed2ab1"
down_revision: str | None = "c4b2b0f6a1de"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE experiment_assignments SET variant = 'fallback' WHERE variant = 'mock'")
    op.execute(
        "UPDATE recommendation_experiment_contexts SET variant = 'fallback' WHERE variant = 'mock'"
    )
    op.execute("UPDATE match_experiment_contexts SET variant = 'fallback' WHERE variant = 'mock'")


def downgrade() -> None:
    op.execute("UPDATE experiment_assignments SET variant = 'mock' WHERE variant = 'fallback'")
    op.execute(
        "UPDATE recommendation_experiment_contexts SET variant = 'mock' WHERE variant = 'fallback'"
    )
    op.execute("UPDATE match_experiment_contexts SET variant = 'mock' WHERE variant = 'fallback'")
