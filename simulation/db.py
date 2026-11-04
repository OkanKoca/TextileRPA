import os
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, URL, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

engine = create_engine(
    URL.create(
        "postgresql+psycopg",
        username=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        host=os.environ["PGHOST"],
        database=os.environ["PGDATABASE"],
    ),
    pool_pre_ping=True,
)
Session = sessionmaker(engine)


class Base(DeclarativeBase):
    pass


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = {"schema": "commerce"}

    number: Mapped[str] = mapped_column(String(32), primary_key=True)
    scenario: Mapped[UUID]
    product: Mapped[str] = mapped_column(String(100))
    sku: Mapped[str] = mapped_column(String(50))
    color: Mapped[str] = mapped_column(String(40))
    size: Mapped[str] = mapped_column(String(12))
    quantity: Mapped[int]
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    paid: Mapped[bool] = mapped_column(Boolean)
    address: Mapped[str] = mapped_column(String(250))
    ready: Mapped[bool] = mapped_column(Boolean)
    customer: Mapped[str] = mapped_column(String(100))
    payment: Mapped[str] = mapped_column(String(20))
    state: Mapped[str] = mapped_column(String(24))
    hours: Mapped[int]
    carrier: Mapped[str] = mapped_column(String(40))


class Stock(Base):
    __tablename__ = "stock"
    __table_args__ = {"schema": "erp"}

    sku: Mapped[str] = mapped_column(String(50), primary_key=True)
    available: Mapped[int]
    store: Mapped[int]


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = {"schema": "erp"}

    number: Mapped[str] = mapped_column(String(32), primary_key=True)
    order_number: Mapped[str] = mapped_column(String(32), unique=True)
    sku: Mapped[str] = mapped_column(ForeignKey("erp.stock.sku"))
    quantity: Mapped[int]
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Movement(Base):
    __tablename__ = "movements"
    __table_args__ = {"schema": "bank"}

    ref: Mapped[str] = mapped_column(String(32), primary_key=True)
    sender: Mapped[str] = mapped_column(String(100))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    order_no: Mapped[str | None] = mapped_column(String(32))
    matched: Mapped[str | None] = mapped_column(String(32), unique=True)


class Cancellation(Base):
    __tablename__ = "cancellations"
    __table_args__ = {"schema": "erp"}

    order_number: Mapped[str] = mapped_column(String(32), primary_key=True)


class Transfer(Base):
    __tablename__ = "transfers"
    __table_args__ = {"schema": "erp"}

    order_number: Mapped[str] = mapped_column(String(32), primary_key=True)
    number: Mapped[str] = mapped_column(String(32), unique=True)
    quantity: Mapped[int]


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = {"schema": "cargo"}

    order_number: Mapped[str] = mapped_column(String(32), primary_key=True)
    tracking: Mapped[str] = mapped_column(String(32), unique=True)
    carrier: Mapped[str] = mapped_column(String(40))
