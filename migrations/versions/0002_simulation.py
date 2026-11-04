"""Extend the manual order without replacing existing invoice or stock records."""

import sqlalchemy as sa
from alembic import op

revision = "0002_simulation"
down_revision = "0001_demo"


def upgrade():
    for name, kind, value in (
        ("customer", sa.String(100), "Ada Örnek"),
        ("payment", sa.String(20), "Kredi kartı"),
        ("state", sa.String(24), "Aktif"),
        ("hours", sa.Integer(), "24"),
        ("carrier", sa.String(40), "İplik Kargo"),
    ):
        op.add_column("orders", sa.Column(name, kind, nullable=False, server_default=value), schema="commerce")
        op.alter_column("orders", name, server_default=None, schema="commerce")
    op.add_column("stock", sa.Column("store", sa.Integer, nullable=False, server_default="0"), schema="erp")
    op.alter_column("stock", "store", server_default=None, schema="erp")
    op.create_check_constraint("stock_store_nonnegative", "stock", "store >= 0", schema="erp")
    op.execute("CREATE SCHEMA bank")
    op.execute("CREATE SCHEMA cargo")
    op.create_table(
        "movements",
        sa.Column("ref", sa.String(32), primary_key=True),
        sa.Column("sender", sa.String(100), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("order_no", sa.String(32)),
        sa.Column("matched", sa.String(32), unique=True),
        sa.CheckConstraint("amount > 0"),
        schema="bank",
    )
    op.create_table(
        "cancellations",
        sa.Column("order_number", sa.String(32), primary_key=True),
        schema="erp",
    )
    op.create_table(
        "transfers",
        sa.Column("order_number", sa.String(32), primary_key=True),
        sa.Column("number", sa.String(32), nullable=False, unique=True),
        sa.Column("quantity", sa.Integer, nullable=False),
        sa.CheckConstraint("quantity > 0"),
        schema="erp",
    )
    op.create_table(
        "shipments",
        sa.Column("order_number", sa.String(32), primary_key=True),
        sa.Column("tracking", sa.String(32), nullable=False, unique=True),
        sa.Column("carrier", sa.String(40), nullable=False),
        schema="cargo",
    )


def downgrade():
    op.drop_table("shipments", schema="cargo")
    op.drop_table("transfers", schema="erp")
    op.drop_table("cancellations", schema="erp")
    op.drop_table("movements", schema="bank")
    op.execute("DROP SCHEMA cargo")
    op.execute("DROP SCHEMA bank")
    op.drop_constraint("stock_store_nonnegative", "stock", schema="erp")
    op.drop_column("stock", "store", schema="erp")
    for name in ("carrier", "hours", "state", "payment", "customer"):
        op.drop_column("orders", name, schema="commerce")
