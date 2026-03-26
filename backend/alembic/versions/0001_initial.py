"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-03-15

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENUM_DEFS = [
    ("usergender", ("MALE", "FEMALE")),
    ("userrole", ("ADMIN", "USER")),
    ("matchstatus", ("active", "closed", "blocked")),
    ("conversationstatus", ("active", "closed", "blocked")),
    (
        "recommendationstatus",
        ("new", "shown", "liked", "disliked", "skipped", "blocked", "matched"),
    ),
    ("actiontype", ("like", "dislike")),
]


def _create_enums() -> None:
    for name, values in ENUM_DEFS:
        labels = ", ".join(f"'{v}'" for v in values)
        op.execute(
            f"DO $$ BEGIN CREATE TYPE {name} AS ENUM ({labels}); "
            f"EXCEPTION WHEN duplicate_object THEN null; END $$"
        )


def _drop_enums() -> None:
    for name, _ in reversed(ENUM_DEFS):
        op.execute(f"DROP TYPE IF EXISTS {name}")


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_tables = set(inspector.get_table_names())

    _create_enums()

    usergender = postgresql.ENUM("MALE", "FEMALE", name="usergender", create_type=False)
    userrole = postgresql.ENUM(
        "ADMIN",
        "USER",
        name="userrole",
        create_type=False,
    )
    matchstatus = postgresql.ENUM(
        "active",
        "closed",
        "blocked",
        name="matchstatus",
        create_type=False,
    )
    conversationstatus = postgresql.ENUM(
        "active",
        "closed",
        "blocked",
        name="conversationstatus",
        create_type=False,
    )
    recommendationstatus = postgresql.ENUM(
        "new",
        "shown",
        "liked",
        "disliked",
        "skipped",
        "blocked",
        "matched",
        name="recommendationstatus",
        create_type=False,
    )
    actiontype = postgresql.ENUM("like", "dislike", name="actiontype", create_type=False)

    if "users" not in existing_tables:
        op.create_table(
            "users",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("email", sa.String(), nullable=False),
            sa.Column("password_hash", sa.String(), nullable=False),
            sa.Column("gender", usergender, nullable=False),
            sa.Column("first_name", sa.Text(), nullable=True),
            sa.Column("last_name", sa.Text(), nullable=True),
            sa.Column("age", sa.Integer(), nullable=True),
            sa.Column("photo_url", sa.Text(), nullable=True),
            sa.Column("role", userrole, nullable=False, server_default="USER"),
            sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)
    else:
        existing_cols = {c["name"] for c in inspector.get_columns("users")}
        if "first_name" not in existing_cols:
            op.add_column("users", sa.Column("first_name", sa.Text(), nullable=True))
        if "last_name" not in existing_cols:
            op.add_column("users", sa.Column("last_name", sa.Text(), nullable=True))
        if "age" not in existing_cols:
            op.add_column("users", sa.Column("age", sa.Integer(), nullable=True))
        if "photo_url" not in existing_cols:
            op.add_column("users", sa.Column("photo_url", sa.Text(), nullable=True))

    if "banking_transactions" not in existing_tables:
        op.create_table(
            "banking_transactions",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("real_transaction_dttm", sa.DateTime(timezone=True), nullable=False),
            sa.Column("party_rk", sa.String(), nullable=False),
            sa.Column("transaction_rk", sa.String(), nullable=False, unique=True),
            sa.Column("merchant_type_code", sa.String(), nullable=True),
            sa.Column("merchant_nm", sa.String(), nullable=True),
            sa.Column("category_nm", sa.String(), nullable=True),
            sa.Column("is_visible", sa.Boolean(), nullable=False, server_default="true"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "blocks" not in existing_tables:
        op.create_table(
            "blocks",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column(
                "blocker_user_id",
                sa.String(),
                sa.ForeignKey("users.id"),
                nullable=False,
            ),
            sa.Column(
                "blocked_user_id",
                sa.String(),
                sa.ForeignKey("users.id"),
                nullable=False,
            ),
            sa.Column("reason", sa.String(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "matches" not in existing_tables:
        op.create_table(
            "matches",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("user1_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("user2_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("status", matchstatus, nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "conversations" not in existing_tables:
        op.create_table(
            "conversations",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column(
                "match_id",
                sa.String(),
                sa.ForeignKey("matches.id"),
                nullable=False,
                unique=True,
            ),
            sa.Column("status", conversationstatus, nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "messages" not in existing_tables:
        op.create_table(
            "messages",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column(
                "conversation_id",
                sa.String(),
                sa.ForeignKey("conversations.id"),
                nullable=False,
            ),
            sa.Column("sender_user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("message_text", sa.String(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if "recommendations" not in existing_tables:
        op.create_table(
            "recommendations",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column(
                "recommended_user_id",
                sa.String(),
                sa.ForeignKey("users.id"),
                nullable=False,
            ),
            sa.Column("score", sa.Float(), nullable=True),
            sa.Column("explanation_text", sa.String(), nullable=False),
            sa.Column("status", recommendationstatus, nullable=False, server_default="new"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("shown_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "user_actions" not in existing_tables:
        op.create_table(
            "user_actions",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("actor_user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("target_user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("action_type", actiontype, nullable=False),
            sa.Column("recommendation_id", sa.String(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("user_actions")
    op.drop_table("recommendations")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("matches")
    op.drop_table("blocks")
    op.drop_table("banking_transactions")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    _drop_enums()
