"""Create the shop and warehouse records for the manual demo."""

import sqlalchemy as sa
from alembic import op

revision = "0001_demo"
down_revision = None


def upgrade():
    op.execute("CREATE SCHEMA commerce")
    op.execute("CREATE SCHEMA erp")
    op.create_table(
        "orders",
        sa.Column("number", sa.String(32), primary_key=True),
        sa.Column("scenario", sa.Uuid, nullable=False),
        sa.Column("product", sa.String(100), nullable=False),
        sa.Column("sku", sa.String(50), nullable=False),
        sa.Column("color", sa.String(40), nullable=False),
        sa.Column("size", sa.String(12), nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.Column("paid", sa.Boolean, nullable=False),
        sa.Column("address", sa.String(250), nullable=False),
        sa.Column("ready", sa.Boolean, nullable=False),
        sa.CheckConstraint("quantity > 0 AND total > 0"),
        schema="commerce",
    )
    op.create_table(
        "stock",
        sa.Column("sku", sa.String(50), primary_key=True),
        sa.Column("available", sa.Integer, nullable=False),
        sa.CheckConstraint("available >= 0"),
        schema="erp",
    )
    op.create_table(
        "invoices",
        sa.Column("number", sa.String(32), primary_key=True),
        sa.Column("order_number", sa.String(32), nullable=False, unique=True),
        sa.Column("sku", sa.String(50), sa.ForeignKey("erp.stock.sku"), nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quantity > 0 AND total > 0"),
        schema="erp",
    )


def downgrade():
    op.drop_table("invoices", schema="erp")
    op.drop_table("stock", schema="erp")
    op.drop_table("orders", schema="commerce")
    op.execute("DROP SCHEMA erp")
    op.execute("DROP SCHEMA commerce")
