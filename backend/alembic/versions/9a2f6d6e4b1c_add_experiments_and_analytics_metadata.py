"""add experiment assignments and analytics metadata

Revision ID: 9a2f6d6e4b1c
Revises: 85880b5b4642
Create Date: 2026-03-16 19:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9a2f6d6e4b1c"
down_revision: str | None = "85880b5b4642"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_tables = set(inspector.get_table_names())

    if "experiment_assignments" not in existing_tables:
        op.create_table(
            "experiment_assignments",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("experiment_key", sa.String(), nullable=False),
            sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("variant", sa.String(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint(
                "experiment_key",
                "user_id",
                name="uq_experiment_assignments_user_key",
            ),
        )

    inspector = sa.inspect(conn)
    if "experiment_assignments" in set(inspector.get_table_names()):
        if not _has_index(
            inspector, "experiment_assignments", "ix_experiment_assignments_experiment_key"
        ):
            op.create_index(
                "ix_experiment_assignments_experiment_key",
                "experiment_assignments",
                ["experiment_key"],
                unique=False,
            )
        if not _has_index(inspector, "experiment_assignments", "ix_experiment_assignments_user_id"):
            op.create_index(
                "ix_experiment_assignments_user_id",
                "experiment_assignments",
                ["user_id"],
                unique=False,
            )

    recommendation_columns = {column["name"] for column in inspector.get_columns("recommendations")}
    if "experiment_key" not in recommendation_columns:
        op.add_column("recommendations", sa.Column("experiment_key", sa.String(), nullable=True))
    if "experiment_variant" not in recommendation_columns:
        op.add_column(
            "recommendations",
            sa.Column("experiment_variant", sa.String(), nullable=True),
        )
    if "model_version" not in recommendation_columns:
        op.add_column("recommendations", sa.Column("model_version", sa.String(), nullable=True))

    inspector = sa.inspect(conn)
    if not _has_index(inspector, "recommendations", "ix_recommendations_experiment_key"):
        op.create_index(
            "ix_recommendations_experiment_key",
            "recommendations",
            ["experiment_key"],
            unique=False,
        )
    if not _has_index(inspector, "recommendations", "ix_recommendations_experiment_variant"):
        op.create_index(
            "ix_recommendations_experiment_variant",
            "recommendations",
            ["experiment_variant"],
            unique=False,
        )

    match_columns = {column["name"] for column in inspector.get_columns("matches")}
    if "experiment_key" not in match_columns:
        op.add_column("matches", sa.Column("experiment_key", sa.String(), nullable=True))
    if "experiment_variant" not in match_columns:
        op.add_column("matches", sa.Column("experiment_variant", sa.String(), nullable=True))
    if "model_version" not in match_columns:
        op.add_column("matches", sa.Column("model_version", sa.String(), nullable=True))

    inspector = sa.inspect(conn)
    if not _has_index(inspector, "matches", "ix_matches_experiment_key"):
        op.create_index(
            "ix_matches_experiment_key",
            "matches",
            ["experiment_key"],
            unique=False,
        )
    if not _has_index(inspector, "matches", "ix_matches_experiment_variant"):
        op.create_index(
            "ix_matches_experiment_variant",
            "matches",
            ["experiment_variant"],
            unique=False,
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    if _has_index(inspector, "matches", "ix_matches_experiment_variant"):
        op.drop_index("ix_matches_experiment_variant", table_name="matches")
    if _has_index(inspector, "matches", "ix_matches_experiment_key"):
        op.drop_index("ix_matches_experiment_key", table_name="matches")

    match_columns = {column["name"] for column in inspector.get_columns("matches")}
    if "model_version" in match_columns:
        op.drop_column("matches", "model_version")
    if "experiment_variant" in match_columns:
        op.drop_column("matches", "experiment_variant")
    if "experiment_key" in match_columns:
        op.drop_column("matches", "experiment_key")

    inspector = sa.inspect(op.get_bind())
    if _has_index(inspector, "recommendations", "ix_recommendations_experiment_variant"):
        op.drop_index("ix_recommendations_experiment_variant", table_name="recommendations")
    if _has_index(inspector, "recommendations", "ix_recommendations_experiment_key"):
        op.drop_index("ix_recommendations_experiment_key", table_name="recommendations")

    recommendation_columns = {column["name"] for column in inspector.get_columns("recommendations")}
    if "model_version" in recommendation_columns:
        op.drop_column("recommendations", "model_version")
    if "experiment_variant" in recommendation_columns:
        op.drop_column("recommendations", "experiment_variant")
    if "experiment_key" in recommendation_columns:
        op.drop_column("recommendations", "experiment_key")

    inspector = sa.inspect(op.get_bind())
    if "experiment_assignments" in set(inspector.get_table_names()):
        if _has_index(inspector, "experiment_assignments", "ix_experiment_assignments_user_id"):
            op.drop_index(
                "ix_experiment_assignments_user_id",
                table_name="experiment_assignments",
            )
        if _has_index(
            inspector, "experiment_assignments", "ix_experiment_assignments_experiment_key"
        ):
            op.drop_index(
                "ix_experiment_assignments_experiment_key",
                table_name="experiment_assignments",
            )
        op.drop_table("experiment_assignments")
