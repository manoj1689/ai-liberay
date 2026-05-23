"""Split chapter unit into number and name."""

from alembic import op
import sqlalchemy as sa


revision = "20260523_1035"
down_revision = "20260523_1015"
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
    if not _has_column("chapters", "unit_number"):
        op.add_column(
            "chapters",
            sa.Column("unit_number", sa.Integer(), nullable=True),
        )
    if not _has_column("chapters", "unit_name"):
        op.add_column(
            "chapters",
            sa.Column("unit_name", sa.String(), nullable=True),
        )
        if _has_column("chapters", "unit"):
            op.execute(
                sa.text(
                    "UPDATE chapters SET unit_name = unit "
                    "WHERE unit_name IS NULL AND unit IS NOT NULL"
                )
            )


def downgrade() -> None:
    if _has_column("chapters", "unit_name"):
        op.drop_column("chapters", "unit_name")
    if _has_column("chapters", "unit_number"):
        op.drop_column("chapters", "unit_number")
