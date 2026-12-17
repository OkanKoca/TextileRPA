from collections import Counter
from io import BytesIO
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ISTANBUL = ZoneInfo("Europe/Istanbul")
LABELS = {"shipped": "Gönderildi", "cancelled": "İptal", "waiting": "Bekliyor",
          "review": "İnceleme", "error": "Hata", "info": "Bilgi", "warning": "Uyarı"}
CAUSES = {"payment": "Ödeme", "stock": "Stok", "address": "Adres", "cancellation": "İptal ve iade",
          "mismatch": "Kayıt uyuşmazlığı", "screen": "Ekran doğrulanamadı", "system": "Teknik hata"}


def sheet(book, title, columns, widths, rows):
    page = book.create_sheet(title)
    page.append(columns)
    page.freeze_panes = "A2"
    page.sheet_view.showGridLines = False
    for row in rows:
        page.append(row)
    for index, width in enumerate(widths, 1):
        page.column_dimensions[get_column_letter(index)].width = width
    for row in page:
        first = row[0].row == 1
        page.row_dimensions[row[0].row].height = 27 if first else 34
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"
            cell.font = Font(name="Calibri", color="FFFFFF" if first else "132F44", bold=first)
            fill = "086E68" if first else ("EAF5F4" if cell.row % 2 == 0 else "FAFBFD")
            cell.fill = PatternFill("solid", fgColor=fill)
            cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
    page.auto_filter.ref = page.dimensions
    return page


def daily_workbook(day, records, causes=()):
    book = Workbook()
    book.remove(book.active)
    packages = [r for r in records if r["tracking"]]
    overdue = [r for r in records if r["overdue"]]
    counts = Counter(r["carrier"] for r in packages)
    sheet(book, "Günlük özet", ["TextileRPA · Simülasyon", day.strftime("%d.%m.%Y")], [36, 25],
          [("Benzersiz paket", len(packages)), *sorted(counts.items()), ("Gecikmiş havale", len(overdue))])
    sheet(book, "Gönderiler", ["Veri seti", "Sipariş", "Taşıyıcı", "Takip", "Fatura", "İlk kayıt"],
          [22, 18, 24, 19, 19, 16],
          ((r["dataset"], r["order_no"], r["carrier"], r["tracking"], r["invoice"],
            r["recorded_at"].astimezone(ISTANBUL).strftime("%H:%M:%S")) for r in packages))
    sheet(book, "Müşteri hizmetleri", ["Veri seti", "Sipariş", "Gecikme bildirimi"], [22, 18, 75],
          ((r["dataset"], r["order_no"], r["message"]) for r in overdue))
    # Half percentages round up, as in the dashboard.
    sheet(book, "İstisna nedenleri", ["Neden", "Sipariş sayısı"], [30, 16],
          ((CAUSES[c["cause"]], c["count"]) for c in causes))
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def workbook(run):
    book = Workbook()
    book.remove(book.active)
    items = run["items"]
    packages = Counter(dict((i["tracking"], i["carrier"]) for i in items if i["tracking"]).values())
    totals = Counter(i["status"] for i in items)
    person = totals["review"] + totals["error"]
    sheet(book, "Özet", ["TextileRPA · Simülasyon", f"Çalışma {run['id']}"], [34, 36], [
        ("Başlangıç · Türkiye", run["created_at"].astimezone(ISTANBUL).strftime("%d.%m.%Y %H:%M")),
        ("Veri seti", run["dataset"]), ("Toplam sipariş", run["total"]), ("İşlenen", len(items)),
        ("Adım beklemesi", f"{run['step_delay_ms']} ms" if run["step_delay_ms"] else "Yok"),
        *((LABELS[key], totals[key]) for key in ("shipped","review","waiting","cancelled","error")),
        ("İnsan gereken", f"{person} / {len(items)} · %{int(person * 100 / len(items) + 0.5)}" if items else "Yok"),
        *((CAUSES[c["cause"]], c["count"]) for c in run["causes"]),
        ("Benzersiz paket", sum(packages.values())), *sorted(packages.items())
    ])
    sheet(book, "Siparişler", ["Sipariş", "Sonuç", "Neden", "Açıklama", "Fatura", "Taşıyıcı", "Takip"],
          [18, 18, 22, 66, 19, 22, 26], ((i["order_no"], LABELS[i["status"]], CAUSES.get(i["cause"]),
            i["message"], i["invoice"], i["carrier"], i["tracking"]) for i in items))
    sheet(book, "Gecikmiş havaleler", ["Sipariş", "Müşteri hizmetlerine iletilecek kayıt"],
          [20, 75], ((i["order_no"], i["message"]) for i in items if i["message"].startswith("Gecikmiş havale")))
    sheet(book, "İşlem geçmişi", ["Türkiye saati", "Sipariş", "Tür", "Açıklama"], [26,18,16,85],
          ((e["at"].astimezone(ISTANBUL).strftime("%d.%m.%Y %H:%M:%S"), e["order_no"],
            LABELS[e["level"]], e["message"]) for e in run["events"]))
    output = BytesIO()
    book.save(output)
    return output.getvalue()
