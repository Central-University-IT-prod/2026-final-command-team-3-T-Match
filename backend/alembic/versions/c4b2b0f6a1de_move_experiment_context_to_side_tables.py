"""move experiment context to side tables

Revision ID: c4b2b0f6a1de
Revises: 9a2f6d6e4b1c
Create Date: 2026-03-17 00:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4b2b0f6a1de"
down_revision: str | None = "9a2f6d6e4b1c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in set(inspector.get_table_names())


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(index["name"] == index_name for index in inspector.get_indexes(table_name))


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)

    if not _has_table(inspector, "recommendation_experiment_contexts"):
        op.create_table(
            "recommendation_experiment_contexts",
            sa.Column(
                "recommendation_id",
                sa.String(),
                sa.ForeignKey("recommendations.id"),
                primary_key=True,
                nullable=False,
            ),
            sa.Column("experiment_key", sa.String(), nullable=False),
            sa.Column("variant", sa.String(), nullable=False),
            sa.Column("model_version", sa.String(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
        )

    if not _has_table(inspector, "match_experiment_contexts"):
        op.create_table(
            "match_experiment_contexts",
            sa.Column(
                "match_id",
                sa.String(),
                sa.ForeignKey("matches.id"),
                primary_key=True,
                nullable=False,
            ),
            sa.Column("experiment_key", sa.String(), nullable=False),
            sa.Column("variant", sa.String(), nullable=False),
            sa.Column("model_version", sa.String(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
        )

    inspector = sa.inspect(conn)
    if not _has_index(
        inspector,
        "recommendation_experiment_contexts",
        "ix_recommendation_experiment_contexts_experiment_key",
    ):
        op.create_index(
            "ix_recommendation_experiment_contexts_experiment_key",
            "recommendation_experiment_contexts",
            ["experiment_key"],
            unique=False,
        )
    if not _has_index(
        inspector,
        "recommendation_experiment_contexts",
        "ix_recommendation_experiment_contexts_variant",
    ):
        op.create_index(
            "ix_recommendation_experiment_contexts_variant",
            "recommendation_experiment_contexts",
            ["variant"],
            unique=False,
        )
    if not _has_index(
        inspector,
        "match_experiment_contexts",
        "ix_match_experiment_contexts_experiment_key",
    ):
        op.create_index(
            "ix_match_experiment_contexts_experiment_key",
            "match_experiment_contexts",
            ["experiment_key"],
            unique=False,
        )
    if not _has_index(
        inspector,
        "match_experiment_contexts",
        "ix_match_experiment_contexts_variant",
    ):
        op.create_index(
            "ix_match_experiment_contexts_variant",
            "match_experiment_contexts",
            ["variant"],
            unique=False,
        )

    inspector = sa.inspect(conn)
    if _has_column(inspector, "recommendations", "experiment_key") and _has_column(
        inspector, "recommendations", "experiment_variant"
    ):
        op.execute("""
            INSERT INTO recommendation_experiment_contexts (
                recommendation_id,
                experiment_key,
                variant,
                model_version,
                created_at
            )
            SELECT
                id,
                experiment_key,
                experiment_variant,
                model_version,
                created_at
            FROM recommendations
            WHERE experiment_key IS NOT NULL AND experiment_variant IS NOT NULL
            ON CONFLICT (recommendation_id) DO NOTHING
            """)

    if _has_column(inspector, "matches", "experiment_key") and _has_column(
        inspector, "matches", "experiment_variant"
    ):
        op.execute("""
            INSERT INTO match_experiment_contexts (
                match_id,
                experiment_key,
                variant,
                model_version,
                created_at
            )
            SELECT
                id,
                experiment_key,
                experiment_variant,
                model_version,
                created_at
            FROM matches
            WHERE experiment_key IS NOT NULL AND experiment_variant IS NOT NULL
            ON CONFLICT (match_id) DO NOTHING
            """)

    inspector = sa.inspect(conn)
    if _has_index(inspector, "matches", "ix_matches_experiment_variant"):
        op.drop_index("ix_matches_experiment_variant", table_name="matches")
    if _has_index(inspector, "matches", "ix_matches_experiment_key"):
        op.drop_index("ix_matches_experiment_key", table_name="matches")
    if _has_column(inspector, "matches", "model_version"):
        op.drop_column("matches", "model_version")
    if _has_column(inspector, "matches", "experiment_variant"):
        op.drop_column("matches", "experiment_variant")
    if _has_column(inspector, "matches", "experiment_key"):
        op.drop_column("matches", "experiment_key")

    inspector = sa.inspect(conn)
    if _has_index(inspector, "recommendations", "ix_recommendations_experiment_variant"):
        op.drop_index("ix_recommendations_experiment_variant", table_name="recommendations")
    if _has_index(inspector, "recommendations", "ix_recommendations_experiment_key"):
        op.drop_index("ix_recommendations_experiment_key", table_name="recommendations")
    if _has_column(inspector, "recommendations", "model_version"):
        op.drop_column("recommendations", "model_version")
    if _has_column(inspector, "recommendations", "experiment_variant"):
        op.drop_column("recommendations", "experiment_variant")
    if _has_column(inspector, "recommendations", "experiment_key"):
        op.drop_column("recommendations", "experiment_key")


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)

    if not _has_column(inspector, "recommendations", "experiment_key"):
        op.add_column("recommendations", sa.Column("experiment_key", sa.String(), nullable=True))
    if not _has_column(inspector, "recommendations", "experiment_variant"):
        op.add_column(
            "recommendations",
            sa.Column("experiment_variant", sa.String(), nullable=True),
        )
    if not _has_column(inspector, "recommendations", "model_version"):
        op.add_column("recommendations", sa.Column("model_version", sa.String(), nullable=True))

    if not _has_column(inspector, "matches", "experiment_key"):
        op.add_column("matches", sa.Column("experiment_key", sa.String(), nullable=True))
    if not _has_column(inspector, "matches", "experiment_variant"):
        op.add_column("matches", sa.Column("experiment_variant", sa.String(), nullable=True))
    if not _has_column(inspector, "matches", "model_version"):
        op.add_column("matches", sa.Column("model_version", sa.String(), nullable=True))

    op.execute("""
        UPDATE recommendations AS r
        SET
            experiment_key = c.experiment_key,
            experiment_variant = c.variant,
            model_version = c.model_version
        FROM recommendation_experiment_contexts AS c
        WHERE r.id = c.recommendation_id
        """)
    op.execute("""
        UPDATE matches AS m
        SET
            experiment_key = c.experiment_key,
            experiment_variant = c.variant,
            model_version = c.model_version
        FROM match_experiment_contexts AS c
        WHERE m.id = c.match_id
        """)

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

    inspector = sa.inspect(conn)
    if _has_table(inspector, "match_experiment_contexts"):
        if _has_index(
            inspector,
            "match_experiment_contexts",
            "ix_match_experiment_contexts_variant",
        ):
            op.drop_index(
                "ix_match_experiment_contexts_variant",
                table_name="match_experiment_contexts",
            )
        if _has_index(
            inspector,
            "match_experiment_contexts",
            "ix_match_experiment_contexts_experiment_key",
        ):
            op.drop_index(
                "ix_match_experiment_contexts_experiment_key",
                table_name="match_experiment_contexts",
            )
        op.drop_table("match_experiment_contexts")

    if _has_table(inspector, "recommendation_experiment_contexts"):
        if _has_index(
            inspector,
            "recommendation_experiment_contexts",
            "ix_recommendation_experiment_contexts_variant",
        ):
            op.drop_index(
                "ix_recommendation_experiment_contexts_variant",
                table_name="recommendation_experiment_contexts",
            )
        if _has_index(
            inspector,
            "recommendation_experiment_contexts",
            "ix_recommendation_experiment_contexts_experiment_key",
        ):
            op.drop_index(
                "ix_recommendation_experiment_contexts_experiment_key",
                table_name="recommendation_experiment_contexts",
            )
        op.drop_table("recommendation_experiment_contexts")
