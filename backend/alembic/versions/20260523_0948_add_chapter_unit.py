"""Add unit field to chapters."""

from alembic import op
import sqlalchemy as sa


revision = "20260523_0948"
down_revision = None
branch_labels = None
depends_on = None


def _has_column(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return any(
        column["name"] == column_name
        for column in inspector.get_columns(table_name)
    )


def upgrade() -> None:
    if not _has_column("chapters", "unit"):
        op.add_column("chapters", sa.Column("unit", sa.String(), nullable=True))


def downgrade() -> None:
    if _has_column("chapters", "unit"):
        op.drop_column("chapters", "unit")
