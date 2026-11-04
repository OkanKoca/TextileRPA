from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert

from .db import Invoice, Movement, Order, Stock

SIZES = (20, 200, 1000)
CUSTOMERS = (
    "Ada", "Eren", "Duru", "Ece", "Deniz", "Melis", "Orhan", "İpek", "Can", "Nil",
    "Arda", "İdil", "Deniz", "Güneş", "Emre", "Bora", "Buse", "Aslı", "Mert", "Oya",
)
PRODUCTS = ("Basic Tişört", "Oversize Tişört", "Polo Tişört", "Klasik Tişört")
CARRIERS = ("İplik Kargo", "Mekik Kargo", "Koza Kargo")


def populate(db, count, scenario, first_number):
    orders, stocks, invoices, movements = [], [], [], []
    for offset in range(count):
        group, index = divmod(offset, 20)
        case = index + 1
        suffix = 1001 + offset
        number = first_number if offset == 0 else f"SIP-{suffix}"
        size = ("M", "L", "S", "XL")[index % 4]
        sku = "TSH-SYH-M" if offset == 0 else f"TSH-{suffix}-SYH-{size}"
        customer = f"{CUSTOMERS[index]} Örnek" + (f" {group + 1}" if group else "")
        total = Decimal({4: 1250, 5: 970, 13: 970}.get(case, 850 + 25 * index))
        transfer = case in (3, 4, 5, 9, 13)
        address = f"Örnek Mahallesi, Dokuma Sokak No {offset + 8}, Sakarya"
        orders.append(dict(
            number=number, scenario=scenario, customer=customer, sku=sku,
            product=PRODUCTS[index % 4], color="Siyah", size=size, quantity=1, total=total,
            payment="Havale" if transfer else "Kredi kartı", paid=not transfer and case != 2,
            state="İptal" if case in (2, 9) else "Aktif", hours=72 if case == 3 else 24,
            address="" if case == 12 else address, ready=False, carrier=CARRIERS[offset % 3],
        ))
        available = 0 if case in (6, 7) else 14 if case == 8 else 15
        stocks.append(dict(sku=sku, available=available, store=2 if case == 7 else 0))
        if case == 8:
            invoices.append(dict(number=f"FAT-{suffix}", order_number=number, sku=sku,
                                 quantity=1, total=total))
        if case in (4, 5, 9):
            movements.append(dict(ref=f"HV-{suffix}", sender=customer, amount=total,
                                  order_no=number if case == 9 else None))

    # A one-order installation can already have an invoice and a reduced stock count.
    for model, rows in ((Order, orders), (Stock, stocks), (Invoice, invoices), (Movement, movements)):
        db.execute(insert(model).values(rows).on_conflict_do_nothing())
