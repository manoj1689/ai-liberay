"""Add workflow fields to content hierarchy."""

from alembic import op
import sqlalchemy as sa


revision = "20260523_1015"
down_revision = "20260523_0948"
branch_labels = None
depends_on = None


def _has_column(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return any(
        column["name"] == column_name
        for column in inspector.get_columns(table_name)
    )


def _add_workflow_columns(table_name: str) -> None:
    if not _has_column(table_name, "status"):
        op.add_column(
            table_name,
            sa.Column("status", sa.String(), nullable=True),
        )
        op.execute(
            sa.text(f"UPDATE {table_name} SET status = 'draft' WHERE status IS NULL")
        )
    if not _has_column(table_name, "order_index"):
        op.add_column(
            table_name,
            sa.Column("order_index", sa.Integer(), nullable=True),
        )
        op.execute(
            sa.text(
                f"UPDATE {table_name} SET order_index = 0 "
                "WHERE order_index IS NULL"
            )
        )


def _drop_column_if_exists(table_name: str, column_name: str) -> None:
    if _has_column(table_name, column_name):
        op.drop_column(table_name, column_name)


def upgrade() -> None:
    for table_name in ("books", "chapters", "topics"):
        _add_workflow_columns(table_name)


def downgrade() -> None:
    for table_name in ("topics", "chapters", "books"):
        _drop_column_if_exists(table_name, "order_index")
        _drop_column_if_exists(table_name, "status")
