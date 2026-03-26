"""simplify user roles to admin and user

Revision ID: b3f1d9a4c2e7
Revises: a1b2c3d4e5f6
Create Date: 2026-03-17

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "b3f1d9a4c2e7"
down_revision: str | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("users")}
    if "role" not in columns:
        return

    op.execute("ALTER TYPE userrole RENAME TO userrole_old")
    new_userrole = postgresql.ENUM("ADMIN", "USER", name="userrole")
    new_userrole.create(bind, checkfirst=False)

    op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
    op.execute("""
        ALTER TABLE users
        ALTER COLUMN role TYPE userrole
        USING (
            CASE
                WHEN role::text = 'ADMIN' THEN 'ADMIN'
                ELSE 'USER'
            END
        )::userrole
        """)
    op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'USER'")
    op.execute("DROP TYPE userrole_old")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("users")}
    if "role" not in columns:
        return

    op.execute("ALTER TYPE userrole RENAME TO userrole_new")
    old_userrole = postgresql.ENUM(
        "ADMIN",
        "EXPERIMENTER",
        "APPROVER",
        "VIEWER",
        name="userrole",
    )
    old_userrole.create(bind, checkfirst=False)

    op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
    op.execute("""
        ALTER TABLE users
        ALTER COLUMN role TYPE userrole
        USING (
            CASE
                WHEN role::text = 'ADMIN' THEN 'ADMIN'
                ELSE 'VIEWER'
            END
        )::userrole
        """)
    op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'VIEWER'")
    op.execute("DROP TYPE userrole_new")
