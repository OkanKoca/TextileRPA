import unicodedata
from uuid import uuid4

from sqlalchemy import delete, func, select

from . import seed
from .db import Cancellation, Invoice, Movement, Order, Session, Shipment, Stock, Transfer

NUMBER = "SIP-1001"
DATASET_LOCK = 421005


def initialize():
    with Session.begin() as db:
        db.execute(select(func.pg_advisory_xact_lock(DATASET_LOCK)))
        first = db.get(Order, NUMBER)
        if not first or not db.get(Order, "SIP-1002"):
            seed.populate(db, 20, first.scenario if first else uuid4(), NUMBER)


def current(db, number=None, *, locked=False):
    number = NUMBER if number is None else number
    query = (
        select(Order, Stock, Invoice)
        .join(Stock, Stock.sku == Order.sku)
        .outerjoin(Invoice, Invoice.order_number == Order.number)
        .where(Order.number == number)
    )
    if locked:
        # A second request must wait before reading the invoice created by the first.
        db.execute(select(func.pg_advisory_xact_lock_shared(DATASET_LOCK)))
        db.execute(select(Order.number).where(Order.number == number).with_for_update()).one()
        query = query.with_for_update(of=Stock)
    return db.execute(query).one()


class RuleError(Exception):
    pass


def same_person(sender, customer):
    # The clerk accepts "ECE ORNEK" for "Ece Örnek" but not a different name.
    def key(name):
        plain = unicodedata.normalize("NFKD", name.replace("ı", "i"))
        return " ".join("".join(c for c in plain if not unicodedata.combining(c)).casefold().split())
    return key(sender) == key(customer)


def validate_order(order):
    if order.state != "Aktif":
        raise RuleError("İptal sürecindeki sipariş işlenemez.")
    if not order.paid:
        raise RuleError("Ödeme doğrulanmadı. Sipariş bekletildi.")
    if not order.address.strip():
        raise RuleError("Teslimat adresi eksik. Siparişi inceleyin.")


def validate_invoice(order, invoice):
    if (invoice.sku, invoice.quantity, invoice.total) != (order.sku, order.quantity, order.total):
        raise RuleError("Fatura siparişle uyuşmuyor. Personel incelemesi gerekiyor.")


def issue(db, order, stock, invoice):
    validate_order(order)
    if invoice:
        validate_invoice(order, invoice)
        return
    if stock.available < order.quantity:
        raise RuleError("Depoda yeterli stok yok. Fatura oluşturulmadı.")
    stock.available -= order.quantity
    db.add(Invoice(number=order.number.replace("SIP-", "FAT-"), order_number=order.number, sku=order.sku,
                   quantity=order.quantity, total=order.total))


def mark_ready(db, order, stock, invoice):
    validate_order(order)
    if not invoice:
        raise RuleError("Kargo hazırlığı için önce ERP'de fatura oluşturun.")
    validate_invoice(order, invoice)
    order.ready = True


def confirm_payment(db, order, stock, invoice, *, movement):
    if order.state != "Aktif" or order.payment != "Havale":
        raise RuleError("Bu sipariş havale onayına uygun değil.")
    entry = db.get(Movement, movement.strip(), with_for_update=True)
    if not entry or entry.amount != order.total:
        raise RuleError("Hareket numarası veya tutar eşleşmiyor.")
    if entry.order_no:
        if entry.order_no != order.number:
            raise RuleError("Açıklamadaki sipariş numarası farklı.")
    elif not same_person(entry.sender, order.customer):
        raise RuleError("Gönderen adı siparişle uyuşmuyor.")
    if entry.matched == order.number and order.paid:
        return
    if entry.matched or order.paid or invoice:
        raise RuleError("Bu ödeme veya sipariş daha önce işlendi.")
    entry.matched = order.number
    order.paid = True


def cancel(db, order, stock, invoice):
    if order.state != "İptal" or order.paid or invoice or order.ready:
        raise RuleError("Yalnızca kesinleşmiş, ödemesiz ve faturasız iptal kaydedilebilir.")
    if db.scalar(select(Movement.ref).where(Movement.order_no == order.number).limit(1)):
        raise RuleError("İptal edilen siparişe havale gelmiş. İadeyi personel incelemeli.")
    if not db.get(Cancellation, order.number):
        db.add(Cancellation(order_number=order.number))


def transfer(db, order, stock, invoice):
    validate_order(order)
    missing = order.quantity - stock.available
    if invoice or not 0 < missing <= stock.store:
        raise RuleError("Transfer için gereken mağaza stoğu veya sipariş koşulları sağlanmıyor.")
    if not db.get(Transfer, order.number):
        db.add(Transfer(order_number=order.number, number=order.number.replace("SIP-", "TR-"),
                        quantity=missing))


def ship(db, order, stock, invoice):
    validate_order(order)
    if not order.ready or not invoice:
        raise RuleError("Gönderi için faturayı ve Kargo Hazır durumunu doğrulayın.")
    validate_invoice(order, invoice)
    if not db.get(Shipment, order.number):
        db.add(Shipment(order_number=order.number, tracking=order.number.replace("SIP-", "KRG-"),
                        carrier=order.carrier))


def reset(db, order, stock, invoice, *, count=20):
    if count not in seed.SIZES:
        raise RuleError("20, 200 veya 1.000 sipariş seçin.")
    db.execute(select(func.pg_advisory_xact_lock(DATASET_LOCK)))
    for model in (Shipment, Transfer, Cancellation, Movement, Invoice, Stock, Order):
        db.execute(delete(model))
    seed.populate(db, count, uuid4(), NUMBER)
